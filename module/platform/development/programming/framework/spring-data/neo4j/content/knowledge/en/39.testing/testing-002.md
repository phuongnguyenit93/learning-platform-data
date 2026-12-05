# Testing the Domain Model Without Neo4j

## Objectives

After this lesson, you will be able to:

- Identify which business rules can be tested directly in Java without starting Neo4j.
- Test value objects, aggregates, and relationships with properties using JUnit.
- Verify graph model invariants such as unique membership, ownership, and valid relationships.
- Test application services through repository ports using mocks, stubs, or fakes.
- Make tests deterministic by controlling time and identifier generation.
- Distinguish domain model unit tests from testing SDN mapping, Cypher, and transactions.
- Avoid turning unit tests into an unreliable database simulation.

## 1. Why Can the Domain Model Be Tested Without Neo4j?

Spring Data Neo4j (SDN) provides the persistence layer for mapping domain objects to nodes, relationships, and properties. However, rules such as "a team must have at least one owner", "a member cannot join twice", or "only an owner may add members" are application Java rules.

These rules do not need a database to verify. They can run in memory with plain objects.

A graph application can typically be divided into these parts:

~~~text
Domain model
  - Value objects
  - Node concepts / aggregates
  - Relationship concepts
  - Business rules
        |
        v
Application service
  - Orchestrates use cases
  - Calls repository ports
  - Obtains time / identifiers via dependencies
        |
        v
Persistence adapter
  - Spring Data Neo4j repository
  - Neo4jTemplate / Neo4jClient
  - Mapping and Cypher
        |
        v
Neo4j database
~~~

Domain model unit tests focus on the first part. Application service tests can replace the persistence adapter with a mock or fake. Since no Cypher queries or database mappings are executed, the tests do not need a Neo4j server, transaction manager, or Spring ApplicationContext.

This does not mean every test in a Neo4j application can skip the database. When you need to confirm labels, relationship types, relationship directions, property mapping, Cypher, or transactions actually work, proper integration tests are required.

Even if the class under test is annotated with `@Node` or `@RelationshipProperties`, you can still instantiate it as a plain Java object and invoke its business methods without Neo4j. However, such a unit test only verifies Java behavior; it does not confirm that SDN interprets or maps the annotations properly.

## 2. Distinguishing Test Types

| Test Type | Target | Neo4j Needed? | Example |
|---|---|---:|---|
| Domain unit test | Value objects, aggregates, relationship rules | No | Forbid removing the last owner |
| Application service unit test | Use cases and interaction with repository ports | No | Add member and save aggregate |
| Pure mapper test | Hand-written Java conversion functions | No | Convert Membership to persistence model |
| SDN mapping test | SDN entity, relationship, and property mapping | Yes | Verify RelationshipProperties are saved properly |
| Repository/Cypher integration test | Queries, projections, custom repository methods | Yes | Verify Query returns expected results |
| Transaction integration test | Commit, rollback, and concurrency | Yes | Two write operations join the same transaction |

Choose the test type based on what needs to be proven. If the rule is purely a calculation or condition on objects, a unit test is sufficient. If the question involves how SDN communicates with Neo4j, a unit test cannot prove it.

## 3. Example Model: Team and Membership

Suppose the application manages working teams. A Team is an aggregate root; each member is linked to a team through a Membership relationship.

This relationship has its own business properties:

- memberId: member identifier.
- role: role in the team, such as OWNER or MEMBER.
- joinedAt: timestamp of joining.

Rules:

1. The team name must not be blank and is trimmed of leading/trailing whitespace.
2. Each member has only one Membership in a Team.
3. Only an owner may add, change roles of, or remove members.
4. A Team must always have at least one owner.
5. The last owner cannot be demoted or removed.
6. When changing roles, the Membership's joinedAt is preserved.

These are rules of the domain model. They do not depend on whether the relationship is stored via @Relationship, @RelationshipProperties, or manual Cypher.

### Value objects and relationship model

