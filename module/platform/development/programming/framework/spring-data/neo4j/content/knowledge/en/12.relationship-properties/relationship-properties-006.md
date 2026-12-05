# Updating Relationship Properties While Preserving Identity

In Neo4j, a relationship is a distinct element of the graph. It has a start node, an end node, a type, and can have multiple properties describing the link itself. When updating a property such as `role`, `status`, or `joinedAt`, the application usually wants to modify the exact existing relationship, keeping both endpoint nodes and the remaining properties intact.

Spring Data Neo4j (SDN) supports mapping relationships with properties using `@RelationshipProperties`, `@TargetNode`, and `@RelationshipId`. Understanding the role of relationship identity helps prevent accidentally deleting and recreating links, updating the wrong relationship among parallel relationships, or losing data attached to a relationship.

## 1. Relationships Have Their Own Identity Beyond the Two Endpoint Nodes

A relationship is identified in the graph by its source node, target node, and relationship type, yet Neo4j still allows multiple relationships of the same type connecting the same pair of nodes. Each relationship can carry its own set of properties.

For example, a user can belong to the same group with different roles under different membership programs:

```cypher
CREATE (u:User {userId: 'U-101', name: 'Lan'})
CREATE (g:Group {groupId: 'G-01', name: 'Platform'})
CREATE (u)-[:MEMBER_OF {
    membershipKey: 'M-1001',
    role: 'MEMBER',
    joinedAt: date('2025-01-15')
}]->(g)
CREATE (u)-[:MEMBER_OF {
    membershipKey: 'M-1002',
    role: 'REVIEWER',
    joinedAt: date('2025-03-01')
}]->(g);
```

Both `MEMBER_OF` relationships have the same source node, target node, and type, yet they are two distinct links. The `membershipKey` property is an application-defined business key used to distinguish each membership instance. Matching only by `User`, `Group`, and type will match both relationships.

```mermaid
graph LR
    U[User U-101] -->|MEMBER_OF M-1001: MEMBER| G[Group G-01]
    U -->|MEMBER_OF M-1002: REVIEWER| G
```

When you need to update a specific relationship, you must identify that exact relationship. Identifying only the two endpoint nodes may not be enough.

## 2. Mapping Relationship Properties in SDN

SDN uses `@RelationshipProperties` to map a relationship's properties into a Java class. `@TargetNode` points to the node at the other end of the link; `@RelationshipId` holds the technical identifier that SDN uses to recognize a loaded relationship.

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private String membershipKey;
    private String role;
    private LocalDate joinedAt;

    @TargetNode
    private Group group;

    protected Membership() {
    }

    public Membership(String membershipKey, String role,
                      LocalDate joinedAt, Group group) {
        this.membershipKey = membershipKey;
        this.role = role;
        this.joinedAt = joinedAt;
        this.group = group;
    }

    public String getMembershipKey() {
        return membershipKey;
    }

    public String getRole() {
        return role;
    }

    public void changeRole(String role) {
        this.role = role;
    }
}
```

The `User` entity declares a collection of relationship properties:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Direction;

@Node("User")
public class User {

    @Id
    private String userId;

    private String name;

    @Relationship(type = "MEMBER_OF", direction = Direction.OUTGOING)
    private List<Membership> memberships = new ArrayList<>();

    protected User() {
    }

    public Membership findMembership(String membershipKey) {
        return memberships.stream()
                .filter(m -> m.getMembershipKey().equals(membershipKey))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException("Membership not found"));
    }

    public void changeMembershipRole(String membershipKey, String newRole) {
        findMembership(membershipKey).changeRole(newRole);
    }
}
```

Each annotation has a distinct role:

- `@RelationshipProperties` marks the class describing a relationship with properties.
- `@RelationshipId` holds the relationship's technical identifier so SDN recognizes a loaded link.
- `@TargetNode` references the entity at the other end of the relationship.
- `@Relationship` on the root entity declares the relationship type and traversal direction.
- `membershipKey` is an application-managed business key; it is distinct from SDN's technical `id`.

Do not manually assign the `id` annotated with `@RelationshipId` as if it were a business code. SDN manages this value when reading and writing relationships. In modern SDN/Neo4j versions, the internal relationship id is a technical detail; do not use it as a durable identifier for APIs or business data. If a long-lived reference is needed, use a business key property such as `membershipKey`.

## 3. Why Must Relationship Identity Be Preserved?

Suppose a `User` already has a `MEMBER_OF` relationship with `Group`, carrying `membershipKey`, `joinedAt`, `role`, and several other properties. When changing only `role`, the goal is to update the exact existing relationship.

If the entity is loaded from the graph, the `Membership` wrapper carries `@RelationshipId`. When modifying a property on that exact wrapper and saving the root entity, SDN can recognize the existing relationship and synchronize the change to the right relationship.

```java
user.changeMembershipRole("M-1001", "ADMIN");
userRepository.save(user);
```

