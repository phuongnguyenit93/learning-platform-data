# Re-checking State Right Before Critical Operations

## 1. Application state can change after a command is displayed

A command may be registered yet only make sense when the application is in a specific state. For example:

- `remote download` is only usable after connecting to the remote server.
- `release publish` is only allowed when the publishing window is open and the release is approved.
- `order ship` can only execute when the order is paid and the items are packed.
- `account unlock` can only execute when the account is locked and the operator has appropriate permissions.

If commands always appear as if they can run, users will have to try invoking them only to discover preconditions are unmet. Spring Shell provides **command availability** to indicate whether a command can currently execute and explain why when it is unavailable.

However, state checked when rendering help or before invoking a command can change immediately afterward. A publishing window can close, a login session can expire, permissions can be revoked, or another process can move an order into a new state. Therefore, availability helps users understand the current situation; the service must still re-verify conditions right before critical operations.

## 2. Availability and AvailabilityProvider in Spring Shell 4.x

Spring Shell 4.x places the availability API in package:

~~~java
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;
~~~

`Availability` represents one of two states:

- `Availability.available()` indicates the command is currently available.
- `Availability.unavailable(reason)` indicates the command is not yet available and supplies a reason.

`AvailabilityProvider` is a functional interface extending `Supplier<Availability>`. Thus, it can be implemented with a lambda or method reference. The provider is queried to determine the command's current state; it accepts no command arguments and should not mutate data.

A simple provider:

~~~java
AvailabilityProvider downloadAvailability = () ->
        sessionService.isConnected()
                ? Availability.available()
                : Availability.unavailable("the remote server is not connected");
~~~

When a command is unavailable, Spring Shell reports that the command still exists yet cannot currently be invoked, along with the reason returned by the provider. The reason should be a short phrase, lowercase, and without a trailing period because the framework appends it after “because”. Example:

~~~text
shell:>remote download
Command 'remote download' exists but is not currently available because the remote server is not connected.
~~~

Do not include passwords, tokens, connection details, or sensitive data in availability reasons. This is a message for the operator, not a place to log technical details.

## 3. Attaching AvailabilityProvider to annotation-declared commands

In Spring Shell 4.x, the `availabilityProvider` attribute of `@Command` takes the **bean name** supplying availability. For instance, a release command that is only available while the publishing window is open:

~~~java
package com.example.release;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReleaseCommands {

    private final ReleaseService releaseService;

    public ReleaseCommands(ReleaseService releaseService) {
        this.releaseService = releaseService;
    }

    @Command(
            name = "release publish",
            description = "Submit a release into the deployment pipeline",
            group = "Release",
            availabilityProvider = "publishAvailability",
            help = "Only available during the publishing window and for approved releases.")
    public String publish(
            @Option(longName = "id", required = true,
                    description = "Release ID") long releaseId) {

        PublishReceipt receipt = releaseService.publish(releaseId);
        return "Accepted release " + receipt.releaseId()
                + " with request ID " + receipt.requestId();
    }
}
~~~

Declare the provider bean:

~~~java
package com.example.release;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
public class ReleaseAvailabilityConfiguration {

    @Bean
    AvailabilityProvider publishAvailability(PublishingWindowQuery windowQuery) {
        return () -> windowQuery.isOpenNow()
                ? Availability.available()
                : Availability.unavailable(
                        "the publishing window is closed; check the release schedule");
    }
}
~~~

The method name `publishAvailability` is also the default bean name, matching `availabilityProvider = "publishAvailability"`. The provider only reads the publishing window state. It does not schedule anything, open the window, or mutate release state.

With Spring Shell 4.x, `@Command` is placed on methods of a Spring-managed bean such as `@Component` or `@Service`. When using Spring Boot, command scanning is enabled automatically. The `availabilityProvider` attribute is how availability is configured in the 4.x annotation model.

When reading Spring Shell 3.x examples, you may encounter separate availability annotations like `@CommandAvailability` or `@ShellMethodAvailability`. The 4.x model moves this configuration into `@Command`'s `availabilityProvider` attribute; use the API matching your project's version.

## 4. Attaching availability when building commands with the builder

If a command is built via the programmatic API, call `availabilityProvider(...)` on `Command.Builder`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.availability.Availability;

@Bean
Command releasePublishCommand(
        PublishingWindowQuery windowQuery,
        ReleaseService releaseService) {

    return Command.builder()
            .name("release publish")
            .description("Submit a release into the deployment pipeline")
            .options(CommandOption.with()
                    .longName("id")
                    .description("Release ID")
                    .required(true)
                    .type(Long.class)
                    .build())
            .availabilityProvider(() -> windowQuery.isOpenNow()
                    ? Availability.available()
                    : Availability.unavailable("the publishing window is closed"))
            .execute(context -> {
                String id = context.getOptionByName("id").value();
                PublishReceipt receipt = releaseService.publish(Long.parseLong(id));
                context.outputWriter().println(
                        "Accepted release " + receipt.releaseId());
            });
}
~~~

