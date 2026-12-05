# Looking up standard relations

## Objectives

After this lesson, you will be able to look up link relations in the IANA Link Relations Registry, accurately read the description and reference documentation, determine the relationship direction between the current resource and the target resource, choose the right standard relation for an API, and use the corresponding constants in Spring HATEOAS. You will also be able to recognize when an extension relation URI is needed and test serialized relations in HAL.

## 1. What does a link relation describe?

A hypermedia link connects the current resource to a target resource. A link relation describes the meaning of that connection.

A link can be read as a sentence:

> The current resource has relation **R** to the target resource.

Example:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "collection": {
      "href": "/orders"
    },
    "related": {
      "href": "/customers/7"
    }
  }
}
```

In the response above:

- `self` identifies the URI of the current resource itself.
- `collection` indicates that the target is the collection containing the current resource.
- `related` is a standard relation indicating that the target is related to the order. If the client needs to distinguish clearly that this is the order's customer, the API can use an extension relation URI as shown later.

A relation is not an endpoint name, HTTP method, or media type. It describes the semantics of the relationship between the link context and the link target. For example, the `search` relation states that the target can be used to search related resources; the relation itself does not assert whether the endpoint uses GET or POST. The method and input data can be described further using affordances or an appropriate hypermedia format.

## 2. The IANA Link Relations Registry is the primary reference

IANA maintains the **Link Relations Registry** to publish registered relations. Each entry typically has the following fields:

| Field | Why read it |
|---|---|
| Relation Name | Official token used in the `rel` attribute |
| Description | Meaning of the relation, especially the relationship between context and target |
| Reference | RFC or specification explaining the semantics |
| Notes | Additional notes, use cases, or relationships to other relations |

Registry page: [IANA – Link Relations](https://www.iana.org/assignments/link-relations).

The registry is available in HTML, CSV, XML, and TXT formats. For quick lookups, you can search for a relation name on the HTML page. For automated checks or comparing multiple entries, CSV/XML is more useful.

The IANA registry may be updated over time. Look it up directly when designing a new API or reviewing relations, rather than relying on a list copied from an old article.

## 3. Process for looking up a relation

Do not choose a relation merely because its English name sounds fitting. Check in order:

1. **Identify the context:** which response or resource contains the link?
2. **Identify the target:** which resource will the link take the client to?
3. **Write the relationship sentence:** “How does the context relate to the target?”
4. **Find the Relation Name:** search for a matching token in the IANA registry.
5. **Read the Description:** verify that the description matches the relationship direction and actual intent.
6. **Open the Reference:** read the specification if semantics remain ambiguous or have specialized constraints.
7. **Check Notes:** see whether the relation has synonyms, an inverse relation, or usage restrictions.
8. **Check Spring HATEOAS:** determine whether the framework provides a corresponding constant in `IanaLinkRelations`.

For example, if an order representation provides a link to the collection containing it, the relationship sentence is:

> The current order belongs to the order collection.

The `collection` relation fits because the registry defines the target as the resource representing the context's collection. Using `item` or `related` instead would convey different semantics to the client.

## 4. Some commonly used relations

The table below serves as a starting point when designing an API. Always cross-check the current description in the registry before use.

| Relation | General meaning | Example in an API |
|---|---|---|
| `self` | Identifying URI for the context | Link to the order itself |
| `collection` | Target is the collection containing the context | From an order to the order list |
| `item` | Target is an item in the context collection | From a collection to a member |
| `related` | Target is a related resource | From an order to a customer |
| `up` | Target is a parent resource in a hierarchy | From a subcategory to a parent category |
| `next` | Target is the next resource in a sequence | Next page of results |
| `prev` | Target is the immediately preceding resource in a sequence | Previous page of results |
| `search` | Target is used to search the context and related resources | Link to the order search capability |
| `alternate` | Target is an alternative representation or resource for the context | Another representation of a document |
| `canonical` | Target is the preferred version of the resource | Canonical URI for a resource with aliases |
| `describedby` | Target provides descriptive information about the context | From an order to a schema document |
| `describes` | Target is the resource described by the context | From a schema document to the described resource |

Do not infer semantics from the name alone. For example, `describedby` and `describes` point in opposite directions:

- If an order points to a document describing it, use `describedby`.
- If a descriptive document points to the order it describes, use `describes`.

Similarly, `prev` is not synonymous with `first`: `prev` points to the immediately preceding element, while `first` points to the element at the start of the sequence.

## 5. Determining the context-to-target direction

This is the easiest step to get wrong when choosing a relation. The same two resources may require different relations if the link direction reverses.

Example with the document-and-order relationship:

```mermaid
flowchart LR
    O[Order resource] -->|describedby| D[Order schema]
    D -->|describes| O
