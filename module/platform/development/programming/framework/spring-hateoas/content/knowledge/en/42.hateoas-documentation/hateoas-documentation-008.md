# Migration Documentation

## Objectives

Upgrading Spring HATEOAS is more than changing a dependency version. Each major release can change Java APIs, packages, how hypermedia media types are registered, Spring Boot integration, Jackson, and even the representation format sent to clients. If you only fix code so it compiles, the application may still encounter runtime errors or alter the HAL contract that clients rely on.

Migration documentation helps identify changes between the source version and target version, categorize what needs updating, and choose a safe upgrade order. For Spring HATEOAS, read the library's own documentation alongside the migration guides for Spring Boot, Spring Framework, Jackson, and related release notes.

After this lesson, you will be able to:

- Select the right documentation for your source and target versions.
- Distinguish migration guides, release notes, Javadocs, and security advisories.
- Apply major API changes from Spring HATEOAS 0.x to 1.0.
- Recognize platform-level changes when moving to Spring HATEOAS 3.x.
- Plan an upgrade by dependency and API layer.
- Re-test representations, links, affordances, and client traversal after migration.

## What does migration documentation include?

There is no single document describing every change across the entire Spring ecosystem. Use each type of document for a specific question:

| Document | Question to answer | When to read |
|---|---|---|
| Migration guide | What must change when moving from an old version to a new version? | Before starting a major upgrade. |
| Release notes/changelog | What did a specific version add, fix, or remove? | For every minor and patch release. |
| Javadocs | Which methods, constructors, packages, and contracts exist in the current API? | When updating code or replacing deprecated APIs. |
| Spring Boot migration guide | How do platform, starters, auto-configuration, and properties change? | When upgrading Spring Boot alongside HATEOAS. |
| Spring Framework migration guide | What changed in MVC, WebFlux, HTTP converters, and integration APIs? | When changing major Spring Framework versions. |
| Jackson migration guide | How do mappers, packages, modules, and serialization defaults change? | When upgrading Jackson 2 to Jackson 3. |
| Security advisories | Which versions are affected and starting from which version is it patched? | Before choosing a target version and before releasing. |

Documentation must match the version in use. Javadocs for the latest release may contain APIs that do not exist in your project's target version. Likewise, release notes for a recent patch do not replace the migration guide for a major release.

## Identifying source and target versions

Before reading migration guides, record the following details:

- Current Spring Boot version and the latest maintenance release on that branch.
- Current Spring HATEOAS version.
- Which BOM manages Spring Framework and Spring Security.
- Java, Servlet container, or reactive runtime versions.
- Jackson and custom serialization modules.
- Advertised media types, such as HAL, HAL-FORMS, or Problem Details.
- Deprecated APIs currently used in the codebase.

If using Spring Boot, prefer letting Spring Boot dependency management select compatible versions. Avoid upgrading Spring HATEOAS or Spring Framework individually beyond the release train managed by Boot. If managing dependencies directly, verify each component's compatibility matrix before changing versions.

A migration path must have a clear version pair, for example:

~~~text
Source: Spring Boot 3.x + Spring HATEOAS 2.x
Target: Spring Boot 4.x + Spring HATEOAS 3.x
~~~

Do not assume every application on HATEOAS 2.x requires the exact same changes. A project with custom media types, Jackson modules, or code using deprecated APIs will require more steps than a project using only EntityModel and default HAL.

## Major changes from Spring HATEOAS 0.x to 1.0

Spring HATEOAS 1.0 was a major API restructuring. Its goal was to use names that accurately reflect representation models and cleanly separate server-side APIs, client-side APIs, and media type implementations.

### Renaming representation models

Old types and their replacements:

| 0.x API | 1.0+ API |
|---|---|
| ResourceSupport | RepresentationModel |
| Resource | EntityModel |
| Resources | CollectionModel |
| PagedResources | PagedModel |
| ResourceAssembler | RepresentationModelAssembler |
| toResource(...) | toModel(...) |
| toResources(...) | toCollectionModel(...) |