Both the builder and annotations use `AvailabilityProvider` and `Availability`. Choose the declaration style matching how your application organizes commands; do not build two separate commands just to support both registration styles.

## 5. Updating shared state through a service

Multiple commands often depend on the same state. For instance, `remote download`, `remote upload`, and `remote list` all require a valid connection session. Place state and state-transition operations in a dedicated service so commands and providers read from a single data source.

~~~java
package com.example.remote;

import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Service;

@Service
public class RemoteSessionService {

    private final AtomicReference<RemoteSession> currentSession =
            new AtomicReference<>();

    public boolean isConnected() {
        RemoteSession session = currentSession.get();
        return session != null && session.isLocallyOpen();
    }

    public void connect(String host, String user) {
        // RemoteSession obtains credentials from a secure credential provider.
        RemoteSession next = RemoteSession.open(host, user);
        RemoteSession previous = currentSession.getAndSet(next);
        if (previous != null) {
            previous.close();
        }
    }

    public RemoteSession requireUsableSession() {
        RemoteSession session = currentSession.get();
        if (session == null || !session.isLocallyOpen()) {
            throw new RemoteSessionUnavailableException(
                    "the remote session is no longer available; run remote connect again");
        }
        return session;
    }

    public void disconnect() {
        RemoteSession previous = currentSession.getAndSet(null);
        if (previous != null) {
            previous.close();
        }
    }
}
~~~

`RemoteSession` and `RemoteSessionUnavailableException` are classes of the example application. `AtomicReference` ensures thread-safe swapping and reading of the reference, but it does not keep the session alive throughout the operation after `requireUsableSession()` returns. If `disconnect()` can run concurrently with `download()`, use a lease mechanism or lifecycle lock so the session is not closed while a request is using it. `isLocallyOpen()` only checks client-known state; it cannot guarantee the remote server still accepts the session when the request arrives.

Related commands can share this service:

~~~java
package com.example.remote;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private final RemoteSessionService sessionService;
    private final RemoteFileService fileService;

    public RemoteCommands(RemoteSessionService sessionService,
            RemoteFileService fileService) {
        this.sessionService = sessionService;
        this.fileService = fileService;
    }

    @Command(name = "remote connect", description = "Connect to the remote server")
    public String connect(
            @Option(longName = "host", required = true) String host,
            @Option(longName = "user", required = true) String user) {
        sessionService.connect(host, user);
        return "Connected to " + host;
    }

    @Command(name = "remote download",
            description = "Download a file from the remote server",
            availabilityProvider = "remoteDownloadAvailability")
    public String download(
            @Option(longName = "path", required = true) String path) {
        return fileService.download(path);
    }

    @Command(name = "remote disconnect", description = "Disconnect from the remote server")
    public String disconnect() {
        sessionService.disconnect();
        return "Disconnected";
    }

    @Bean
    AvailabilityProvider remoteDownloadAvailability() {
        return () -> sessionService.isConnected()
                ? Availability.available()
                : Availability.unavailable("the remote server is not connected");
    }
}
~~~

The example illustrates sharing state in a simple shell application. In multi-user, multi-shell-session, or multi-instance systems, do not store everyone's login state in a singleton field such as `currentSession`. Store sessions per user/session or use a keyed state store with proper synchronization. If using mutable state in a singleton bean, ensure thread safety.

## 6. Availability does not replace service-level checks

Consider a sequence that can happen:

1. An operator opens `help`; `publishAvailability` confirms the publishing window is open.
2. Another administrator closes the publishing window.
3. The operator runs `release publish --id=42` based on what they just saw.
4. If the command only trusts the result from step 1, it could execute the operation while the window is closed.

This is a **time-of-check to time-of-use (TOCTOU)** bug: the condition was true at check time but may be false at use time. Availability does not acquire a lock, open a transaction, or freeze state until the command runs.

Therefore, commands should only use availability for early feedback and user guidance. Services must re-read authoritative state right before mutating, while using transactions, locks, or conditional updates if state can change concurrently.

## 7. Re-checking and locking state inside the service

For publishing operations, the service can check both the window and release status within the same transaction. If these preconditions are managed in a database, repositories can fetch the policy record and release record with pessimistic locks:

~~~java
package com.example.release;

