# Property Graph, RDF, and Differences in Representational Models

## 1. Both are graphs, so why are there two common representations?

In a graph database, data is organized around **entities** and the **connections** between entities. For example, a social network has users, posts, topics, and relationships such as "follows", "authored", and "interested in". Instead of performing many table joins to trace relationships, the application can describe paths directly on the graph.

However, **property graph** and **RDF (Resource Description Framework)** do not merely differ in name. They answer modeling questions in two different ways:

- **Property graph:** What nodes and edges exist? What labels and properties do nodes/edges carry? What patterns should be traversed across edges?
- **RDF:** What statements exist about resources? Which subject has which property/relationship with which object? How are those statements represented with identifiers and vocabularies that can be exchanged, linked, and interpreted?

A property graph is typically described by **node – relationship/edge – property**. RDF represents data as **triples (subject, predicate, object)**. Both are capable of describing networks of relationships, yet the difference in the *fundamental data unit* directly affects how metadata is attached to relationships, how entities are identified, how multi-valued data is expressed, how queries are written, and how data is integrated.

**Running example throughout the lesson:** User An follows Binh starting on 2026-01-10 because of an app recommendation. The application wants to know "Who is An following, since when, and from which source?"; later it also wants to integrate users with an external organization directory.

## 2. Property graph: node, edge, label, and property

### 2.1. Four basic components

A **property graph** typically consists of:

| Component | Role | Example |
| --- | --- | --- |
| **Node/vertex** | Represents an entity or event | User An, user Binh |
| **Edge/relationship** | Connects two nodes, usually directed and typed | An --FOLLOWS--> Binh |
| **Label/type** | Categorizes a node or relationship | Person, FOLLOWS |
| **Property** | Key–value information attached to a node or edge | name = An; since = 2026-01-10 |

Visualizing the graph:

~~~mermaid
flowchart LR
    A["Node: Person<br/>id=U01, name=An"] -->|"FOLLOWS<br/>since=2026-01-10<br/>source=recommendation"| B["Node: Person<br/>id=U02, name=Binh"]
~~~

The labels **Person** and **FOLLOWS** describe application-level meaning. Properties such as **since** and **source** can be attached **directly to the relationship**; this is a convenient trait when the application needs an edge to carry a start date, weight, status, or origin.

In a common model such as Neo4j:

- A node can carry multiple labels, for example **Person** and **Employee**.
- A relationship is directed and has a single type; the application can traverse outgoing, incoming, or both directions.
- Nodes and relationships can have properties supported by the engine.
- An individual relationship has its own identity in the graph. Multiple relationships of the same type can exist between the same two nodes, depending on constraints and how the application creates data.

Specific details are not a universal standard across every product labeled a property graph: data type rules, multi-label support, IDs, nested properties, transactions, and indexes depend on the DBMS.

### 2.2. Illustration with Cypher

Example using Cypher syntax commonly seen in Neo4j:

~~~cypher
CREATE (an:Person {userId: 'U01', name: 'An'})
CREATE (binh:Person {userId: 'U02', name: 'Binh'})
CREATE (an)-[:FOLLOWS {
  since: date('2026-01-10'),
  source: 'recommendation'
}]->(binh);
~~~

Reading data by relationship pattern:

~~~cypher
MATCH (an:Person {userId: 'U01'})-[f:FOLLOWS]->(person:Person)
RETURN person.userId AS followedUser,
       person.name AS name,
       f.since AS followedSince,
       f.source AS source
ORDER BY f.since DESC;
~~~

In the pattern above:

- **(an:Person)** is the starting person node.
- **-[f:FOLLOWS]->** is the directed edge from An to the followed person.
- **(person:Person)** is the target node.
- **f.since** and **f.source** are read directly from the edge's properties.

This style of expression is very close to how developers describe an application graph: "start from a person and follow FOLLOWS edges to another person". To run this on a production system, you must create appropriate keys/indexes/constraints for **userId**, manage duplicates, and define relationship update behavior.

### 2.3. Property graphs still need schema design

Many graph databases allow creating nodes and relationships without pre-declaring every field. However, if the application does not clearly specify relationship types, property names, and identifying keys, the graph easily accumulates variants that are hard to query:

~~~text
(U01)-[:FOLLOW]->(U02)
(U01)-[:FOLLOWS]->(U02)
(U01)-[:IS_FOLLOWING]->(U02)
~~~

These three naming choices might intend the exact same meaning, yet the DBMS does not automatically conclude they are equivalent. You must standardize label/type conventions, data types, edge directions, identifiers, and engine-supported constraints.