TeamId and MemberId protect identifier format:

~~~java
public record TeamId(String value) {

    public TeamId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Team ID must not be blank"
            );
        }
    }
}
~~~

~~~java
public record MemberId(String value) {

    public MemberId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Member ID must not be blank"
            );
        }
    }
}
~~~

Role:

~~~java
public enum TeamRole {
    OWNER,
    MEMBER
}
~~~

Membership represents a relationship with its own data:

~~~java
import java.time.Instant;
import java.util.Objects;

public record Membership(
    MemberId memberId,
    TeamRole role,
    Instant joinedAt
) {

    public Membership {
        Objects.requireNonNull(memberId, "memberId is required");
        Objects.requireNonNull(role, "role is required");
        Objects.requireNonNull(joinedAt, "joinedAt is required");
    }
}
~~~

A test for the value object can verify required fields and equality:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class MembershipTest {

    @Test
    void keepsRelationshipProperties() {
        Instant joinedAt = Instant.parse("2026-01-10T09:00:00Z");

        Membership membership = new Membership(
            new MemberId("member-10"),
            TeamRole.MEMBER,
            joinedAt
        );

        assertThat(membership.memberId())
            .isEqualTo(new MemberId("member-10"));
        assertThat(membership.role()).isEqualTo(TeamRole.MEMBER);
        assertThat(membership.joinedAt()).isEqualTo(joinedAt);
    }

    @Test
    void requiresMemberEndpointAndRelationshipProperties() {
        assertThatThrownBy(() ->
            new Membership(
                null,
                TeamRole.MEMBER,
                Instant.parse("2026-01-10T09:00:00Z")
            )
        ).isInstanceOf(NullPointerException.class);
    }
}
~~~

This test runs completely inside the JVM. It verifies the semantics and validity of the relationship model; it does not check which type or direction is used to store the relationship in Neo4j.

## 4. Placing Invariants in the Aggregate

Rules affecting multiple Memberships should be enforced on Team, rather than letting controllers or repositories decide on their own.

Aggregate example:

~~~java
import java.time.Instant;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class Team {

    private final TeamId id;
    private String name;
    private final Map<MemberId, Membership> memberships =
        new LinkedHashMap<>();

    public Team(
            TeamId id,
            String name,
            MemberId firstOwner,
            Instant createdAt
    ) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.name = normalizeName(name);

        Membership ownerMembership = new Membership(
            firstOwner,
            TeamRole.OWNER,
            createdAt
        );

        memberships.put(firstOwner, ownerMembership);
    }

    public void addMember(
            MemberId actorId,
            MemberId newMemberId,
            Instant joinedAt
    ) {
        requireOwner(actorId);

        if (memberships.containsKey(newMemberId)) {
            throw new DomainRuleViolation(
                "Member already belongs to this team"
            );
        }

        memberships.put(
            newMemberId,
            new Membership(newMemberId, TeamRole.MEMBER, joinedAt)
        );
    }

    public void changeRole(
            MemberId actorId,
            MemberId targetId,
            TeamRole newRole
    ) {
        requireOwner(actorId);
        Objects.requireNonNull(newRole, "newRole is required");

        Membership current = membershipOf(targetId)
            .orElseThrow(() ->
                new DomainRuleViolation("Member does not belong to this team")
            );

        if (current.role() == newRole) {
            return;
        }

        if (current.role() == TeamRole.OWNER
                && newRole != TeamRole.OWNER
                && ownerCount() == 1) {
            throw new DomainRuleViolation(
                "A team must have at least one owner"
            );
        }

        memberships.put(
            targetId,
            new Membership(targetId, newRole, current.joinedAt())
        );
    }

    public void removeMember(MemberId actorId, MemberId targetId) {
        requireOwner(actorId);

        Membership target = membershipOf(targetId)
            .orElseThrow(() ->
                new DomainRuleViolation("Member does not belong to this team")
            );

        if (target.role() == TeamRole.OWNER && ownerCount() == 1) {
            throw new DomainRuleViolation(
                "The last owner cannot be removed"
            );
        }

        memberships.remove(targetId);
    }

    private void requireOwner(MemberId actorId) {
        Membership actor = membershipOf(actorId)
            .orElseThrow(() ->
                new DomainRuleViolation("Actor is not a team member")
            );

        if (actor.role() != TeamRole.OWNER) {
            throw new DomainRuleViolation(
                "Only an owner can manage team membership"
            );
        }
    }

    private int ownerCount() {
        return (int) memberships.values().stream()
            .filter(m -> m.role() == TeamRole.OWNER)
            .count();
    }

    private static String normalizeName(String value) {
        if (value == null || value.isBlank()) {
            throw new DomainRuleViolation(
                "Team name must not be blank"
            );
        }

        return value.trim();
    }

    public TeamId id() {
        return id;
    }

    public String name() {
        return name;
    }

    public boolean hasMember(MemberId memberId) {
        return memberships.containsKey(memberId);
    }

    public Optional<Membership> membershipOf(MemberId memberId) {
        return Optional.ofNullable(memberships.get(memberId));
    }

    public Collection<Membership> memberships() {
        return List.copyOf(memberships.values());
    }
}
~~~