```

The two links above are not two ways of writing the same direction. A relation is read from the context containing the link toward the link's target.

Several questions help determine the right direction:

- Which resource's representation contains the link?
- Is the target a collection containing the context, or an item belonging to a collection?
- Is the target a parent resource or a child resource?
- Does the target describe the context, or does the context describe the target?
- Is the target the canonical version of the context or an alternative version?

If you cannot state the relationship in a clear sentence, you may be choosing an overly broad relation or have not yet understood the target's exact role.

## 6. Registered relations and extension relations

RFC 8288 divides link relations into two categories.

A **Registered relation** is a token registered in the IANA registry. Examples: `self`, `collection`, `next`, `search`. Applications can reuse the same semantics without redefining them.

An **Extension relation** is a URI uniquely identifying semantics defined by an application or organization. Use this category when the registry has no suitable relation and the relationship is genuinely specific to the API.

Example extension relations:

```text
https://api.example.com/rels/approval
https://api.example.com/rels/risk-assessment
```

The URI should be under the control of the organization defining the relation. Documentation at that URI can explain the semantics to humans and developers. Clients should not automatically fetch this URI on every response by default; RFC 8288 advises against doing so to avoid generating unnecessary server load.

Do not use an arbitrary token such as `approval` and treat it as a standard IANA relation. Spring HATEOAS allows creating a `LinkRelation` from a string, yet being able to construct the object in Java does not mean that string is registered or carries interoperable semantics across applications. When serializing extension relations in HAL, use a URI or CURIE according to the format rules.

## 7. Checking relations with Spring HATEOAS

Spring HATEOAS provides `IanaLinkRelations` to reference standard relations as `LinkRelation` constants.

Example:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42", IanaLinkRelations.SELF);
Link collection = Link.of("/orders", IanaLinkRelations.COLLECTION);
Link next = Link.of("/orders?page=2", IanaLinkRelations.NEXT);
Link docs = Link.of("/docs/orders", IanaLinkRelations.DESCRIBED_BY);
```

Java constant names may use underscores for readability while the serialized relation value is the IANA token, for example `DESCRIBED_BY` corresponds to `describedby`.

When you need to check whether a relation belongs to IANA, use:

```java
boolean registered =
        IanaLinkRelations.isIanaRel("next");

boolean custom =
        IanaLinkRelations.isIanaRel(
                LinkRelation.of("https://api.example.com/rels/approval"));
```

The first example returns `true`; the second returns `false` because the extension URI is not a registered relation token in IANA. The `isIanaRel` API accepts both strings and `LinkRelation`; comparing registered relations follows the case-insensitive rules of RFC 8288.

Prefer `IanaLinkRelations` constants for standard relations instead of typing strings manually. This enables IDE autocomplete for valid names and makes the code's intent clear.

## 8. Creating extension relations with LinkRelation

