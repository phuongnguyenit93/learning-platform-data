# Designing Relationship Properties Classes and @TargetNode

In Neo4j, a relationship not only connects two nodes, it can also carry its own properties. For example, an actor participates in a movie with a character name, role type, and billing order. This information describes the specific participation between the actor and the movie; it does not belong solely to the `Actor` node or the `Movie` node.

Spring Data Neo4j (SDN) maps this kind of data using a class annotated with `@RelationshipProperties`. Inside the class, `@TargetNode` identifies the node at the other end of the relationship relative to the entity owning the relationship field. This design lets the application work with both the relationship's properties and the target entity as a unified domain structure.

## 1. When Do You Need a Relationship Properties Class?

Start with the question: does an attribute describe the object itself, or does it describe the link between two objects?

Suppose a movie system has two nodes:

- `Actor` describes an actor, with properties such as `id`, `name`, and `birthDate`.
- `Movie` describes a movie, with properties such as `id`, `title`, and `releaseYear`.

An actor can appear in multiple movies, and a movie can have multiple actors. Each `ACTED_IN` link can store:

- `characterName`: the name of the character played by the actor in that movie.
- `billingOrder`: the order in which the actor appears in the credits.
- `creditType`: the role type, such as `LEAD`, `SUPPORTING`, or `CAMEO`.
- `filmingStart`: the date filming started, if the business needs to track it.

The attributes above vary per actor-movie pair. Placing `characterName` on `Actor` would mean an actor could only have one character name shared across every movie. Placing it on `Movie` would mean the movie only had one character name. Both distort the meaning of the data. Placing them on the `ACTED_IN` relationship expresses the exact context.

```mermaid
flowchart LR
    A["Actor<br/>id, name"] -->|"ACTED_IN<br/>characterName<br/>billingOrder<br/>creditType"| M["Movie<br/>id, title"]
```

| Storage Location | Examples | When Appropriate |
|---|---|---|
| Property of node `Actor` | `name`, `birthDate` | Data describing the actor regardless of any movie |
| Property of node `Movie` | `title`, `releaseYear` | Data describing the movie regardless of any actor |
| Property of relationship `ACTED_IN` | `characterName`, `billingOrder` | Data meaningful only when an actor participates in a specific movie |

When a relationship only needs a type and two endpoint nodes, it can be mapped directly via an entity field such as `Set<Movie>`. When a relationship needs to carry its own data, use `@RelationshipProperties` to model that data.

## 2. Structure of @RelationshipProperties and @TargetNode

A relationship properties class typically has three groups of components:

1. `@RelationshipId`: the technical identifier of the relationship, if SDN needs to recognize the specific relationship during mapping and updates.
2. Regular property fields: data stored on the relationship in Neo4j.
3. One `@TargetNode` field: the entity at the other end of the relationship relative to the source entity.

Example:

```java
@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private String characterName;

    private Integer billingOrder;

    private String creditType;

    @TargetNode
    private Movie movie;
}
```

`@RelationshipProperties` tells SDN that `ActingCredit` represents relationship data rather than an independent node. Fields like `characterName` and `billingOrder` are mapped to properties on the relationship. `@TargetNode` marks the `Movie` entity at the target end.

`@TargetNode` must appear on the field referencing the target node. It is not an annotation that marks the source entity; the source entity is the object containing the relationship field. A relationship properties class has a single mapped target node. If the business needs to connect a third independent object, consider modeling a separate relationship or node instead of trying to cram multiple endpoints into one relationship properties class.

`@RelationshipId` is an internal ID managed by Neo4j/SDN to identify the relationship. Do not use this field as a business code, public credit ID, or stable identifier across exports/imports. If the business needs its own code, declare a property such as `creditCode` and design an appropriate constraint or uniqueness rule. Whether `@RelationshipId` is needed depends on mapping needs; for relationship properties that are updated individually, declaring it is recommended so SDN can identify the existing link.

## 3. Declaring the Source Entity with @Relationship

A relationship properties class is used via a field in the source entity. This field requires `@Relationship` to declare the type and direction of the relationship.

```java
@Node("Actor")
public class Actor {

    @Id
    private String id;

    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<ActingCredit> credits = new ArrayList<>();
}
```