Domain exception:

~~~java
public class DomainRuleViolation extends RuntimeException {

    public DomainRuleViolation(String message) {
        super(message);
    }
}
~~~

This aggregate uses an in-memory Map to look up Membership by member ID. That is the structure of the domain model; it does not mean the database must store the graph as a map. The SDN adapter can map the Membership collection into relationships with properties according to the persistence design.

## 5. Testing Aggregate Rules

Unit tests should focus on observable behavior. There is no need to access private fields, create a Spring context, or mock Neo4j.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class TeamTest {

    private static final Instant CREATED_AT =
        Instant.parse("2026-01-10T09:00:00Z");

    private Team team;
    private MemberId ownerId;
    private MemberId memberId;

    @BeforeEach
    void setUp() {
        ownerId = new MemberId("owner-1");
        memberId = new MemberId("member-2");

        team = new Team(
            new TeamId("team-1"),
            "  Graph Platform  ",
            ownerId,
            CREATED_AT
        );
    }

    @Test
    void trimsNameAndCreatesFirstOwner() {
        assertThat(team.name()).isEqualTo("Graph Platform");
        assertThat(team.membershipOf(ownerId))
            .hasValueSatisfying(membership -> {
                assertThat(membership.role()).isEqualTo(TeamRole.OWNER);
                assertThat(membership.joinedAt()).isEqualTo(CREATED_AT);
            });
    }

    @Test
    void ownerCanAddMember() {
        Instant joinedAt = Instant.parse("2026-01-11T10:30:00Z");

        team.addMember(ownerId, memberId, joinedAt);

        assertThat(team.membershipOf(memberId))
            .hasValueSatisfying(membership -> {
                assertThat(membership.role()).isEqualTo(TeamRole.MEMBER);
                assertThat(membership.joinedAt()).isEqualTo(joinedAt);
            });
    }

    @Test
    void cannotAddTheSameMemberTwice() {
        team.addMember(ownerId, memberId, CREATED_AT);

        assertThatThrownBy(() ->
            team.addMember(ownerId, memberId, CREATED_AT)
        )
            .isInstanceOf(DomainRuleViolation.class)
            .hasMessage("Member already belongs to this team");

        assertThat(team.memberships()).hasSize(2);
    }

    @Test
    void nonOwnerCannotAddMember() {
        team.addMember(ownerId, memberId, CREATED_AT);

        assertThatThrownBy(() ->
            team.addMember(memberId, new MemberId("member-3"), CREATED_AT)
        )
            .isInstanceOf(DomainRuleViolation.class)
            .hasMessage("Only an owner can manage team membership");

        assertThat(team.memberships()).hasSize(2);
    }

    @Test
    void cannotRemoveTheLastOwner() {
        assertThatThrownBy(() ->
            team.removeMember(ownerId, ownerId)
        )
            .isInstanceOf(DomainRuleViolation.class)
            .hasMessage("The last owner cannot be removed");

        assertThat(team.membershipOf(ownerId)).isPresent();
    }

    @Test
    void cannotDemoteTheLastOwner() {
        assertThatThrownBy(() ->
            team.changeRole(ownerId, ownerId, TeamRole.MEMBER)
        )
            .isInstanceOf(DomainRuleViolation.class)
            .hasMessage("A team must have at least one owner");

        assertThat(team.membershipOf(ownerId))
            .get()
            .extracting(Membership::role)
            .isEqualTo(TeamRole.OWNER);
    }

    @Test
    void changingRoleKeepsOriginalJoinedAt() {
        team.addMember(ownerId, memberId, CREATED_AT);

        team.changeRole(ownerId, memberId, TeamRole.OWNER);

        assertThat(team.membershipOf(memberId))
            .hasValueSatisfying(membership -> {
                assertThat(membership.role()).isEqualTo(TeamRole.OWNER);
                assertThat(membership.joinedAt()).isEqualTo(CREATED_AT);
            });
    }

    @Test
    void ownerCanBeRemovedWhenAnotherOwnerRemains() {
        team.addMember(ownerId, memberId, CREATED_AT);
        team.changeRole(ownerId, memberId, TeamRole.OWNER);

        team.removeMember(ownerId, ownerId);

        assertThat(team.hasMember(ownerId)).isFalse();
        assertThat(team.membershipOf(memberId))
            .get()
            .extracting(Membership::role)
            .isEqualTo(TeamRole.OWNER);
    }
}
~~~