## 3. RDF: subject – predicate – object statements

### 3.1. Triples are the basic unit of representation

**RDF** is a standard data model for expressing statements about resources. A triple consists of:

~~~text
(subject, predicate, object)
~~~

Example:

~~~text
(An, ex:follows, Binh)
(An, ex:name, "An")
(Binh, ex:name, "Binh")
~~~

Drawn as a graph:

~~~mermaid
flowchart LR
    A["ex:U01"] -->|"ex:follows"| B["ex:U02"]
    A -->|"ex:name"| C["Literal: An"]
    B -->|"ex:name"| D["Literal: Binh"]
~~~

In RDF, **the predicate itself is an identified relationship/property**, and the object can be another resource or a literal value. RDF does not divide things by default into "nodes with properties" and "edges with properties" like a property graph: even a user's name is represented as a triple.

### 3.2. Allowed value types

In RDF 1.1, each position has a specific role:

| Position | Commonly used value kinds | Example |
| --- | --- | --- |
| **Subject** | IRI or blank node | ex:U01 |
| **Predicate** | IRI | ex:follows, ex:name |
| **Object** | IRI, blank node, or literal | ex:U02, "An", "2026-01-10"^^xsd:date |

An **IRI (Internationalized Resource Identifier)** is a resource identifier. An IRI often looks like a URL, such as **https://example.org/people/U01**, but its purpose is **identification**; not every IRI has to resolve to an accessible web page. A data-sharing ecosystem can agree on IRIs so two sources recognize the same resource.

A **Literal** represents a concrete value, optionally with a datatype or language tag:

~~~turtle
@prefix ex:  <https://example.org/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:U01 ex:name "An"@vi ;
       ex:age "27"^^xsd:integer ;
       ex:joinedOn "2026-01-10"^^xsd:date .
~~~

A **Blank node** represents a resource that has not been assigned a global IRI. It is useful for describing an auxiliary structure that does not need a global name, though blank node identifiers from two files or two exports should not be treated as the same identity without an explicit linking rule.

### 3.3. RDF is a set of statements, not a property table

An RDF graph is a **set of triples**. Repeating the exact same triple does not create two distinct edges with separate identities in the same graph. By contrast, a property graph can contain two distinct relationships with the same type, same endpoints, and same properties, if the engine and constraints allow it.

This matters when a relationship occurs multiple times. If An follows Binh twice during two different periods, a single triple **(An, follows, Binh)** only expresses the asserted relationship. To keep two separate events distinct, RDF needs to model the **follow events** as separate resources or use an appropriate statement-metadata mechanism.

## 4. Same user example: represented in Turtle

**Turtle** is a popular text syntax for writing RDF, not a separate kind of database. Basic representation example:

~~~turtle
@prefix ex:  <https://example.org/> .

ex:U01 a ex:Person ;
       ex:userId "U01" ;
       ex:name "An"@vi ;
       ex:follows ex:U02 .

ex:U02 a ex:Person ;
       ex:userId "U02" ;
       ex:name "Binh"@vi .
~~~

Reading the syntax:

- **ex:U01** abbreviates the IRI **https://example.org/U01**.
- **a** is shorthand for **rdf:type**.
- A **;** continues declaring new predicates on the same subject.
- A **.** ends a statement/group of statements.
- **ex:follows ex:U02** is a triple stating that An follows Binh.

In RDF, "has name An" is also a statement **ex:U01 ex:name "An"@vi**. There is no rigid distinction between a field called a "node property" and a relationship to another node: both take the form of a predicate.

However, the model above **does not yet represent** the start date and recommendation source of the follow action itself. You must decide how to represent that information.

## 5. The biggest difference: properties on edges

### 5.1. In a property graph, attach directly to the edge

~~~text
(An)-[:FOLLOWS {
    since: 2026-01-10,
    source: recommendation
}]->(Binh)
~~~

The FOLLOWS edge is a graph entity with properties. When querying that edge, the application retrieves its properties directly.

### 5.2. In plain RDF, the predicate in a triple has no attached property slot

The triple:

~~~text
(ex:U01, ex:follows, ex:U02)
~~~

does not inherently contain a separate slot to store **since** or **source**. If you write:

~~~turtle
ex:follows ex:since "2026-01-10"^^xsd:date .
~~~

then that is a statement **about the predicate resource ex:follows in general**, not an assertion that "An started following Binh on that date". This is a very common modeling mistake.

### 5.3. Modeling a relationship as a resource/event

A common approach in RDF is to create a resource representing the **follow instance**:

~~~turtle
@prefix ex:  <https://example.org/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:U01 a ex:Person ;
       ex:name "An"@vi .

ex:U02 a ex:Person ;
       ex:name "Binh"@vi .

ex:FollowEvent001 a ex:FollowEvent ;
    ex:follower ex:U01 ;
    ex:followee ex:U02 ;
    ex:since "2026-01-10"^^xsd:date ;
    ex:source "recommendation" .
~~~

Now **ex:FollowEvent001** has its own identity. You can add **ex:FollowEvent002** if the user unfollows and re-follows, preserving two distinct timestamps.

Diagram:

~~~mermaid
flowchart TD
    F["ex:FollowEvent001"] -->|"ex:follower"| A["ex:U01 / An"]
    F -->|"ex:followee"| B["ex:U02 / Binh"]
    F -->|"ex:since"| C["2026-01-10"]
    F -->|"ex:source"| D["recommendation"]
~~~

The application can also store the triple **ex:U01 ex:follows ex:U02** for direct queries of current follow state. If both the direct relationship and events are maintained, you must define how updates stay synchronized and what "currently following" means when multiple historical records exist.

This is the **n-ary relation/event resource** pattern, suitable when a relationship has multiple attributes, a lifecycle, and its own identity. RDF also has other techniques for describing statements and statement provenance, including traditional reification and extensions for representing triples with metadata depending on the standard/engine. Actual queryability and exact syntax must be checked against the triplestore version; do not assume every engine supports them identically.

### 5.4. Distinguish events from statements

A record **FollowEvent001** answers "when did this follow action happen, and from where". Metadata on **an RDF statement** answers "who said that An follows Binh, and which source document recorded it". These are two different meanings:

~~~text
Business event:       An has followed Binh since Jan 10.
Statement source:     System A published this data on Jan 12.
~~~

When attaching provenance, you must clarify whether you are describing the **event**, the **asserted triple**, or the **dataset**. Both RDF and property graphs require this decision; neither model resolves business semantics automatically.

## 6. Identifiers: internal IDs and global IRIs

### 6.1. Property graph

In many graph databases, nodes/relationships have an engine-managed internal ID and can have a business identifier property such as **userId = U01**. Applications should use a stable business identifier with appropriate constraints/indexes rather than treating internal IDs as durable identifiers across export/import or across multiple systems.

~~~text
Node internal id: managed by the database
Node property userId: "U01"
Label: Person
~~~

Another application's graph might also have a node with **userId = U01**, without an automatic rule knowing whether both nodes represent the same entity; namespace conventions and an integration mechanism are needed.

### 6.2. RDF

RDF encourages using **IRIs** to identify resources:

~~~text
https://example.org/people/U01
https://partner.example.net/people/123
~~~

Two different IRIs do not necessarily denote two different people; the same IRI is commonly used to refer to the same resource across linked data. During integration, you must define IRI assignment rules, duplicate control, and identity relationships.

Do not assert **owl:sameAs** solely because two people share a name or an unverified email: that relation expresses strict identity and can cause properties of both resources to be inferred as belonging to one. When only a weak or approximate match exists, use a more appropriate link relation and a reconciliation workflow.

### 6.3. Blank nodes are not equivalent to business IDs

RDF blank nodes are convenient for describing objects that do not yet need an IRI, such as an embedded address or an auxiliary structure. However, a blank node identifier in a serialization must not be treated as a globally immutable ID. If the application needs to update an event by ID across multiple environments, a stable IRI is usually much easier to manage.

## 7. "Label" and "type" are not completely the same

In a property graph:

~~~text
(u:Person:Employee {userId: "U01"})
~~~

**Person** and **Employee** are node labels. The semantics and constraints of labels are defined by the DBMS, schema, and application logic.

In RDF:

~~~turtle
@prefix ex:   <https://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:U01 a ex:Person, ex:Employee .

ex:Employee rdfs:subClassOf ex:Person .
~~~

RDF uses **rdf:type** triples to state that a resource belongs to a class. **RDFS** also defines vocabulary relationships, such as **rdfs:subClassOf**, which can allow inferring that an Employee is also a Person if the system performs appropriate entailment.

**Key differences to remember:**

- A property graph label is usually an explicit classification/lookup mechanism inside the graph database.
- An RDF class is a **resource identified by an IRI**, capable of linking into a vocabulary system and semantic rules.
- Declaring an ontology does not mean every SPARQL query automatically applies reasoning; **entailment/reasoning** depends on the system, configuration, and query mode.