Target entity:

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    private Integer releaseYear;
}
```

In this model:

- `Actor` is the source node because the `credits` field is declared on the `Actor` entity.
- `ACTED_IN` is the relationship type in Neo4j.
- `ActingCredit` carries the relationship's properties.
- `ActingCredit.movie` is the target node thanks to `@TargetNode`.
- `OUTGOING` means the relationship goes from `Actor` to `Movie`.

The classes above omit constructors, getters, and setters to focus on annotations. A real application needs to provide initialization and property access suited to its mapping strategy.

### Understanding Relationship Direction

`direction` is interpreted relative to the entity containing the `@Relationship` field. In the example above, `OUTGOING` represents:

```cypher
(actor:Actor)-[:ACTED_IN]->(movie:Movie)
```

If `INCOMING` is declared on a relationship field of the `Movie` entity, the `Actor` node is the target node of that field and the relationship is read in the direction incoming to `Movie`. Cypher query direction can be the reverse of the stored direction; there is no need to create an extra reverse relationship just to query from the other side.

If `direction` is omitted, SDN defaults to `OUTGOING`. Even so, declaring it explicitly usually makes the model easier to read and avoids misunderstandings when an entity has multiple relationships.

## 4. A Pair of Nodes Can Have Multiple Relationships

In the movie model, an actor can play multiple characters in the same movie. In that case, there can be multiple `ACTED_IN` relationships between the same `Actor` node and `Movie` node, each carrying its own `characterName` and `billingOrder`.

Example:

```cypher
MATCH (a:Actor {id: 'actor-17'}), (m:Movie {id: 'movie-42'})
CREATE (a)-[:ACTED_IN {
    characterName: 'Mira',
    billingOrder: 1,
    creditType: 'LEAD'
}]->(m)
CREATE (a)-[:ACTED_IN {
    characterName: 'The Archivist',
    billingOrder: 8,
    creditType: 'SUPPORTING'
}]->(m);
```

In Java, `List<ActingCredit>` can represent multiple credits, even when they point to the same `Movie`. Use `Set` when the model guarantees elements are unique according to the application's `equals`/`hashCode` rules. If two credits share the same target node but have different properties, avoid equality logic that treats them as duplicates.

When the data allows only a single relationship between each pair of nodes, enforce that rule in write operations. `CREATE` always creates a new relationship; running it again can produce duplicate records. `MERGE` can be used to match a relationship by pattern and specified properties, but you must choose identifying keys that match the business rules. Do not `MERGE` solely by the two nodes and type if multiple roles between them are valid.

## 5. Reading and Writing Relationship Properties with Cypher

Neo4j stores properties directly on the relationship. You can create a relationship along with its properties in Cypher:

```cypher
MATCH (a:Actor {id: $actorId}), (m:Movie {id: $movieId})
CREATE (a)-[r:ACTED_IN {
    characterName: $characterName,
    billingOrder: $billingOrder,
    creditType: $creditType
}]->(m)
RETURN a, r, m;
```

Reading properties of a relationship:

```cypher
MATCH (a:Actor {id: $actorId})-[r:ACTED_IN]->(m:Movie)
RETURN a.name AS actorName,
       m.title AS movieTitle,
       r.characterName AS characterName,
       r.billingOrder AS billingOrder,
       r.creditType AS creditType
ORDER BY r.billingOrder;
```

Updating a specific relationship:

```cypher
MATCH (a:Actor {id: $actorId})-[r:ACTED_IN]->(m:Movie {id: $movieId})
WHERE r.characterName = $characterName
SET r.billingOrder = $newBillingOrder,
    r.creditType = $newCreditType
RETURN r;
```

If the same actor plays multiple characters in the same movie, the `characterName` condition in the example is purely illustrative; the application needs sufficiently precise identifying criteria to update the right relationship. You can use `@RelationshipId` when the entity has been read by SDN and carries that relationship's technical ID, or use a dedicated business key.

Parameters `$actorId`, `$movieId`, and other values are passed separately rather than concatenated into the Cypher string. This is safer and helps Neo4j reuse query plans.

## 6. Reading Relationship Properties Through SDN Entities

When a repository reads an `Actor` entity with the mapped relationship, SDN can instantiate `ActingCredit` from the relationship and `Movie` at the other end. The application layer works with both parts:

```java
Actor actor = actorRepository.findById(actorId)
        .orElseThrow(() -> new IllegalArgumentException("Actor not found"));