When no standard relation has matching semantics, an extension relation can be created with `LinkRelation.of(...)`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link approval = Link.of(
        "/orders/42/approval",
        LinkRelation.of(
                "https://api.example.com/rels/approval")
);
```

In this example, the relation URI identifies the “approval” business relationship. The organization should maintain documentation describing that relationship, for example:

- Context: the order representation.
- Target: the approval endpoint or resource.
- Meaning: the target provides the workflow or information for approving the order.
- Permissions and conditions: when the relation is advertised.
- Client behavior: follow the link or read affordances if present.

A relation URI does not replace the target href. The URI in `LinkRelation` identifies the **type of relationship**; the `Link`'s href identifies the **specific target resource**.

When using extension relations in HAL, you can configure a CURIE to shorten relation URIs into prefixed names. The HAL response provides a `curies` link so clients can map the short name back to the original URI:

```json
{
  "_links": {
    "curies": {
      "name": "ex",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "ex:approval": {
      "href": "/orders/42/approval"
    }
  }
}
```

In this example, `ex:approval` represents the full relation URI `https://api.example.com/rels/approval`. The prefix and URI template must be advertised in the response scope so clients can resolve the relation.

## 9. When to use standard relations vs. extensions

Use standard relations when their semantics already match the relationship the API wants to express. For example:

- Use `collection` to point from an item to the collection containing it.
- Use `next` and `prev` to navigate a result sequence.
- Use `search` for a search resource.
- Use `describedby` to point to documentation describing the context.

Use an extension relation when specialized semantics cannot be accurately expressed by a standard relation. For example, a business system may have an `approval` relation with specific approval-workflow rules. Do not use `related` merely to avoid defining a custom relation if clients genuinely need to distinguish the approval action from other related links.

Conversely, do not create an extension relation just to rename a standard relation into internal terminology. Inventing `nextPage` when IANA already defines `next` reduces client reusability.

## 10. Steps to review a relation before adding it to an API

Before merging representation changes, review each relation against this checklist:

1. Does the relation exist in the IANA registry?
2. Does its Description match the context → target relationship sentence?
3. Does its Reference clearly specify the semantics?
4. If using a standard relation, can the code use the corresponding `IanaLinkRelations` constant?
5. If using an extension, is the relation a stable URI under the organization's control?
6. If HAL uses CURIEs, does the response declare the complete prefix and template?
7. Will the relation name remain stable across API versions?
8. Can clients understand the relation without relying on controller or Java class names?
9. Is the relation being misused as an HTTP method, media type, or endpoint name?
10. Do tests verify that the relation serializes properly and `href` points to the appropriate target?

If the semantics or direction remain unclear, revisit the use-case description before adding the link. Relations are part of the hypermedia contract, so renaming or changing their meaning can impact clients.

## 11. Testing serialized relations in HAL

Unit tests can verify that Spring HATEOAS recognizes standard relations:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

class LinkRelationTest {

    @Test
    void identifiesRegisteredIanaRelations() {
        assertThat(IanaLinkRelations.isIanaRel("next")).isTrue();
        assertThat(IanaLinkRelations.isIanaRel(
                IanaLinkRelations.COLLECTION)).isTrue();
    }

    @Test
    void treatsApplicationRelationAsAnExtension() {
        LinkRelation approval = LinkRelation.of(
                "https://api.example.com/rels/approval");

        assertThat(IanaLinkRelations.isIanaRel(approval)).isFalse();
    }
}
```

The unit test above checks relation classification. To verify the actual contract, use MockMvc to inspect the HAL response:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.collection.href")
            .value(endsWith("/orders")))
    .andExpect(jsonPath("$._links.describedby.href")
            .exists());
```

This test assumes the assembler advertises the three relations above and the endpoint returns HAL. When using an extension relation with a CURIE, verify both `_links.curies` and the shortened relation key:

```java
.andExpect(jsonPath("$._links.curies.name").value("ex"))
.andExpect(jsonPath("$._links['ex:approval'].href")
        .value(endsWith("/orders/" + orderId + "/approval")));
```

Do not check only that a link exists. Verify that the relation name and target match the chosen semantics. A standard relation pointing to the wrong resource still creates a broken contract.

## 12. Common mistakes

**Choosing a relation because its name sounds plausible.** Similar-sounding names do not guarantee matching semantics. Read the Description and Reference in the IANA registry.

**Failing to determine context and target direction.** `describedby` and `describes` are opposite directions. Identify which resource contains the link before choosing.

**Using a standard relation for overly specialized semantics.** Clients may misinterpret the target's behavior. Use an extension URI when no standard relation fits.

**Treating an arbitrary token as if it were registered.** `LinkRelation.of("approval")` only creates a Java object; it does not register the relation with IANA. For extension relations in HAL, use a valid URI or CURIE.

**Coupling class or controller names into public relations.** Code refactoring can accidentally break the contract. Choose relations based on business semantics and keep them stable.

**Creating extension URIs outside your control.** Relation URIs must be unique and stable. Use a namespace owned or delegated to your organization.

**Omitting CURIE mappings when using shortened relation URIs.** Clients cannot resolve prefixes if the response lacks the `curies` link.

**Confusing relations with methods or media types.** Relations describe relationships; methods and content types are separate metadata of an HTTP interaction.

## 13. Design principles

- Look up the IANA registry before creating a new relation.
- Read the Description, Reference, and Notes, not only the relation name.
- Clearly identify context and target to choose the right relationship direction.
- Use `IanaLinkRelations` for standard relations already provided by Spring HATEOAS.
- Use `LinkRelation.of(uriString)` for extension relations with custom semantics.
- Use CURIEs when shortening extension URIs in HAL and always advertise the mapping.
- Keep public relations stable and independent of class and controller names.
- Test relations together with hrefs after serialization, not just Java objects.

## Conclusion

Looking up standard relations begins with the IANA Link Relations Registry: identify context and target, read the Relation Name, Description, Reference, and Notes, and match the semantics to the link's purpose. Spring HATEOAS provides `IanaLinkRelations` for standard relations and `LinkRelation.of(...)` for application-defined relations. When no standard relation fits, use a stable extension URI and a CURIE if shortening is needed in HAL. Test both the relation names and actual hrefs to protect the hypermedia contract clients rely on.

## References

- [IANA – Link Relations Registry](https://www.iana.org/assignments/link-relations)
- [RFC 8288 – Web Linking, Section 2.1](https://www.rfc-editor.org/rfc/rfc8288.html#section-2.1)
- [Spring HATEOAS Reference – IANA link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations.iana)
- [Spring HATEOAS Reference – CurieProvider](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.curie-provider)
- [Spring HATEOAS API – IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