A property graph can still build a type hierarchy in nodes/edges or the application layer. RDF simply provides a standardized foundation better suited for exchanging and interpreting classes/relationships across sources.

## 8. Single-valued and multi-valued properties

### 8.1. Property graph: property structure depends on the engine

For example, a person has two phone numbers:

~~~text
Person U01
  name = "An"
  phone = ["0901...", "0902..."]
~~~

Some engines support list-typed properties, while others support multi-valued attributes differently or restrict types stored on a node. An application can use a **PhoneNumber node** and a **HAS_PHONE** edge when phone numbers need metadata such as verification date or status.

### 8.2. RDF: multiple triples can share the same subject and predicate

~~~turtle
@prefix ex: <https://example.org/> .

ex:U01 ex:phone "0901..." ;
       ex:phone "0902..." .
~~~

RDF does not assume by default that **ex:phone** is single-valued. Nor does it assume that the absence of an **ex:phone** triple means the resource has no phone number.

To require that a user must have exactly one userId, you can use **SHACL** or another validation mechanism:

~~~turtle
@prefix ex: <https://example.org/> .
@prefix sh: <http://www.w3.org/ns/shacl#> .

ex:PersonShape a sh:NodeShape ;
    sh:targetClass ex:Person ;
    sh:property [
        sh:path ex:userId ;
        sh:minCount 1 ;
        sh:maxCount 1
    ] .
~~~

SHACL here expresses **data validation rules**, not a statement that automatically creates a UNIQUE INDEX or enforces transactions. You must run the SHACL validator at the right time and apply a violation-handling policy.

In property graphs, engine constraints and indexes also have their own scope. Managing types, cardinality, and data validation is a design responsibility in both models.

## 9. Querying: how do Cypher and SPARQL view the graph differently?

### 9.1. Cypher describes paths between nodes and relationships

Given a graph with FOLLOWS edges, retrieve the people An follows:

~~~cypher
MATCH (a:Person {userId: 'U01'})-[r:FOLLOWS]->(b:Person)
RETURN b.userId, b.name, r.since;
~~~

The language directly describes the **node – relationship – node** pattern. To read properties of the edge, bind a relationship variable **r**.

### 9.2. SPARQL matches triple patterns

With RDF containing the direct statement **ex:U01 ex:follows ex:U02**:

~~~sparql
PREFIX ex: <https://example.org/>

SELECT ?person ?name
WHERE {
    ex:U01 ex:follows ?person .
    ?person ex:name ?name .
}
~~~

Here, each line inside WHERE is a **triple pattern**. Shared variables are bound and joined to produce results, analogous to joining patterns in a graph.

With the **FollowEvent**-based relationship model, querying the start date as well:

~~~sparql
PREFIX ex:  <https://example.org/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

SELECT ?person ?name ?since ?source
WHERE {
    ?event a ex:FollowEvent ;
           ex:follower ex:U01 ;
           ex:followee ?person ;
           ex:since ?since ;
           ex:source ?source .

    ?person ex:name ?name .
    FILTER(?since >= "2026-01-01"^^xsd:date)
}
ORDER BY DESC(?since)
~~~

This SPARQL snippet queries **event resources**, because plain RDF has no properties attached directly to the **follows** triple. If the application stores both follow events and current follow relationships, queries must select the right representation for the business intent.

### 9.3. Multi-hop paths

For example, finding people An follows directly or indirectly:

~~~cypher
MATCH (a:Person {userId: 'U01'})-[:FOLLOWS*1..3]->(candidate:Person)
RETURN DISTINCT candidate.userId;
~~~

Corresponding illustration using a SPARQL property path:

~~~sparql
PREFIX ex: <https://example.org/>

SELECT DISTINCT ?candidate
WHERE {
    ex:U01 ex:follows+ ?candidate .
}
~~~

The two examples **are not strictly equivalent**: Cypher illustrates paths of 1–3 hops, whereas SPARQL's **+** means **one or more hops**. Rules for deduplicating cyclic paths, result semantics, algorithms, limits, and performance depend on the language/engine. Deep traversal queries can cause path explosion, so bounds should match the real problem.

### 9.4. Neither language has a monopoly on either model

Cypher is commonly associated with property graphs; SPARQL is the standard language for RDF. Yet some products support multiple interfaces or convert between models. True query capability depends on the engine, indexes, optimizer, and APIs; **you cannot judge performance from the name Cypher or SPARQL alone**.

## 10. RDF schema, ontology, and reasoning: the added value of standard semantics

One advantage of the RDF ecosystem is the ability to use identified, shared vocabularies alongside standards such as:

| Technology | Typical role |
| --- | --- |
| **RDF** | Models triples making statements about resources |
| **RDFS** | Describes classes, properties, subclasses, basic domain/range |
| **OWL** | Expresses richer ontology semantics with corresponding reasoning rules |
| **SHACL** | Validates whether a data graph satisfies desired shape constraints |
| **SPARQL** | Queries and processes RDF data |
| **Turtle, N-Triples, JSON-LD, TriG** | Ways to serialize RDF/datasets according to each format's capabilities |

### 10.1. Subclass reasoning example

~~~turtle
@prefix ex:   <https://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:SeniorEngineer rdfs:subClassOf ex:Engineer .
ex:Engineer rdfs:subClassOf ex:Employee .
ex:U01 a ex:SeniorEngineer .
~~~

With appropriate **RDFS entailment**, the system can infer:

~~~text
ex:U01 rdf:type ex:Engineer
ex:U01 rdf:type ex:Employee
~~~

However, a triplestore without reasoning enabled may only return directly stored triples. To ensure the application always sees expected results, you must decide whether to **materialize inferred triples**, compute inference at query time, or have the application expand the class hierarchy itself.

### 10.2. "Absence of a statement" does not mean the statement is false

RDF/OWL semantics typically apply the **open-world assumption**: data not stating a fact does not imply that fact is false. For instance, lacking the triple **ex:U01 ex:hasLicense ex:LicenseA** does not prove U01 has no license; the data might simply be incomplete.

A business application often needs validation under a **closed-world** assumption for specific rules, such as "a profile must have at least one verified email before activation". SHACL, transactions, and application validation help enforce those requirements.

Do not conflate:

- **Ontology reasoning**: what additional statements follow from a set of statements under the chosen semantics?
- **Validation**: does the data satisfy the application's mandatory rules?
- **Transaction constraint**: which write operations must be rejected to preserve invariants?

RDF/OWL does not by itself replace a business validation system; nor does a property graph prevent an application from building its own semantic layer.

## 11. Named graphs and data provenance

A basic RDF graph is a set of triples. An **RDF dataset** can contain one default graph and multiple **named graphs**. A named graph's name is an IRI; when needed, data can be expressed as a **quad**:

~~~text
(graph, subject, predicate, object)
~~~

Example of two sources providing information:

~~~trig
@prefix ex: <https://example.org/> .

ex:sourceA {
    ex:U01 ex:name "An"@vi .
    ex:U01 ex:worksFor ex:CompanyX .
}

ex:sourceB {
    ex:U01 ex:name "An Nguyen"@vi .
}
~~~

TriG illustrates two named graphs, **ex:sourceA** and **ex:sourceB**. Separating sources lets the application query data by provenance at the statement-set level:

~~~sparql
PREFIX ex: <https://example.org/>

SELECT ?graph ?name
WHERE {
    GRAPH ?graph { ex:U01 ex:name ?name . }
}
~~~

Understand the limitations:

- A graph name only provides context/dataset grouping; it does not inherently carry semantics like "this source is trustworthy" or "this record is effective as of date X".
- If you need publication time, license, creator, and trust level, you must model additional metadata and usage rules.
- One triple can appear in multiple named graphs. Do not merge them into a single graph and accidentally lose source information.

Property graphs can also attach **sourceId**, **provenance**, labels, or source nodes to data. Named graphs are a mechanism at the RDF dataset model level, not a claim that property graphs cannot manage provenance.

## 12. Direct comparison across design dimensions

| Dimension | Property graph | RDF |
| --- | --- | --- |
| Primary representation unit | Node, edge, property | **Subject–predicate–object** triple |
| Representing node attributes | Properties attached to a node | Triples with resource subject and literal/resource object |
| Representing relationships | Directed, typed edge | Predicate IRI connecting subject and object |
| Relationship metadata | Usually attached directly to the edge | Usually event/reification resource or extension mechanism |
| Edge identity | Relationships usually have their own identity in the graph | A triple in a graph has no independent edge ID |
| Entity identity | Internal ID and business properties; can use external identifiers | IRI/blank node; IRIs are well suited for linked data |
| Labels, types | Node labels/relationship types | rdf:type and class/property resources |
| Multi-valued data | Depends on model/engine; can use collections or multiple nodes/edges | Multiple triples with the same subject/predicate |
| Datatype representation | Property types supported by the engine | RDF literals with datatype/language |
| Vocabulary and data exchange | Can define custom schema, requires mapping during integration | RDF/RDFS/OWL and IRIs for shared vocabularies |
| Semantic reasoning | Usually extended by application/engine | Standardized entailment regimes; requires supporting engine/config |
| Data validation | Constraints and validation depend on engine | SHACL or other validation; not synonymous with ACID |
| Common query languages | Cypher, Gremlin, or vendor APIs | SPARQL |
| Named graphs/quads | Not a universal core component | RDF datasets support named graph context |
| Multi-hop traversal | Well suited for pattern matching/traversal | SPARQL property paths; depends on engine and goals |
| Exchange standards | Depends on product and export formats | Multiple standard serializations such as Turtle, JSON-LD |