For example, old code might declare:

~~~java
class OrderResource extends ResourceSupport {
    private String status;
}
~~~

After migration:

~~~java
import org.springframework.hateoas.RepresentationModel;

class OrderModel extends RepresentationModel<OrderModel> {
    private String status;
}
~~~

For assemblers, interface and method names also changed:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

class OrderAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderModel>> {

    @Override
    public EntityModel<OrderModel> toModel(Order order) {
        return EntityModel.of(new OrderModel());
    }
}
~~~

Do not just rename classes. Search for old generic types, return types, imports, and method calls across the entire codebase, including tests, custom serializers, and clients.

### Package and API name changes

| Old API | New API or new location |
|---|---|
| LinkDiscoverer | client package |
| LinkBuilder | server package |
| EntityLinks | server package |
| ControllerLinkBuilder | Moved to server.mvc and deprecated; use WebMvcLinkBuilder |
| RelProvider | LinkRelationProvider |
| String relation | LinkRelation |
| VndError | mediatype.vnderror package |

Example creating a link in Spring MVC:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class)
        .findById(order.id()))
        .withSelfRel();
~~~

When switching from RelProvider to LinkRelationProvider, check custom interface implementations. The new API returns LinkRelation instead of String; implementations and relation consumers must be adjusted for the new type.

### RepresentationModel.getLinks() returns Links

In the new API, getLinks() returns a Links object instead of List<Link>. Links provides an API for combining, filtering, and operating on a set of links. If old code declared directly:

~~~java
List<Link> links = model.getLinks();
~~~

migrate to using the Links type or convert to a Java collection at the required boundary:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Links;

Links links = model.getLinks();
boolean hasSelf = links.hasLink(IanaLinkRelations.SELF);
~~~

Do not force every call site back to List<Link> if the logic can use Links operations directly.

## Migration script for the 1.0 step

The Spring HATEOAS 1.0 documentation provides a migration script to replace moved imports and static method references. The script is designed to run from the application root and inspects Java files by default.

The script can help:

- Replace certain old class names with new names.
- Update imports for APIs that moved packages.
- Adjust certain static method references.

The script does not guarantee fixing the entire codebase. It cannot automatically understand every generic type, custom media type, business logic, or JSON contract of the application.

Safe usage workflow:

1. Create a migration branch and ensure a clean working tree.
2. Read the official guide to obtain the exact script for the 0.x to 1.0 step.
3. Run the script on the migration branch per project instructions.
4. Review the entire diff, especially imports, generic types, and method references.
5. Fix parts the script could not recognize.
6. Compile and run tests before upgrading other dependencies.

Do not use the migrate-to-1.0.sh script as a general upgrade tool for Spring HATEOAS 2.x or 3.x. It only addresses the changes documented for 1.0.

## Notable changes during 1.0 development

If a project previously used milestones or release candidates, read the corresponding migration notes between pre-releases. For example, 1.0 RC1 notes record:

- Link.andAffordance(...) APIs accepting affordance details were moved to Affordances. Manual construction uses Affordances.of(link).afford(...).
- AffordanceModelFactory.getAffordanceModel(...) changed from ResolvableType to InputPayloadMetadata and PayloadMetadata. Custom media type implementations need to adapt.
- HAL-FORMS adjusted how properties with default values are rendered per the specification, for instance omitting required=false instead of rendering it explicitly.

Milestone/RC changes only apply when your source version was actually the corresponding milestone or release candidate. Do not apply them as new breaking changes for applications already running GA releases.

## Upgrading from Spring HATEOAS 2.x to 3.x

The current reference documentation still retains the detailed migration chapter for 1.0; there is no equivalent single chapter covering every change from 2.x to 3.x. For this upgrade step, combine Spring HATEOAS release notes with the migration guides for Spring Boot, Spring Framework, and Jackson.