During this operation, preserve the loaded relationship instance and the required aggregate data. Avoid replacing the entire collection with new wrappers that lack technical identifiers if the intent is only to modify a property. A new wrapper may be treated as a new relationship; depending on collection state and mapping, old relationships no longer present in the object graph may be removed during synchronization.

This is especially important when multiple relationships of the same type connect the same two nodes. The target node `Group G-01` is not enough to distinguish `M-1001` from `M-1002`; the business key or the relationship identifier loaded by SDN helps pinpoint the exact link.

## 4. Updating Properties with Cypher While Keeping the Relationship Intact

Cypher uses `SET` to modify properties on a matched relationship. If you only need to change `role`, there is no need to delete and recreate the relationship:

```cypher
MATCH (u:User {userId: $userId})
      -[r:MEMBER_OF {membershipKey: $membershipKey}]->
      (g:Group)
SET r.role = $newRole,
    r.updatedAt = datetime()
RETURN r.membershipKey AS membershipKey,
       r.role AS role,
       r.joinedAt AS joinedAt,
       r.updatedAt AS updatedAt;
```

`MATCH` identifies the relationship by source node, type, business key, and target node. `SET` modifies the two specified properties; other properties such as `joinedAt` and `membershipKey` remain intact. Because the statement does not use `DELETE` or create a new relationship, it updates the exact matched relationship.

If the business key is unique within a single user, the combined condition on `userId` and `membershipKey` is sufficient under that convention. If the key is only unique within a user/group pair, add the target node condition. Design consistent key scopes and check the number of matched relationships before updating in critical administrative operations.

### Avoiding Unintended Multi-Relationship Updates

The following query is too broad if there are multiple `MEMBER_OF` relationships between the same two nodes:

```cypher
MATCH (u:User {userId: $userId})-[r:MEMBER_OF]->(g:Group {groupId: $groupId})
SET r.role = $newRole;
```

This query updates every relationship of the same type connecting the selected pair of nodes. If you only want to update one membership instance, add `membershipKey` or equivalent business-identifying criteria:

```cypher
MATCH (u:User {userId: $userId})
      -[r:MEMBER_OF {membershipKey: $membershipKey}]->
      (g:Group {groupId: $groupId})
SET r.role = $newRole;
```

Do not use `LIMIT 1` to mask an insufficiently specific `MATCH` condition. If multiple results match, picking an arbitrary one can update the wrong relationship.

## 5. Updating Through Loaded Entities in Spring Data Neo4j

When operating through the domain model, you can load the root entity together with the required relationships, modify properties on the relationship object, and save the root within a transaction.

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface UserRepository extends Neo4jRepository<User, String> {
}
```

The service finds the right wrapper by business key and changes the attribute:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MembershipService {

    private final UserRepository users;

    public MembershipService(UserRepository users) {
        this.users = users;
    }

    @Transactional
    public void changeRole(String userId, String membershipKey, String newRole) {
        User user = users.findById(userId)
                .orElseThrow(() -> new IllegalArgumentException("User not found"));

        user.changeMembershipRole(membershipKey, newRole);
        users.save(user);
    }
}
```

The example assumes the repository loads the `memberships` collection to be modified. Check the actual fetch depth and graph mapping of the entity-loading query in your SDN version. If the relationship is not loaded, the existing wrapper cannot be found for updating. When the aggregate is large, a custom query or dedicated read method can be used to load only the needed relationships.

`@Transactional` ensures read and write operations in the use case execute within the same Neo4j transaction when a transaction manager is configured. Do not mix an in-memory stale entity with relationship changes updated directly via Cypher and then continue saving that entity without re-synchronizing its state.

## 6. Updating with Neo4jClient

For updates focused on a specific relationship, `Neo4jClient` lets you execute parameterized Cypher without loading the entire object graph:

```java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class MembershipWriter {

    private final Neo4jClient neo4jClient;

    public MembershipWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public long changeRole(String userId, String membershipKey, String newRole) {
        return neo4jClient.query("""
                MATCH (u:User {userId: $userId})
                      -[r:MEMBER_OF {membershipKey: $membershipKey}]->
                      (:Group)
                SET r.role = $newRole,
                    r.updatedAt = datetime()
                RETURN count(r) AS updatedCount
                """)
                .bind(userId).to("userId")
                .bind(membershipKey).to("membershipKey")
                .bind(newRole).to("newRole")
                .fetchAs(Long.class)
                .mappedBy((typeSystem, record) -> record.get("updatedCount").asLong())
                .one()
                .orElse(0L);
    }
}
```

The return value indicates the number of matched relationships. With a rule that one `membershipKey` appears only once per user, the expected result is `1`; `0` means no matching link was found. If the result is greater than `1`, review the key scope and data. If you need to distinguish not-found from duplicate data, check the count and raise a business error instead of merely returning the count.

`SET` updates properties on the existing relationship. This approach suits narrow updates, but if the domain has complex invariants spanning multiple fields or multiple relationships, place business validation in the service/domain layer before running the statement.

## 7. Distinguishing Technical Identifiers and Business Keys

In the `Membership` example, there are two kinds of identifiers:

| Identifier | Example | Purpose |
|---|---|---|
| `@RelationshipId` | `Long id` | Technical identifier used by SDN to recognize a loaded relationship |
| `membershipKey` | `M-1001` | Business key used to look up, reference, and exchange relationship data |

Do not use the internal ID as a business code because it depends on the storage mechanism and is not a durable domain identification contract. Do not manually generate values for `@RelationshipId`. If an API needs a stable relationship code, store a separate property such as `membershipKey` and define its uniqueness rules.

Neo4j provides the `elementId()` function to retrieve an element's identifier in the database. This value is useful in certain technical or diagnostic operations, but should not be stored as a long-term business key or exposed as a public identifier. Prefer domain keys controlled by the application.

## 8. Transactions and Concurrent Updates

When multiple requests can update the same relationship, transactions ensure each write statement is atomic. However, transactions do not automatically resolve business conflicts between two requests that both read an old value and overwrite each other.

Some ways to control this:

1. Scope the update with a specific relationship key rather than matching broadly by the two nodes.
2. Read the current state inside the transaction if the new rule depends on the prior state.
3. Use an update condition checking a version or current value if optimistic concurrency is needed.
4. Inspect the count of updated relationships and handle cases where zero or more than one result is matched.
5. Avoid replacing the entire relationship collection when the use case only modifies one property on a single link.

Example of a conditional update based on current state:

```cypher
MATCH (u:User {userId: $userId})
      -[r:MEMBER_OF {membershipKey: $membershipKey, role: 'MEMBER'}]->
      (:Group)
SET r.role = 'ADMIN'
RETURN count(r) AS updatedCount;
```

The `role: 'MEMBER'` condition causes the query to switch the role only if the current value is still `MEMBER`. If another request has already changed the role beforehand, the query does not update the relationship. The application must interpret a `0` result as a conflict or a no-longer-valid state, depending on the use case rules.

## 9. Common Pitfalls

| Mistake | Consequence | How to Handle |
|---|---|---|
| Matching only by two nodes and relationship type | Updates multiple parallel relationships | Add a business key or clear distinguishing criteria |
| Creating a new wrapper when only intending to edit a property | SDN may treat it as a new relationship or synchronize the collection unexpectedly | Update the loaded wrapper, preserving the SDN-managed `@RelationshipId` |
| Manually assigning `@RelationshipId` | Interferes with technical persistence-mapping identity | Let SDN manage the internal relationship id |
| Using the internal ID as a business code | Couples APIs/domain to storage details | Create a stable business key property |
| Deleting and recreating a relationship just to change one property | May lose other properties, change identity, and cause side effects | Use `SET r.property = ...` |
| Using `LIMIT 1` on an ambiguous pattern | May update an arbitrary link | Make the `MATCH` condition sufficiently specific and check the result count |
| Updating via Cypher and then saving a stale object graph | In-memory entity state may overwrite the changes just made | Reload the entity or keep write paths separated in the transaction |
| Ignoring concurrent updates | A later request may overwrite a newer decision | Use state/version conditions and handle the update count |

## 10. Practice Exercises

Create a user, a group, and two parallel relationships:

```cypher
CREATE (u:User {userId: 'U-201', name: 'Minh'})
CREATE (g:Group {groupId: 'G-10', name: 'Engineering'})
CREATE (u)-[:MEMBER_OF {
    membershipKey: 'M-201', role: 'MEMBER', joinedAt: date('2025-02-01')
}]->(g)
CREATE (u)-[:MEMBER_OF {
    membershipKey: 'M-202', role: 'REVIEWER', joinedAt: date('2025-04-01')
}]->(g);
```

Complete the following tasks:

1. Write the `Membership` class with `@RelationshipProperties`, `@RelationshipId`, `@TargetNode`, `membershipKey`, `role`, and `joinedAt`.
2. Write the `User` entity with a `List<Membership>` collection annotated with `@Relationship`.
3. Load the user, change the role of `M-201` to `ADMIN` on the existing wrapper, and save the user.
4. Query the graph again to confirm `M-201` changed its role while `M-202` remained unchanged.
5. Use `Neo4jClient` to update `M-202` and check the updated relationship count.
6. Try removing `membershipKey` from the `MATCH` condition to observe why both relationships can be updated together.
7. Try a conditional update based on the current role and explain the case that returns `updatedCount = 0`.

After the exercise, you should be able to explain why two relationships with the same endpoints are still two distinct links, the role of `@RelationshipId` in SDN, and why business keys help select the right relationship in Cypher.

## Conclusion

To update a property while preserving the right relationship, identify the exact link to modify and use `SET` on the existing relationship or mutate the wrapper loaded by SDN. `@RelationshipId` helps SDN recognize the relationship technically; a business key like `membershipKey` helps the application locate the link reliably. Avoid creating a new wrapper or deleting and recreating a relationship when you only need to change a property. Combine transactions, sufficiently specific match conditions, and result-count checks to protect data when parallel relationships or concurrent updates occur.