These tests verify both successful outcomes and the state after a rule rejects an operation. When an action fails, the aggregate must remain in a valid state.

### Testing input data with parameterized tests

When multiple values must obey the same rule, use ParameterizedTest to avoid duplicating test methods:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class TeamNameTest {

    @ParameterizedTest
    @ValueSource(strings = {"", " ", "   ", "\t"})
    void rejectsBlankName(String name) {
        assertThatThrownBy(() ->
            new Team(
                new TeamId("team-1"),
                name,
                new MemberId("owner-1"),
                Instant.parse("2026-01-10T09:00:00Z")
            )
        ).isInstanceOf(DomainRuleViolation.class);
    }
}
~~~

You can write an additional separate test for null, since ValueSource does not supply null values.

## 6. Testing Application Services Through Repository Ports

The domain model usually does not read or write to the database itself. The application service orchestrates the use case and depends on an abstraction to persist aggregates.

Repository port:

~~~java
import java.util.Optional;

public interface TeamRepository {

    Optional<Team> findById(TeamId id);

    Team save(Team team);
}
~~~

The application service accepts a Clock so time can be controlled in tests:

~~~java
import java.time.Clock;

public class TeamApplicationService {

    private final TeamRepository teams;
    private final Clock clock;

    public TeamApplicationService(
            TeamRepository teams,
            Clock clock
    ) {
        this.teams = teams;
        this.clock = clock;
    }

    public void addMember(
            TeamId teamId,
            MemberId actorId,
            MemberId newMemberId
    ) {
        Team team = teams.findById(teamId)
            .orElseThrow(() ->
                new TeamNotFoundException(teamId)
            );

        team.addMember(actorId, newMemberId, clock.instant());
        teams.save(team);
    }
}
~~~

Exception for when a team is not found:

~~~java
public class TeamNotFoundException extends RuntimeException {

    public TeamNotFoundException(TeamId teamId) {
        super("Team not found: " + teamId.value());
    }
}
~~~

The repository port can be implemented with Spring Data Neo4j in the persistence adapter. In unit tests of the application service, you only need a mock or fake implementing this interface.

## 7. Using Mocks to Verify Use-Case Orchestration