Spring HATEOAS 3.x belongs to the Spring Framework 7 and Jackson 3 platform generation. When an application pairs with Spring Boot 4, migration must be treated as a synchronized platform upgrade:

| Component | What to review |
|---|---|
| Spring Boot | Upgrade per the Boot 4 guide; review dependency management, modules, and new starters. |
| Spring Framework | Boot 4 requires Spring Framework 7.x if managing dependencies directly. |
| Java | Spring Boot 4 requires Java 17 or higher. |
| Servlet | MVC applications require a Servlet 6.1 compatible container. |
| Jackson | Spring Boot 4 uses Jackson 3 by default; inspect packages and mapper customization. |
| Spring HATEOAS | Pick a branch compatible with Boot/Framework and use a patched maintenance release. |

Do not upgrade Spring HATEOAS alone to 3.x in an application still pinned to Spring Framework 6.x across the platform. Check the dependency graph and release train before changing versions.

### Jackson 2 to Jackson 3

This is one of the changes most likely to affect custom code. Jackson 3 moves most packages and Maven group IDs from com.fasterxml.jackson to tools.jackson. An important exception is jackson-annotations, which retains the com.fasterxml.jackson.annotation package for compatibility.

Points to review:

- Imports for ObjectMapper, JsonNode, serializers, deserializers, and module classes.
- Manually registered custom Jackson modules.
- Beans and customizers previously built on Jackson2ObjectMapperBuilder.
- Code integrating with message converters.
- Tests comparing JSON as raw strings.
- Changed serialization defaults.

In Spring Boot 4, JSON mappers are auto-configured for Jackson 3. JsonMapper is the JSON-specific mapper type; custom configuration should use JsonMapper.Builder and the corresponding Spring Framework 7 customizers.

Example customizer in the new style:

~~~java
import org.springframework.boot.jackson.autoconfigure.JsonMapperBuilderCustomizer;
import tools.jackson.databind.SerializationFeature;

@Bean
JsonMapperBuilderCustomizer jsonMapperCustomizer() {
    return builder -> builder.enable(SerializationFeature.INDENT_OUTPUT);
}
~~~

This snippet illustrates an application using Spring Boot 4. If an application does not use Boot, mapper configuration depends on Jackson 3 and the message converters provided by Spring Framework 7.

Jackson 3 also changes several serialization defaults. For example, property order may be sorted alphabetically and dates/times serialized as ISO-8601 instead of the old numeric timestamp default. These changes can make HAL JSON snapshot tests differ even when link-building logic has not changed.

If a transition period is needed, Spring Boot 4 offers the spring.jackson.use-jackson2-defaults property to bring some JsonMapper defaults closer to Jackson 2. This is a stepping stone and should not be treated as a substitute for testing and completing the Jackson 3 migration.

### Spring Boot 4 modules and starters

Spring Boot 4 features a smaller, more modular design. When upgrading, review dependencies and starters rather than assuming every old module is pulled in the same way. Boot 4 provides a dedicated starter for Spring HATEOAS; verify the starter in use and required transitive dependencies.

For Spring MVC applications using Spring Boot 4, the starter is:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
~~~

This starter is for Spring MVC and should not be combined with Spring WebFlux. If the application uses WebFlux, depend directly on org.springframework.hateoas:spring-hateoas alongside spring-boot-starter-webflux. Do not include both web stacks just to obtain hypermedia support.

Spring Boot auto-configuration already registers the commonly needed HATEOAS components, so most applications do not need to add @EnableHypermediaSupport manually. If adding the annotation for manual hypermedia control, note that it overrides Boot's configuration and may disable the JsonMapper customization described in the Jackson section.

If an application manages dependencies manually instead of using Boot starters/BOMs, verify that Spring Framework, Spring HATEOAS, Jackson, Reactor, and related libraries are mutually compatible. Do not add version overrides just to force a build to pass without understanding dependency conflicts.

## Reading release notes milestone by milestone

Migration guides help plan major changes. Release notes help catch changes and fixes in individual maintenance releases.