This is a **data model comparison**, not a ranking of speed or reliability. A property graph can perform knowledge-integration queries well; an RDF triplestore can optimize traversal. You must evaluate concrete data, workloads, and product capabilities.

## 13. Converting a property graph to RDF: what can be lost?

Suppose a property graph contains:

~~~text
Node 1: :Person {id=U01, name=An}
Node 2: :Person {id=U02, name=Binh}
Edge 1: U01 -[:FOLLOWS {since=2026-01-10}]-> U02
Edge 2: U01 -[:FOLLOWS {since=2026-04-01}]-> U02
~~~

If converted naively into:

~~~turtle
@prefix ex: <https://example.org/> .

ex:U01 a ex:Person ;
       ex:name "An"@vi ;
       ex:follows ex:U02 .

ex:U02 a ex:Person ;
       ex:name "Binh"@vi .
~~~

then the data loses information about **two distinct edges** and **two timestamps**. The RDF graph contains only a single statement **ex:U01 ex:follows ex:U02**.

### 13.1. Mapping that preserves individual relationship identity

One possible mapping:

~~~turtle
@prefix ex:  <https://example.org/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:Follow1 a ex:FollowEvent ;
    ex:follower ex:U01 ;
    ex:followee ex:U02 ;
    ex:since "2026-01-10"^^xsd:date .

ex:Follow2 a ex:FollowEvent ;
    ex:follower ex:U01 ;
    ex:followee ex:U02 ;
    ex:since "2026-04-01"^^xsd:date .
~~~

Each edge is mapped to a **resource with its own IRI**, thereby preserving the distinction between the two follow occurrences. Choose a stable ID policy, especially if data must be synchronized repeatedly between the two systems.

### 13.2. Mapping choices that must be defined

| Source data | Question when converting to RDF |
| --- | --- |
| Internal node ID | Generate a stable IRI from a business key or use a dedicated ID mapping? |
| Node label | Map to which rdf:type? Is there a corresponding ontology class? |
| Node property | Use which predicate and datatype/language? |
| Relationship type | Map to a direct predicate or an event resource? |
| Relationship property | Attach to an event resource, statement resource, or another mechanism? |
| Multiple edges with same endpoints/type | How to preserve identity and separate occurrences? |
| List/map property | Express as multiple triples, an RDF list, or nested resources? |
| Null/missing value | What does an absent triple mean in the business domain? |
| Transaction updates | Do RDF releases require consistent snapshots and versions? |

Do not assume exporting a property graph as a few simple triples is a **lossless conversion**. Define the goal: only reading current relationships, or also preserving history, provenance, and per-edge metadata.

## 14. Converting RDF to a property graph also involves trade-offs

Suppose RDF describes:

~~~turtle
@prefix ex: <https://example.org/> .

ex:U01 ex:name "An"@vi ;
       ex:name "Anne"@en ;
       ex:worksFor ex:CompanyX .
~~~

When bringing this into a property graph:

1. **ex:U01** can become a **Person** node with an **iri** property preserving the source identifier.
2. **ex:worksFor ex:CompanyX** can become a **WORKS_FOR** relationship to the CompanyX node.
3. The two names **"An"@vi** and **"Anne"@en** require a model capable of storing **language tags and multi-valued fields**. Keeping only **name = "An"** loses the English name.
4. If the RDF contains blank nodes, named graphs, or provenance-bearing triples, extra mapping rules are needed so those contexts are not lost.
5. RDFS/OWL definitions do not automatically turn into property graph constraints or reasoning. You may need to remodel them or keep a semantic engine alongside.

Some tools that import RDF into property graphs pick convenient default mappings, yet the application must inspect **which units of information are transformed**, especially for named graphs, multiple literals, and relationships with metadata.

## 15. Two application scenarios: choosing a representation

### 15.1. In-app recommendation and behavioral analysis graph

**Problem:** A social network needs to find friends of friends, users sharing groups, paths between two accounts, and recent interactions. Each relationship may carry **since**, **weight**, and **lastInteractionAt**.