Mocks are appropriate when you want to verify that the application service calls dependencies correctly:

- Look up the aggregate by ID.
- Do not save if the aggregate does not exist.
- Do not save if a domain rule rejects the operation.
- Save the aggregate after a valid change.

Example using JUnit 5, Mockito, and AssertJ:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.ArgumentMatchers.any;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TeamApplicationServiceTest {

    private static final Instant NOW =
        Instant.parse("2026-02-01T12:00:00Z");

    @Mock
    private TeamRepository teams;

    private TeamApplicationService service;
    private Team team;
    private TeamId teamId;
    private MemberId ownerId;
    private MemberId newMemberId;

    @BeforeEach
    void setUp() {
        Clock fixedClock = Clock.fixed(NOW, ZoneOffset.UTC);
        service = new TeamApplicationService(teams, fixedClock);

        teamId = new TeamId("team-1");
        ownerId = new MemberId("owner-1");
        newMemberId = new MemberId("member-2");

        team = new Team(
            teamId,
            "Graph Platform",
            ownerId,
            Instant.parse("2026-01-01T00:00:00Z")
        );
    }

    @Test
    void addsMemberAndSavesUpdatedAggregate() {
        when(teams.findById(teamId)).thenReturn(Optional.of(team));

        service.addMember(teamId, ownerId, newMemberId);

        ArgumentCaptor<Team> captor =
            ArgumentCaptor.forClass(Team.class);

        verify(teams).save(captor.capture());

        assertThat(captor.getValue().membershipOf(newMemberId))
            .hasValueSatisfying(membership -> {
                assertThat(membership.role()).isEqualTo(TeamRole.MEMBER);
                assertThat(membership.joinedAt()).isEqualTo(NOW);
            });
    }

    @Test
    void doesNotSaveWhenTeamDoesNotExist() {
        when(teams.findById(teamId)).thenReturn(Optional.empty());

        assertThatThrownBy(() ->
            service.addMember(teamId, ownerId, newMemberId)
        ).isInstanceOf(TeamNotFoundException.class);

        verify(teams, never()).save(any());
    }

    @Test
    void doesNotSaveWhenDomainRuleRejectsActor() {
        when(teams.findById(teamId)).thenReturn(Optional.of(team));

        MemberId unknownActor = new MemberId("not-a-member");

        assertThatThrownBy(() ->
            service.addMember(teamId, unknownActor, newMemberId)
        ).isInstanceOf(DomainRuleViolation.class);

        verify(teams, never()).save(any());
        assertThat(team.hasMember(newMemberId)).isFalse();
    }
}
~~~

Mocks verify the interaction contract between the application service and the repository port. They do not prove that the SDN repository actually writes the right nodes or relationships. That is the responsibility of persistence/integration tests.

If a test only needs to verify a business outcome, there is no need to assert every internal call. Prefer checking the final state or use-case result; only verify interactions when calling or not calling a dependency is a crucial part of the behavior.

## 8. When to Use a Fake Repository?

A fake is a simple, in-memory implementation that obeys the contract of the repository port. It is useful when testing multi-step business workflows without wanting to configure numerous stubs.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemoryTeamRepository implements TeamRepository {

    private final Map<TeamId, Team> store = new HashMap<>();

    public void addFixture(Team team) {
        store.put(team.id(), team);
    }

    @Override
    public Optional<Team> findById(TeamId id) {
        return Optional.ofNullable(store.get(id));
    }

    @Override
    public Team save(Team team) {
        store.put(team.id(), team);
        return team;
    }
}
~~~