As of November 26, 2026, the official release page lists Spring HATEOAS 3.1.3 as the latest stable release and 3.2.0-RC1 as a pre-release. Reference documentation is currently published at version 3.1.2. This shows that Javadocs/reference guide versions can lag one patch behind the newest release.

When choosing a target version:

1. Identify the branch compatible with the project's Spring Boot and Spring Framework versions.
2. Select the latest maintenance release in that branch.
3. Read release notes from the source version to the target version.
4. Check versioned reference documentation and Javadocs matching the exact version.
5. Read security advisories for the library and transitive dependencies.
6. Only use milestones/RCs when intentionally testing pre-releases.

Do not pick a pre-release for production simply because its version number is higher. Also do not treat a patch release as a harmless dependency bump: patches can alter serializers, parsers, caches, or security behavior.

### Example of why security advisories must be read

In 2026, Spring HATEOAS published patches for issues affecting several maintenance releases, including Collection+JSON/UBER deserialization bugs and potential heap exhaustion from an unbounded internal cache. Patches were published in the 3.0.4 and 2.5.3 release lines.

This example underscores that a migration review must check security advisories, not only compile errors or API deprecations. Open the corresponding advisory to determine the exact affected and patched versions; do not extrapolate scope from one release line to every branch.

## Planning migration by layer

A migration is easier to control when broken into independent layers:

| Layer | Work | Expected outcome |
|---|---|---|
| Dependency | Select compatible BOM and versions. | Dependency tree has no unexpected conflicts. |
| Source API | Replace deprecated/removed APIs, packages, and generic types. | Main and test sources compile. |
| Serialization | Verify Jackson, message converters, and custom media types. | Representations serialize properly. |
| Hypermedia contract | Verify relations, hrefs, templates, embedded resources, and affordances. | Clients still navigate according to the published contract. |
| Runtime | Verify MVC/WebFlux, security, proxies, and auto-configuration. | Application context starts and endpoints function. |
| Security | Read advisories and upgrade to patched releases. | No versions remain in affected ranges. |
| Operations | Check logs, metrics, startup diagnostics, and deployment runtime. | Operable and able to roll back if needed. |

Upgrade in one verifiable change per step. If you simultaneously change Spring Boot, Spring Framework, Jackson, Spring Security, and representation structures in a single massive commit, isolating root causes when tests fail becomes very difficult.

## Pre-code-change checklist

- [ ] Record source and target versions of every dependency.
- [ ] Identify who manages versions: Spring Boot BOM or custom dependency management.
- [ ] Upgrade the application to the latest maintenance release of the current branch before changing major versions.
- [ ] Resolve any remaining deprecation warnings.
- [ ] Read the migration guides for Spring HATEOAS and underlying frameworks.
- [ ] Read release notes for all versions between source and target.
- [ ] Check security advisories and patches.
- [ ] Inventory custom media types, Jackson modules, and custom link discoverers.
- [ ] Save current sample responses to compare contracts.

## Post-upgrade checklist

- [ ] Main and test sources compile.
- [ ] Application context starts with production-equivalent configuration.
- [ ] Controllers generate correct self links and relations.
- [ ] Collection, pagination, and search links preserve URI templates.
- [ ] HAL single-link rendering and embedded relations follow policy.
- [ ] HAL-FORMS affordances and template properties do not change unexpectedly.
- [ ] Problem Details retain correct media types and extension members.
- [ ] Traverson or real clients still locate links and follow relations.
- [ ] Custom Jackson serializers/deserializers and media type modules work.
- [ ] Security filters, forwarded headers, and context paths produce valid links.
- [ ] Integration tests verify Content-Type, status, and response body.
- [ ] Security advisories no longer mark the target version as affected.
- [ ] Monitor startup logs to remove temporary migration warnings.

## Testing hypermedia contracts after migration

Do not merely check whether JSON parses. Clients may rely on link relations and semantics even when specific URIs change.