A property graph is often convenient for expressing these operations:

~~~cypher
MATCH (me:Person {userId: 'U01'})-[:FOLLOWS]->(:Person)-[:FOLLOWS]->(candidate:Person)
WHERE candidate.userId <> 'U01'
RETURN candidate.userId, count(*) AS mutualPaths
ORDER BY mutualPaths DESC
LIMIT 10;
~~~

This is only a "followed via two hops" pattern; it does not yet filter out candidates An already follows directly, does not enforce privacy rules, and is not a complete recommendation algorithm. Going to production requires explicit relationship direction constraints, deduplication, indexes, and traversal cost limits.

Property graphs make it straightforward to operate directly on edges and edge properties. RDF can also model this network; the choice further depends on query APIs, graph algorithm needs, and operational tooling.

### 15.2. Multi-source integrated knowledge graph

**Problem:** An organization combines data about products, research, documents, suppliers, and organizations from many systems. Different sources refer to the same concept by different names, use multiple languages, and require data provenance tracing.

RDF has advantages in:

- Identifying resources with shareable **IRIs**.
- Describing vocabularies and classes with RDF/RDFS/OWL.
- Exchanging data via standard syntaxes such as Turtle or JSON-LD.
- Querying datasets with SPARQL.
- Organizing statements into **named graphs** when distinguishing sources.

However, a knowledge graph **is not required** to use RDF. You can build a knowledge graph with a property graph if identification, provenance, integration, and semantic requirements are designed appropriately.

**Knowledge graph** describes the goal of organizing knowledge and linking data; **property graph/RDF** describes the representational model. The two concepts sit at different levels.

## 16. The model alone does not determine all database capabilities

A common comparison error is attributing every technical characteristic of a single product to the entire model:

- "Property graphs are always faster than RDF" — impossible to conclude without knowing the queries, indexes, data distribution, and engine.
- "RDF always includes OWL reasoning" — RDF only represents statements; reasoning requires support and configuration.
- "RDF has no edge properties so it cannot store relationship history" — you can still model event resources, named graphs, or suitable metadata techniques.
- "Property graphs are schemaless" — engines can support constraints, indexes, and property types; the application still needs a logical schema.
- "Because RDF is standardized, data is automatically clean" — sharing syntax and identifiers does not eliminate bad data, conflicting IRIs, or disagreements between sources.
- "Two graphs are equivalent if they draw the same diagram" — diagrams can omit edge identity, datatypes, language tags, provenance, and predicate semantics.

When selecting a DBMS, also evaluate **transactions, concurrency, durability, backup/restore, access control, sharding/replication, indexing, query planner, cost, and deployment limits**. These factors belong to the product and architecture, not directly to whether it stores a property graph or RDF.

## 17. Process for designing a graph from a concrete problem

### Step 1: Write down the questions the system must answer

For example, with users and organizations:

| Question | Required data |
| --- | --- |
| Who is An currently following? | Current relationships |
| When did An start following Binh? | Start date of each relationship |
| How many times has a person re-followed? | Distinct identity per event |
| Which organization did a person belong to at time T? | Membership history and effective intervals |
| Are two sources talking about the same person? | IRI/ID, identity reconciliation, provenance |
| Which profiles are missing a mandatory email? | Validation rules |

These questions determine whether a relationship should be modeled as an **edge with properties**, an **event node/resource**, a simple triple, or a set of contextualized statements.

### Step 2: Distinguish entities, relationships, and events

Example:

~~~text
Entities:       Person, Company
Relationships:  follows, worksFor
Events:         FollowStarted, FollowEnded, EmploymentStarted
Sources:        ImportBatch, PartnerSystem, APIEvent
~~~

If the business only needs the **current state**, a direct edge may suffice. If it needs **multiple occurrences, history, and provenance**, assign identity to the appropriate event or statement.

### Step 3: Choose durable identifiers

For a property graph, define **userId** and appropriate business constraints. For RDF, establish IRI namespaces, ID mapping rules, and handling of URL/namespace changes. Never use display names to identify people.

### Step 4: Define multi-valued data and time semantics

Clarify whether a relationship can occur multiple times, whether properties can hold multiple values, and whether timestamps mean "created", "effective from", "recorded", or "updated". Standardize timezones, datatypes, and missing values.

### Step 5: Determine semantic and validation requirements

If the system needs shared vocabularies, type alignment, cross-source linking, and reasoning, RDF/RDFS/OWL/SHACL are worth evaluating. If the workload is mainly internal application traversal and reading edge metadata, a property graph may keep the query model closer to business logic.