import java.time.Clock;
import java.time.Instant;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReleaseService {

    private final PublishingWindowRepository windowRepository;
    private final ReleaseRepository releaseRepository;
    private final Clock clock;

    public ReleaseService(PublishingWindowRepository windowRepository,
            ReleaseRepository releaseRepository, Clock clock) {
        this.windowRepository = windowRepository;
        this.releaseRepository = releaseRepository;
        this.clock = clock;
    }

    @Transactional
    public PublishReceipt publish(long releaseId) {
        Instant now = clock.instant();

        // Acquire a lock on the policy so the window cannot change between check and update.
        PublishingWindow window = windowRepository.findCurrentForUpdate()
                .orElseThrow(() -> new PublishingWindowClosedException(
                        "the publishing window is not configured"));

        if (!window.isOpenAt(now)) {
            throw new PublishingWindowClosedException(
                    "the publishing window has closed; check the release schedule");
        }

        Release release = releaseRepository.findByIdForUpdate(releaseId)
                .orElseThrow(() -> new ReleaseNotFoundException(releaseId));

        if (release.getStatus() != ReleaseStatus.APPROVED) {
            throw new ReleaseStateException(
                    "release " + releaseId + " is not approved for publishing");
        }

        release.startPublishing(now);
        releaseRepository.save(release);

        return new PublishReceipt(release.getId(), release.getRequestId());
    }
}
~~~

`findCurrentForUpdate()` and `findByIdForUpdate(...)` are illustrative repository method names. With JPA, these can be implemented using `@Lock(LockModeType.PESSIMISTIC_WRITE)` and a query selecting the target record to lock. Ensure every flow updating the publishing window follows the same locking convention; otherwise, locking in this service does not protect against an uncoordinated writer.

This example performs a durable state transition from `APPROVED` to `PUBLISHING`. Actual deployment workers can handle external work after commit. Do not hold a database transaction open for a long time waiting on a deployment server or external network.

Types such as `PublishingWindow`, `PublishingWindowRepository`, `Release`, `ReleaseRepository`, `ReleaseStatus`, `PublishReceipt`, and domain exceptions belong to the example application and must be defined in the project. Exceptions expected to trigger default rollback should extend `RuntimeException`, or the transaction must declare `rollbackFor` accordingly.

## 8. Using optimistic locking or conditional updates

Pessimistic locking fits when records must be locked during read and update. For high-load systems or short lock durations, optimistic locking with `@Version` can be used:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import java.time.Instant;

@Entity
public class Release {

    @Id
    private Long id;

    private String requestId;

    @Enumerated(EnumType.STRING)
    private ReleaseStatus status;

    @Version
    private long version;

    private Instant publishingStartedAt;

    public Long getId() {
        return id;
    }

    public String getRequestId() {
        return requestId;
    }

    public ReleaseStatus getStatus() {
        return status;
    }

    public void startPublishing(Instant now) {
        if (status != ReleaseStatus.APPROVED) {
            throw new ReleaseStateException("release is not approved");
        }
        status = ReleaseStatus.PUBLISHING;
        publishingStartedAt = now;
    }
}
~~~

If two processes read the same version and both try to update, one transaction commits first; the other hits an optimistic locking conflict on write. The application should catch the conflict at an appropriate boundary, re-read the state, and return a message like “the release has already been processed by another process”.

Another option is a conditional update statement that checks and transitions state in a single atomic operation:

~~~sql
UPDATE release
SET status = 'PUBLISHING', version = version + 1
WHERE id = :releaseId
  AND status = 'APPROVED'
  AND version = :expectedVersion;
~~~

If the updated row count is `1`, this process won the transition. If it is `0`, the release is no longer in the expected state or its version has changed; deployment must not proceed. This couples condition checking and updating together, narrowing the gap between the two steps.

Pessimistic locking, optimistic locking, and conditional updates are choices depending on your data model. Pick one mechanism consistent with how every process reads and updates the same state.

## 9. When critical operations call external systems

Not all state lives in the application's database. For example, a remote session may be revoked by the server, a token may expire, or permissions may change in the identity system.

In such cases:

- Availability can use client-known state to guide the user.
- The service must re-verify the session/token right before sending the request.
- The destination server remains the final authority for validating the session, permissions, and execution preconditions.
- If the server rejects because state just changed, the application must translate the error into an appropriate message and never assume the operation succeeded.
- For retryable requests, use an idempotency key or request ID to avoid duplicate execution when a prior call's outcome was unclear.

Example file download service:

~~~java
@Service
public class RemoteFileService {

    private final RemoteSessionService sessionService;

    public RemoteFileService(RemoteSessionService sessionService) {
        this.sessionService = sessionService;
    }