for (ActingCredit credit : actor.getCredits()) {
    Movie movie = credit.getMovie();

    System.out.println("Movie: " + movie.getTitle());
    System.out.println("Character: " + credit.getCharacterName());
    System.out.println("Billing order: " + credit.getBillingOrder());
}
```

The example assumes the entity has getters and the repository is configured to load the required relationships. The actual relationship data present in the object depends on the query and SDN's mapping/fetch configuration. Do not assume every query returning a source node always loads the entire reachable graph.

If you need to add a credit for an actor, you can construct a relationship properties object and add it to the source entity's collection:

```java
ActingCredit credit = new ActingCredit();
credit.setCharacterName("Mira");
credit.setBillingOrder(1);
credit.setCreditType("LEAD");
credit.setMovie(movie);

actor.getCredits().add(credit);
actorRepository.save(actor);
```

This is an outline for a mutable entity with setters. With immutable entities, create a new instance of `Actor` with the updated collection and use the entity returned from `save`. With both styles, verify how SDN recognizes existing relationships, especially when updating a credit rather than creating a new one.

## 7. Updating Relationship Properties and Link Lifecycle

A relationship properties object represents a specific link. When loading data and editing properties, preserve the relationship's identity so SDN can distinguish an existing link from a new one.

Example of updating a credit in memory:

```java
Actor actor = actorRepository.findById(actorId)
        .orElseThrow(() -> new IllegalArgumentException("Actor not found"));

ActingCredit credit = actor.getCredits().stream()
        .filter(item -> item.getId().equals(creditId))
        .findFirst()
        .orElseThrow(() -> new IllegalArgumentException("Credit not found"));

credit.setBillingOrder(2);
credit.setCreditType("SUPPORTING");

actorRepository.save(actor);
```

The example assumes `ActingCredit` has getters/setters and `@RelationshipId` is mapped to `id`. This ID helps select the right loaded relationship. Do not use `@RelationshipId` as a business code displayed to users.

When updating a relationship collection, distinguish three operations:

- **Add:** add a new relationship properties object with a valid target node and properties.
- **Edit:** update properties of an existing relationship, keeping its identity and target node intact.
- **Remove:** remove the relationship from the model according to business rules; determine clearly whether to delete the link or archive history before removing it.

SDN typically writes relationships belonging to the aggregate when saving the root entity. Modifying the collection can affect relationships in the database; therefore, do not treat a partially loaded collection as if it were the complete list of relationships to retain. For custom queries that load only part of the relationships, design dedicated update operations so you do not accidentally remove other links.

If an operation involves multiple steps such as checking the movie, adding a credit, and updating actor details, set a transaction boundary at the service level with `@Transactional` so the atomic operations commit or roll back together.

## 8. Choosing Relationship Properties or an Independent Node?

Not all data sitting between two objects should be represented as relationship properties. Consider whether that data needs its own identity, lifecycle, and relationships.

| Scenario | Appropriate Model | Reason |
|---|---|---|
| Character name in a single acting appearance | Property on `ACTED_IN` | Only meaningful for that specific credit |
| Billing order in a movie | Property on `ACTED_IN` | Depends on the actor-movie pair |
| Project start date | Property on `WORKS_ON` | Describes the employee–project relationship |
| Fictional character with biography, faction, and links to other characters | `Character` node | Has an independent identity and relationships |
| Contract with contract number, status, documents, and approval history | Usually a `Contract` node | Has its own business lifecycle and multiple links |

A relationship properties class suits compact data with Neo4j-supported property types that depends on the two endpoints. If it needs additional relationships, a state workflow, authorization rules, or querying as an independent object, an intermediate node usually expresses the model more clearly.

For example, if each movie participation needs to store an acting contract, signing date, payment status, documents, and approval history, you can create an `ActingContract` node connected to `Actor` and `Movie`. The contract can then have its own relationships to `Document`, `Payment`, or `Approval`.

## 9. Data Type Constraints and Business Rules

Property fields in a `@RelationshipProperties` class must have types supported by Neo4j or a corresponding converter. For example, `String`, `Integer`, `Boolean`, `LocalDate`, `LocalDateTime`, and suitable collection types generally work. An arbitrary Java object does not automatically become a nested relationship property.

If you need to store a complex structure, you can:

- Convert the structure into a single property such as a JSON string if you only need to store and read it as a whole, while accepting limitations on querying individual fields.
- Use a converter to translate the domain type into a property type supported by Neo4j.
- Model the data as a separate node if it needs to be queried, linked, or managed independently.

Business rules such as `billingOrder` being positive, `creditType` belonging to a valid list, or `filmingStart` not being after `filmingEnd` should be validated at the service/domain layer. Mapping annotations only describe how data is stored; they do not replace validation.

## 10. Repository and Transaction

The repository still manages the root node entity, for example:

```java
public interface ActorRepository extends Neo4jRepository<Actor, String> {
}
```

`ActingCredit` is not an independent node entity, so an `ActingCreditRepository` is not needed. Work with credits through the source entity `Actor`, or use Cypher/`Neo4jClient` when you need to update a specific relationship.

A service can manage adding a credit inside a transaction:

```java
@Service
public class CastingService {