For example, a HAL contract test can verify:

~~~java
mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$.id").value(orderId.toString()))
        .andExpect(jsonPath("$._links.self.href").exists());
~~~

For each supported media type, save pre-migration sample responses and compare intentionally after migration. Do not snapshot every byte if JSON property order is not part of API semantics. Instead, parse the JSON and verify:

- Media type and HTTP status.
- Relation names and link counts.
- Hrefs, URI templates, and advertised variables.
- Embedded relations and collection structure.
- Affordance metadata and form properties.
- Pagination metadata and filters preserved in self links.

Assertions for relations beyond self must match the specific API's contract. For example, only assert cancel if that relation is advertised for the state and principal used in the fixture; do not assume every representation carries the same action links.

Add traversal tests starting from the entry point and following relations to collections and items. These tests verify clients can actually use the hypermedia contract after serializers or link builders change.

## Common migration mistakes

- **Only changing dependency versions:** compilation may succeed while JSON or links changed; contract tests are needed.
- **Using the 1.0 script for every upgrade:** the script only supports changes documented for 0.x to 1.0.
- **Updating imports while forgetting generic types:** assemblers and collection responses may still use old types.
- **Upgrading Spring HATEOAS in isolation:** dependencies may be incompatible with Boot, Framework, or Jackson.
- **Ignoring Jackson customizations:** custom serializers and message converters may stop working after changing mappers.
- **Comparing JSON as raw strings:** differing property order is not necessarily a semantic change; parse JSON and inspect structure.
- **Running only assembler unit tests:** fails to verify MVC serialization, content negotiation, and request context.
- **Checking only the self link:** clients also depend on search, pagination, action links, embedded resources, and affordances.
- **Using RC versions in production:** pre-releases may still change; pick an appropriate stable maintenance release.
- **Ignoring security advisories:** a version that compiles and passes tests can still fall within an affected range.
- **Not preparing a rollback:** always preserve dependency locks, artifacts, and deployment steps to revert to the source version.

## Recommended migration workflow

1. Lock down source version, target version, and compatibility matrix.
2. Upgrade the source version to the latest maintenance release of the current branch.
3. Read the corresponding migration guides, release notes, Javadocs, and security advisories.
4. Separate changes into dependencies, source APIs, serialization, hypermedia contract, and runtime.
5. Replace deprecated/removed APIs and old packages per the guides.
6. Upgrade Spring Boot, Spring Framework, Jackson, and Spring HATEOAS along a compatible release train.
7. Run compilation and unit tests after each group of changes.
8. Run integration tests and compare sample representations.
9. Run client traversal tests and verify links in a production-like environment.
10. Review startup diagnostics, logs, and security advisories before releasing.

Migration documentation is a map for identifying changes, not an automated script to upgrade an entire application. With Spring HATEOAS, pay close attention to both the Java API and the hypermedia contract clients receive. A migration is complete when the application runs on a compatible dependency set, responses preserve proper semantics, and clients can still discover the API through links.

## References

- Spring HATEOAS Reference Documentation, Migrating to Spring HATEOAS 1.0: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#preface.migrating-to-1.0
- Spring HATEOAS Release Notes: https://github.com/spring-projects/spring-hateoas/releases
- Spring HATEOAS 3.0 Reference Documentation: https://docs.spring.io/spring-hateoas/docs/3.0.x/reference/html/
- Spring HATEOAS 2.5 Reference Documentation: https://docs.spring.io/spring-hateoas/docs/2.5.x/reference/html/
- Spring Boot 4.0 Migration Guide: https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide
- Spring Blog, Introducing Jackson 3 support in Spring: https://spring.io/blog/2025/10/07/introducing-jackson-3-support-in-spring/
- Spring HATEOAS security advisory CVE-2026-41006: https://github.com/advisories/GHSA-7fxc-486f-32q9
- Spring HATEOAS security advisory CVE-2026-41007: https://github.com/advisories/GHSA-439x-6767-44cv