Example testing a use case with a fake:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void addsMemberToExistingTeamUsingInMemoryRepository() {
    TeamId teamId = new TeamId("team-1");
    MemberId ownerId = new MemberId("owner-1");
    MemberId memberId = new MemberId("member-2");

    Team team = new Team(
        teamId,
        "Graph Platform",
        ownerId,
        Instant.parse("2026-01-01T00:00:00Z")
    );

    InMemoryTeamRepository repository =
        new InMemoryTeamRepository();
    repository.addFixture(team);

    TeamApplicationService service =
        new TeamApplicationService(
            repository,
            Clock.fixed(
                Instant.parse("2026-02-01T12:00:00Z"),
                ZoneOffset.UTC
            )
        );

    service.addMember(teamId, ownerId, memberId);

    assertThat(repository.findById(teamId))
        .get()
        .satisfies(saved ->
            assertThat(saved.hasMember(memberId)).isTrue()
        );
}
~~~

This fake only simulates saving and finding aggregates in memory. Do not add a Cypher parser, transaction engine, or SDN emulation mechanism to the fake. Such a simulation easily diverges from real database behavior and creates a false sense of security.

## 9. Testing Relationships as Part of the Graph Model

Relationships can carry business properties, so you need to test both ends of the link and the data on the relationship.

Example with Membership:

- Has the right memberId to link.
- Role is right after adding or changing.
- joinedAt does not change when only the role is changed.
- Does not create two Membership relationships for the same member in the same Team.
- Does not remove the relationship if the operation violates an aggregate invariant.

Specify clearly whether a collection requires ordering. If ordering is not a business rule, do not write tests that depend on the iteration order of a Map, Set, or query result.

If a relationship has a direction, type, or cardinality that SDN must map accurately, domain unit tests only confirm the business semantics. For example, testing Membership cannot prove SDN stored the relationship in the direction `Team-[:HAS_MEMBER]->Member`. You need an integration test for that mapping.

## 10. Controlling Time, UUIDs, and Non-Deterministic Dependencies

Tests often become flaky when business code directly calls:

- Instant.now().
- LocalDateTime.now().
- UUID.randomUUID().
- Random number generators.
- External services or environment variables.

Extract sources of variability into replaceable dependencies.

For time, use Clock:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-02-01T12:00:00Z"),
    ZoneOffset.UTC
);
~~~

For identifiers, you can define a port:

~~~java
public interface IdGenerator {
    String nextId();
}
~~~

In tests, supply an implementation that returns a fixed ID. That way, tests do not have to guess random values and can assert exact results.

Do not use `Thread.sleep()` to wait for time to pass in tests. Control the clock and pass deterministic timestamps instead.

## 11. What Unit Tests Cannot Prove

Running without Neo4j means tests do not run the Neo4j query engine or SDN mapping infrastructure. Therefore, you cannot use unit tests to conclude that the following behaviors work properly:

| What to Verify | Why Unit Tests Are Not Enough |
|---|---|
| @Node maps the right label | Requires verifying SDN mapping |
| @Relationship has the right type and direction | Requires reading the graph after writing |
| @RelationshipProperties saves the right properties | Requires inspecting actual records in Neo4j |
| Repository query returns the right results | Requires executing Cypher |
| MERGE handles duplicate data properly | Requires running queries on the database |
| Transaction rolls back properly | Requires observing state after the transaction |
| Indexes/constraints are created and enforced | Requires checking database schema |
| Locking or optimistic versioning works | Requires testing with concurrent transactions |

Do not add `@DataNeo4jTest` to a unit test just to be able to inject a repository. That test slice is meant for testing SDN integration and requires appropriate Neo4j connection configuration. SDN documentation also notes that `@DataNeo4jTest` provides the transaction manager, client, template, and repository infrastructure, but does not supply a database or connection settings by itself. You can use Testcontainers or the Neo4j Test Harness for those tests.

## 12. Suggested Test Directory Structure

Organizing tests by application layer helps readers understand what each test protects:

~~~text
src
├── main
│   └── java
│       └── ...
│           ├── domain
│           │   ├── Team.java
│           │   ├── Membership.java
│           │   └── TeamRole.java
│           ├── application
│           │   └── TeamApplicationService.java
│           └── persistence
│               └── neo4j
│                   └── TeamRepositoryAdapter.java
└── test
    └── java
        └── ...
            ├── domain
            │   └── TeamTest.java
            ├── application
            │   └── TeamApplicationServiceTest.java
            └── persistence
                └── neo4j
                    └── TeamRepositoryIntegrationTest.java