    private final ActorRepository actorRepository;
    private final MovieRepository movieRepository;

    public CastingService(
            ActorRepository actorRepository,
            MovieRepository movieRepository) {
        this.actorRepository = actorRepository;
        this.movieRepository = movieRepository;
    }

    @Transactional
    public void addCredit(
            String actorId,
            String movieId,
            String characterName,
            int billingOrder) {

        Actor actor = actorRepository.findById(actorId)
                .orElseThrow(() -> new IllegalArgumentException("Actor not found"));
        Movie movie = movieRepository.findById(movieId)
                .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

        ActingCredit credit = new ActingCredit();
        credit.setCharacterName(characterName);
        credit.setBillingOrder(billingOrder);
        credit.setMovie(movie);

        actor.getCredits().add(credit);
        actorRepository.save(actor);
    }
}
```

This is an illustrative example for a mutable entity; constructors, getters, setters, and validation must be added. If multiple credits between the same two nodes are allowed, the service must check duplicate rules before adding. If using immutable entities, create a new `Actor` instance with a new collection instead of mutating the existing collection directly.

A transaction keeps reading the two nodes, adding the relationship, and saving the source entity consistent. It does not automatically solve every anti-duplication rule; if concurrent requests can create the same credit simultaneously, design appropriate business keys, constraints, or conditional Cypher operations.

## 11. Common Pitfalls

| Mistake | Consequence | How to Handle |
|---|---|---|
| Putting `characterName` on `Actor` | An actor cannot have a different character name per movie | Move the property onto the `ACTED_IN` relationship |
| Forgetting `@RelationshipProperties` | SDN does not recognize the class as a relationship property model | Annotate the class with the proper annotation |
| Forgetting `@TargetNode` | SDN does not know which field is the entity at the other end of the relationship | Annotate the field referencing the target node |
| Mistaking `@TargetNode` for the source node | Misreading mapping direction | The entity containing the `@Relationship` field is the source |
| Using `@RelationshipId` as a business ID | Dependent on an internal technical identifier | Create a separate business key if needed |
| Using `Set` when multiple valid relationships can exist between the same two nodes | Elements may be dropped due to equality/hashCode | Use `List` or define equality to match business semantics |
| Using `MERGE` by node pair and type in a multi-role model | Different credits may be merged into a single relationship | Choose sufficiently specific relationship-matching criteria |
| Saving an entity with a partially loaded collection | Can corrupt the state of other links if that collection is treated as complete | Distinguish partially loaded data from a full aggregate; use dedicated update queries when needed |
| Storing an arbitrary nested object as a relationship property | Data type is not directly supported by Neo4j | Use a converter, a single property, or a separate node |

## 12. Self-Check

1. When should an attribute be placed on a node and when should it be placed on a relationship?
2. What does `@RelationshipProperties` tell SDN about a Java class?
3. Which endpoint does `@TargetNode` identify, and where is the source endpoint determined from?
4. In the `Actor` - `ACTED_IN` - `Movie` model, which way is `OUTGOING` interpreted?
5. Why should `@RelationshipId` not be used as a business code?
6. When an actor plays two roles in the same movie, should `List` or `Set` be chosen for the credits collection? Why?
7. When should relationship properties be turned into an independent node?
8. Why do you need to be careful when saving a root entity with a partially loaded relationship collection?

Once you master `@RelationshipProperties` and `@TargetNode`, you can represent data belonging to a link, access the target node from the source entity, read and update properties with SDN/Cypher, and choose the right time to use relationship properties versus an independent node.