    public String download(String path) {
        RemoteSession session = sessionService.requireUsableSession();
        // Use the exact verified session to send the request.
        // The remote server must still validate the token/session upon receiving the request.
        return session.download(path);
    }
}
~~~

If the session can be closed concurrently, `requireUsableSession()` should return a handle/lease with an explicit lifecycle or synchronize closing and usage. Simply reading a `connected` boolean and then using an object that may already be closed still leaves a race condition.

## 10. Availability is not authorization

Hiding or marking a command unavailable is not a security mechanism. Users may invoke the service through another entry point, another command, or another API. Access permissions must be verified in the service or authoritative security layer.

For instance, a provider might check whether the current user has an operator role to display understandable command statuses. Yet `ReleaseService.publish(...)` must still perform authorization for the caller before changing state. Never rely on a command not appearing in help to protect data.

Similarly, availability does not replace parameter validation. Providers typically check command-wide state; conditions depending on `releaseId`, `accountId`, or specific options must be checked again after parameters are parsed and before business operations execute.

## 11. Writing efficient and testable providers

An `AvailabilityProvider` may be invoked many times whenever the shell needs to determine whether a command is available. Therefore, a provider should:

- Only read state—never update databases, send state-changing requests, or open connection sessions.
- Return fast; avoid querying multiple systems or making lengthy network calls on every check.
- Return specific, concise reasons with remediation guidance.
- Never expose secrets or internal details.
- Read the same state source used by the service for execution, avoiding two independent copies of state that easily diverge.
- Handle unknown states conservatively. If a safe condition cannot be confirmed, return unavailable with an appropriate reason rather than defaulting to available.

Do not cache availability for long periods if state can change rapidly. If caching is required to reduce load, define a TTL and invalidation strategy, and still re-verify authoritative state inside the service before mutating.

## 12. Testing availability and execution-time re-checks

Tests should verify both the command experience and the safety of the operation.

### Testing the provider

For the publishing window:

- When the window is open, the provider returns `Availability.available()`.
- When the window is closed, the provider returns `Availability.unavailable(...)` with a user-displayable reason.
- The provider invokes no data-writing methods or side effects.

Unit test example:

~~~java
@Test
void shouldBeUnavailableWhenPublishingWindowIsClosed() {
    when(windowQuery.isOpenNow()).thenReturn(false);

    Availability availability = provider.get();

    assertThat(availability.isAvailable()).isFalse();
    assertThat(availability.reason())
            .contains("publishing window is closed");
    verify(windowQuery).isOpenNow();
}
~~~

### Testing state changing between availability and invocation

This is the most important test case:

1. Initially the publishing window is open; the provider returns available.
2. Close the publishing window before calling the service.
3. Call `releaseService.publish(...)`.
4. Verify the service reads the new state, throws an appropriate error, and does not transition the release to `PUBLISHING`.

### Testing two concurrent executions

Send two concurrent publish requests for the same release. Only one request succeeds in transitioning state; the other receives a conflict or state error. Verify the database contains only one valid state transition and only one deployment request is emitted.

### Testing expired remote sessions

The provider may return available while the session is still open client-side. Simulate session expiration before the service sends the request and verify the service rejects it or the server returns an authentication error; never record a successful file download.

## 13. Workflow for designing state-dependent commands

When a command can only run in certain states, follow this sequence:

1. Identify states that allow and states that block the operation.
2. Identify the authoritative state source: database, session service, or external system.
3. Write an `AvailabilityProvider` that only reads state and produces clear reasons.
4. Attach the provider to the command via `@Command(availabilityProvider = "...")` or `Command.Builder.availabilityProvider(...)`.
5. Inside the service, re-read state right before mutating or sending an external request.
6. Use transactions, pessimistic locks, optimistic versions, or conditional updates to handle concurrent changes.
7. Check permissions at the business layer; do not use availability as a security mechanism.
8. Test available/unavailable states, TOCTOU scenarios, and concurrent requests.

## Conclusion

Spring Shell 4.x uses `Availability` and `AvailabilityProvider` to indicate whether a command can execute and explain why when it is unavailable. This mechanism improves help and user feedback. State can still change between when the provider checks and when the command executes, so the service must re-verify authoritative preconditions immediately before critical operations. Combining re-checks with transactions, locks, or conditional updates prevents acting on stale state and reduces the risk of duplicate execution or invalid updates.

## References

- [Spring Shell 4.x – Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.0.4 API – Availability](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/Availability.html)
- [Spring Shell 4.0.4 API – AvailabilityProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/AvailabilityProvider.html)
- [Spring Shell 4.0.4 API – `@Command`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