### Step 6: Test real queries and evaluate cost

Create representative data, measure latency and the number of vertices/edges/triples accessed, and test high-fan-out cases and *supernodes*. Deep multi-hop queries can explode result counts in both models; apply depth bounds, filters, and appropriate pagination.

### Step 7: Plan updates, backups, and data export

When synchronizing from multiple systems, define the source of truth, versioning, idempotency, delete/rename handling, and metadata preservation across export/import. RDF requires checking datatypes, language tags, blank nodes, and named graphs; property graphs require checking label, property, and edge identity mappings.

## 18. Practice exercises

### Exercise 1: Choose the unit of data

A project management system records that employee **E01** participates in project **P02** in the role **Reviewer**, starting **2026-03-01**. It needs to answer "Who is currently participating in project P02?".

**Task:** Express this in both property graph and RDF.

**Hint:**

~~~text
Property graph:
  (E01:Employee)-[:PARTICIPATES_IN {
     role: "Reviewer", since: "2026-03-01"
  }]->(P02:Project)

RDF using an event/membership resource:
  ex:Membership001 a ex:Membership ;
      ex:employee ex:E01 ;
      ex:project ex:P02 ;
      ex:role "Reviewer" ;
      ex:since "2026-03-01"^^xsd:date .
~~~

If roles change over time, treating **membership** as a resource with its own lifecycle is usually clearer than merely overwriting the current role.

### Exercise 2: Detect information loss during conversion

A property graph has two distinct **LIKES** edges from U01 to Book01, one dated 02/01 and one dated 03/05, representing two interactions. A converter outputs only the triple:

~~~text
(U01, likes, Book01)
~~~

**Question:** What information disappears? How can it be preserved?

**Hint:** Both the identities of the two events and the two timestamps are lost. Create two interaction resources with separate IDs, or use a representation with metadata preserved according to the target system's contract.

### Exercise 3: Read RDF triples

~~~turtle
@prefix ex: <https://example.org/> .

ex:Book01 a ex:Book ;
          ex:title "Databases"@vi ;
          ex:author ex:U01 .
~~~

**Question:** How many triples are there? Is the object of **ex:author** a literal or an IRI?

**Hint:** There are three triples: type, book title, and author. The object of **ex:author** is the IRI **ex:U01**; the object of **ex:title** is a literal with language tag **vi**.

### Exercise 4: Reasoning or data validation?

Given the declaration **ex:Manager rdfs:subClassOf ex:Employee** and the triple **ex:U01 rdf:type ex:Manager**, U01's profile is missing **ex:email**.

**Question:** What can RDFS help infer? Which tool is needed to require that a profile must have an email?

**Hint:** With appropriate entailment enabled, you can infer that U01 has type **Employee**. To check mandatory email cardinality, use SHACL or application validation; an RDFS subclass axiom does not reject a record missing an email.

### Exercise 5: Choose a model for two applications

**Application A** mainly finds 2–4 hop paths between accounts, with edges carrying weights and interaction timestamps; data does not need to be shared outside the organization.

**Application B** combines research catalogs from different sources, must exchange data with partners, and identifies classes/properties via standard vocabularies in multiple languages.

**Hint:** A should evaluate a property graph first because pattern traversal and edge properties fit the problem closely. B should evaluate RDF first because of IRIs, vocabularies, serializations, SPARQL, and named graphs. This does not mean the final choice is fixed: semantics, workloads, costs, and tooling of each system must still be checked.

### Exercise 6: Read named graphs

Two named graphs both talk about **ex:U01** but provide different names: **"An"@vi** and **"Anne"@en**. If exported into a property graph node with field **name = "An"**, what is lost?

**Hint:** You lose the English name, language tags, and source identity of each statement. If preserving that information is required, choose a multi-valued model with language and provenance, or retain the original RDF for querying.

## 19. Conclusion

A **property graph** represents entities with nodes and relationships with edges that can carry properties. It is especially intuitive when the application needs to traverse relationships and operate on edge metadata. **RDF** represents data as **subject–predicate–object** triples using IRIs and shareable vocabularies; together with RDFS/OWL/SHACL/SPARQL, RDF offers a strong ecosystem for knowledge modeling, data integration, and standardized semantics.

The core difference does not lie merely in query syntax. **Edge identity, how properties attach to relationships, multi-valued representation, provenance, datatypes, and the meaning of classes/properties** can all shift when moving between the two models. Choose based on business questions, identification strategy, integration requirements, and information that must be preserved; only then evaluate the engine, indexes, transactions, and real-world performance.