~~~

`domain` and `application` tests run fast without Neo4j. `persistence/neo4j` is for tests that need to verify real adapters, mappings, or queries.

Directory names are just suggestions; keep the organization aligned with the current module's structure.

## 13. Testing Dependencies

If using Spring Boot, the standard test dependency is:

~~~gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

This starter provides commonly used testing tools such as JUnit Jupiter, Mockito, and AssertJ under Spring Boot's dependency management.

If not using Spring Boot, you can declare JUnit Jupiter, Mockito, and AssertJ individually:

~~~gradle
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter")
    testImplementation("org.assertj:assertj-core")
}
~~~

JUnit parameterized tests require the `junit-jupiter-params` module; when using the Spring Boot test starter or an aggregate dependency, check the dependency tree to ensure this module is present.

There is no need to add Neo4j Driver, Testcontainers, or the SDN test slice just to run the pure Java unit tests in this lesson.

## 14. Domain Unit Test Design Checklist

Before wrapping up a group of tests, verify:

- Each test expresses a meaningful rule or behavior.
- Both success and rejection paths are tested.
- After an error, the aggregate state remains valid.
- Relationship properties are verified along with the link.
- Tests do not depend on collection ordering unless required by the business logic.
- Time and identifiers are controlled.
- Mocks only verify necessary interactions.
- Fakes do not attempt to emulate Neo4j or Cypher.
- Do not start a Spring context when a test only needs Java objects.
- Mapping, query, and transaction behaviors are reserved for integration tests.

## 15. Practice Exercises

Extend the Team model with the rule: a Team can have multiple Members, but only an Owner may change roles; a Team cannot lose its last Owner.

Tasks:

1. Implement the TeamId and MemberId value objects.
2. Implement Membership with memberId, role, and joinedAt.
3. Create the Team aggregate with at least one owner.
4. Write tests creating a Team with a valid name and rejecting blank names.
5. Write tests adding a member and rejecting duplicate members.
6. Write tests confirming regular members cannot manage membership.
7. Write tests confirming the last owner cannot be removed or demoted.
8. Write tests changing a role while preserving joinedAt.
9. Write the TeamRepository port and TeamApplicationService.
10. Use `Clock.fixed` to test the timestamp when adding a member.
11. Write service tests using Mockito or InMemoryTeamRepository.
12. List the rules that will require integration tests when Team and Membership are mapped to Neo4j.

Self-check questions:

- Why can domain rules be tested without Neo4j?
- How should a relationship with properties be tested?
- When should you use a mock and when should you use a fake?
- Why should a fake repository not simulate Cypher?
- How does `Clock.fixed` keep tests deterministic?
- Can unit tests prove relationship direction?
- When are DataNeo4jTest or Testcontainers needed?
- Why is testing the state after a failed operation important?
- Why should you avoid inspecting private fields directly?

## Conclusion

The domain model of a Spring Data Neo4j application still consists of Java objects that can be tested independently. Value objects, aggregates, and relationships with properties can be verified with JUnit without starting Neo4j. Application services can also be tested via repository ports using mocks or fakes, while using Clock and ID generators to eliminate sources of variability.

Use unit tests to protect business rules and integration tests to verify SDN mapping, Cypher, repositories, and transactions. Keeping both scopes distinct keeps tests fast, easy to understand, and immediately tells you whether a failure lies in the domain model or in the persistence layer.

## References

- [Spring Data Neo4j: Testing with Spring Boot and DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Boot: Testing Spring Boot applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [JUnit 5 User Guide: Writing tests and parameterized tests](https://docs.junit.org/current/user-guide/)
- [Mockito: Documentation](https://site.mockito.org/)
- [AssertJ: Core assertions](https://assertj.github.io/doc/)
