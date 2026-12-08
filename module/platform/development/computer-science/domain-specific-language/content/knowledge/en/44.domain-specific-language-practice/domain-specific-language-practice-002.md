# Writing a Glossary

A Domain-Specific Language (DSL) project often uses many concepts from both programming languages and the business domain. A word like module, target, resource, provider, binding, or environment can carry different meanings depending on the product. If each document, API, diagnostic, and team member uses a different term, learners will struggle, developers can easily design inconsistent interfaces, and operators may misinterpret configurations.

A **glossary** is a collection of important terms together with their definitions, usage, and related information. In a DSL project, a glossary helps unify language across specifications, source code, API documentation, examples, error messages, and team communication. It also helps newcomers understand the domain without guessing the meaning of words appearing in code or docs.

For example, a DSL may use concepts such as Project, Workspace, Module, Target, Artifact, and Provider. Without clear definitions, documentation writers might treat Project and Workspace as synonyms, while the toolchain treats them as two distinct scopes. A glossary establishes canonical meanings and helps components use terms consistently.

In the **Practice Project** chapter, writing a glossary is an activity that creates a shared asset for the entire project. The work goes beyond listing words and translating definitions. It requires selecting valuable terms, determining canonical definitions, distinguishing closely related concepts, recording examples in proper context, managing changes, and integrating the glossary into the development workflow.

## 1. What is a glossary?

A glossary is a structured list of terms for a domain or product. Each entry typically has a canonical name, definition, context, example, and links to related terms.

A basic entry:

~~~yaml
term: Module
definition: >
  A named unit of DSL source that groups declarations and exposes
  a defined interface to other modules.
context: Language model
preferredTerm: module
related:
  - Project
  - Import
  - Namespace
example: 'import "network.dsl"'
status: approved
~~~

The actual structure can be a Markdown table, YAML, JSON, a spreadsheet, or a terminology management system. What matters is that an entry can be searched, reviewed, and updated.

### 1.1. Glossary vs. dictionary

A dictionary explains the general meaning of words in a natural language. A glossary focuses on specialized meaning within a domain or product. For instance, the word target in English has many senses; in a DSL compiler, Target may be the output platform for which the backend generates artifacts.

### 1.2. Glossary vs. acronym list

An acronym list only explains abbreviations like AST, IR, CLI, or API. A glossary includes full terms, domain concepts, component names, and acronyms. A dedicated group for acronyms can exist within the same glossary.

### 1.3. Glossary vs. API reference

An API reference describes how to call interfaces. A glossary explains the concepts used in those interfaces. An API page can link to the glossary to explain Project, Artifact, or Execution Context.

### 1.4. Glossary vs. style guide

A style guide specifies writing style, capitalization, punctuation, and terminology preferences. A glossary records meanings and relationships among terms. The two documents should link to each other.

## 2. Why does a DSL project need a glossary?

A DSL involves terminology across multiple layers:

- Language syntax: declaration, expression, literal, block.
- Compiler: lexer, parser, AST, IR, semantic analysis.
- Domain model: service, resource, environment, policy.
- Tooling: workspace, project, target, artifact.
- Runtime: evaluation, execution context, capability.
- API: provider, consumer, contract, schema.

A single word can appear in code, UI, logs, documentation, and cross-team discussions. A glossary reduces divergence in understanding.

### 2.1. Increase consistency

If the same concept is called a deployment target in one place and an execution environment in another, readers may think they are two distinct concepts. A glossary specifies the preferred term.

### 2.2. Help newcomers learn

Newcomers can look up a word immediately when encountering it in a tutorial or diagnostic. A glossary also helps people from different backgrounds share an understanding of the domain.

### 2.3. Support API design

Class, method, field, and command names should reflect the same conceptual model. A glossary helps avoid conflicting names or words with overly broad meanings.

### 2.4. Reduce communication errors

During reviews or incidents, the team needs to clearly distinguish parser error, semantic error, validation error, and runtime error. Canonical definitions reduce time spent explaining.

### 2.5. Support translation

If the project has multilingual documentation, the glossary stores canonical terms in each language and notes which words should remain untranslated.

### 2.6. Support search and onboarding

A glossary can become an index for docs, API references, and training materials. Search synonyms help find an entry even when users enter an older term.

## 3. Defining glossary scope

Before collecting terms, determine which parts of the product the glossary covers.

A DSL platform can have scopes such as:

| Scope | Contents |
|---|---|
| Language glossary | Syntax, expressions, types, and declarations |
| Compiler glossary | Lexer, parser, AST, IR, and optimization |
| Domain glossary | Business concepts described by the DSL |
| Toolchain glossary | CLI, project, workspace, target, and artifact |
| Runtime glossary | Evaluation, execution, capability, and host functions |
| API glossary | Provider, consumer, contract, and schema |
| Operations glossary | Environment, deployment, release, and rollback |

### 3.1. Audience

Identify whether readers are developers, DSL authors, plugin authors, operators, technical writers, or business users. Definitions need to be accurate enough for the audience without assuming everyone knows compiler terminology.

### 3.2. Boundary

Not every English word appearing in the repository needs to go into the glossary. Focus on words with specialized meanings, high confusion risk, frequent usage, or impact on design decisions.

### 3.3. Product terminology

Command, module, API, feature, and resource names can be product-specific names. Distinguish proper names from generic concepts so a proper name is not mistakenly defined as a universal concept.

### 3.4. Out of scope

Clearly state that the glossary is not meant to replace a dictionary, language specification, API reference, or domain policy. Rather, it helps connect those documents.

## 4. Collecting terms

Do not start by inventing a long word list from scratch. Collect terms from the source and real activities of the project.

Sources may include:

- Language specification and grammar.
- README, tutorials, and API reference.
- Public API source code.
- Class, type, field, and command names.
- Diagnostics and error codes.
- Project manifests and configuration schemas.
- Architecture Decision Records.
- Issues, pull requests, and review discussions.
- Support tickets and onboarding questions.
- Domain business vocabulary.

### 4.1. Extract from source

Search for public identifiers, enums, commands, and schema properties. Rarely used internal names do not necessarily need to be in the glossary.

### 4.2. Extract from documentation

Read headings, code samples, and definitions in docs. Words used repeatedly without definition are good candidates.

### 4.3. Collect from users

Record words users frequently ask about, confuse, or use differently from the development team. This signals that the glossary needs to clarify them.

### 4.4. Collect from domain experts

Domain experts can determine business meanings that developers cannot infer from field names. For example, Resource might be a managed infrastructure object rather than computer resources in general.

### 4.5. Record synonyms and variants

Collect alternative phrasings, abbreviations, legacy names, and translations. Do not delete a synonym just because it is not the canonical name; record it for search and cross-referencing.

## 5. Criteria for selecting terms

A good glossary focuses on terms that deliver value to readers.

Prioritize words that:

- Have a specialized meaning in the DSL or domain.
- Could be confused with another concept.
- Appear in APIs, source, or diagnostics.
- Are used across multiple teams.
- Affect security, lifecycle, or runtime behavior.
- Have multiple synonyms or translations.
- Have changed meaning across versions.

### 5.1. Do not put every identifier in the glossary

Local variable names, test fixture names, or internal class names usually do not need definitions. Public APIs and domain concepts deserve priority.

### 5.2. Select terms by misinterpretation risk

For example, Module and Package may be used interchangeably. If the toolchain distinguishes them, provide separate entries and describe the boundary.

### 5.3. Select by frequency and impact

A rare term related to destructive deployment may be more important than a frequent yet self-explanatory word.

### 5.4. Group related terms

Terms can be grouped under Language, Compiler, Project, Runtime, API, and Operations. Grouping aids organization, though each entry still needs its own ID or anchor.

## 6. Structure of a glossary entry

An entry can contain the following fields:

| Field | Purpose |
|---|---|
| Term | Canonical term name |
| Definition | Short, accurate definition |
| Context | Domain or component where it is used |
| Preferred form | Recommended spelling/form |
| Synonyms | Synonyms or alternative names |
| Acronym | Abbreviation if applicable |
| Part of speech | Noun, verb, or adjective when helpful |
| Example | Correct usage example |
| Related terms | Related concepts |
| See also | Links to detailed documentation |
| Status | Draft, review, approved, deprecated |
| Owner | Responsible person or team |
| Version | Version in which this meaning began |

Not every entry needs every field. Choose a schema suited to project scale and needs.

### 6.1. Term

Use singular form for nouns where appropriate. Keep API names or proper nouns intact according to product conventions.

### 6.2. Definition

A definition should start with the category of concept and then state what distinguishes it. Avoid circular definitions that reuse the term itself.

Weak example:

~~~text
Parser: A component that performs parsing.
~~~

Clearer example:

~~~text
Parser: A component that receives tokens from the lexer and builds a parse tree or AST according to the DSL grammar.
~~~

### 6.3. Context

Context helps disambiguate meanings of the same word. Target in a compiler may differ from target in a test framework.

### 6.4. Synonyms

Synonyms may be legacy terms, internal team shorthand, or terms common in other domains. Indicate which synonyms are acceptable and which should not be used in new documentation.

### 6.5. Example

Examples should demonstrate the exact meaning in source, API, or workflow. Avoid vague examples that lead readers to infer unguaranteed semantics.

### 6.6. Related terms

Link to easily confused or related concepts. For instance, AST relates to Parse Tree, Parser, and Semantic Analysis.

### 6.7. Status and owner

Draft entries need review before becoming canonical. An owner makes it clear who can decide when disagreements arise.

## 7. Writing clear and accurate definitions

The definition is the most important part of a glossary.

A good definition typically:

- Is concise yet sufficiently distinguishing.
- Uses already defined or common words.
- States the category of concept.
- Avoids circularity.
- Does not repeat the term name verbatim.
- Does not mix recommendations with guaranteed behavior.
- Does not describe implementation details unless they are essential to the concept.

### 7.1. Use genus and differentia

A helpful technique is to start with the general class of concept, then state the differentiating characteristics.

Example:

~~~text
Artifact: A storable or distributable output produced by a project's build, compile, or packaging process.
~~~

"Output" is the concept class; "storable or distributable" and its origin distinguish an artifact from a log or temporary file.

### 7.2. Avoid defining solely by purpose

For example, "Workspace is a place to work" is not clear enough. Describe it as a scope grouping projects, folders, or modules managed by a tool or editor.

### 7.3. Distinguish closely related concepts

If two words differ, the entry should state the boundary clearly. Do not write "Project is similar to Workspace" while omitting the difference.

### 7.4. Avoid absolutizing

Do not write "every parser always..." if the DSL supports multiple parser implementations. Definitions must reflect the project's actual contract.

### 7.5. Distinguish definition and usage note

A definition answers what the term is. A usage note explains how to write or use it in documentation or source.

### 7.6. State the scope

A word may carry different meanings across modules. Document the context instead of forcing all meanings into a single definition.

## 8. Standardizing names, capitalization, and spelling

The glossary should specify canonical forms so documentation and APIs remain consistent.

Example:

| Preferred term | Avoid using instead | Notes |
|---|---|---|
| Workspace | Work space | Concept name in tooling |
| Code generator | Codegen in guide prose | Codegen may be used in identifiers |
| Type checker | Type validation when referring to this phase | The two concepts may differ |
| Deployment environment | Runtime target if not the same meaning | Specify scope clearly |
| Plugin | Plug-in or extension if referring to a single concept | Pick one canonical form |

### 8.1. Capitalization

Specify when to use Title Case, lowercase, or PascalCase. For example, general concepts in prose may use lowercase; public type names like ParseResult preserve exact API casing.

### 8.2. Hyphenation

Pick one consistent form for compound terms such as code generation, build-time, runtime, and end-to-end. Do not allow multiple spellings of the same term across the same doc set.

### 8.3. Singular and plural

Entries typically use the singular form. In prose, use plural according to grammar rules without creating duplicate entries.

### 8.4. Acronyms

Spell out acronyms on first occurrence in long documents. The glossary stores both the full form and the abbreviation.

### 8.5. API identifiers

Do not translate class, method, field, or command names. Explanations in Vietnamese can be added alongside the canonical name.

## 9. Bilingual glossary

A project may use English in source/API and Vietnamese in learning documentation. A bilingual glossary preserves accurate meaning while remaining accessible.

A bilingual entry might look like:

~~~yaml
term:
  en: "Semantic analysis"
  vi: "Phân tích ngữ nghĩa"
definition:
  vi: >
    Giai đoạn kiểm tra ý nghĩa của cấu trúc cú pháp, bao gồm
    name resolution, type checking và các quy tắc domain.
preferred: true
context: Compiler
~~~

### 9.1. Choosing translations

Pick one translation to use consistently throughout. If a term has no natural translation, keep the English term and explain its meaning.

### 9.2. Do not literally translate API names

Type, command, and field names must stay intact so readers can locate them in code. Definitions can be written in Vietnamese.

### 9.3. Synonyms per language

A term may have several common translations. Record the preferred translation and aliases for searchability.

### 9.4. Translation status

If a translation has not been reviewed by a domain expert, mark it draft or unreviewed. Do not present a provisional translation as an official term.

### 9.5. Locale-specific behavior

If terms appear in the UI, align with the product's localization glossary and style guide.

## 10. Distinguishing easily confused terms

A glossary provides high value when clarifying pairs of closely related concepts.

### 10.1. Project and Workspace

A Project is a product or build unit containing a manifest, source, and dependencies. A Workspace is a working scope managed by an editor or tool that can contain one or more projects.

### 10.2. Module and Package

A Module is a structural unit or namespace in the language/toolchain. A Package is a distribution unit with version and dependency metadata. A module can be packaged inside a package, yet the two concepts are not inherently identical.

### 10.3. Parser and Compiler

A Parser turns tokens into a parse tree or AST. A Compiler is a broader pipeline, typically comprising parsing, semantic analysis, optimization, and code generation.

### 10.4. AST and IR

An AST reflects source structure. An IR is an intermediate representation designed for compiler passes or backends. A compiler may have multiple IRs.

### 10.5. Build and Deploy

Build creates artifacts from source and dependencies. Deploy delivers artifacts or configuration to a running environment. A successful build does not mean deployment has occurred.

### 10.6. Target and Environment

Target typically identifies the platform or output format a compiler/backend aims for. Environment is the resource, configuration, and policy context where an artifact runs or is deployed. An environment may use a specific target.

### 10.7. Validation and Verification

Validation checks whether an input or model satisfies defined rules. Verification confirms that an implementation or artifact meets a specification/contract. The project must define consistent usage for both words.

### 10.8. Error and Diagnostic

An Error is a category of issue or failure state. A Diagnostic is structured information emitted by tooling, which may be an error, warning, or info.

## 11. Terminology group for the DSL language

Language terms should have definitions matching the concrete grammar.

| Term | Brief definition |
|---|---|
| Grammar | Set of rules defining valid source structure |
| Token | Lexical unit produced by the lexer |
| Identifier | Name used to identify a declaration or reference |
| Keyword | Token with reserved syntactic meaning |
| Literal | Syntax representing a direct value |
| Expression | Construct evaluated to produce a value |
| Statement | Construct expressing an action or declaration per the grammar |
| Declaration | Construct introducing a name or component |
| Scope | Region within which a name can be resolved |
| Binding | Association linking a name to a declaration or value |
| Type | Classification of values and valid operations |
| Annotation | Metadata attached to a declaration or node |
| Block | Group of constructs enclosed by delimiters per the grammar |
| Reference | Way source points to a declaration or resource |

### 11.1. Define according to the language specification

If the grammar distinguishes Statement and Declaration, the glossary must preserve that distinction. Do not borrow definitions from another language and force them onto the DSL.

### 11.2. Include short examples

Example:

~~~text
let replicas = 3
~~~

In this line, let is a keyword, replicas is an identifier, 3 is an integer literal, and the entire line is a variable declaration according to the assumed grammar.

## 12. Terminology group for the compiler and toolchain

A DSL project often needs to explain:

| Term | Definition |
|---|---|
| Lexer | Component converting source characters into tokens |
| Parser | Component building a parse tree or AST from tokens |
| Parse Tree | Tree showing applied production rules |
| AST | Abstract syntax structure used for subsequent processing |
| Semantic Analysis | Phase checking meaning, names, and types |
| Name Resolution | Process mapping references to declarations |
| Type Checking | Checking expressions and operations for type compatibility |
| IR | Intermediate representation between source and backend |
| Optimization | Transforming representation to improve cost or output while preserving semantics |
| Code Generation | Generating target source or artifacts |
| Backend | Component transforming IR/model into output for a target |
| Diagnostic | Structured message about an error, warning, or information |
| Language Server | Service providing language features to editors |
| Runtime | Component executing DSL programs or providing host services |

### 12.1. Acronym list

Common acronyms:

| Acronym | Full form | Meaning |
|---|---|---|
| AST | Abstract Syntax Tree | Abstract syntax tree |
| IR | Intermediate Representation | Intermediate representation |
| CLI | Command-Line Interface | Command-line interface |
| API | Application Programming Interface | Application programming interface |
| LSP | Language Server Protocol | Protocol for communication between editor and language server |
| CI | Continuous Integration | Continuous integration |
| CD | Continuous Delivery/Deployment | Continuous delivery or deployment |
| SDK | Software Development Kit | Software development kit |
| ABI | Application Binary Interface | Binary interface between components |

### 12.2. Distinguish acronyms with multiple meanings

IR can mean different things across domains. The glossary needs to record context so readers do not apply the wrong meaning.

## 13. Terminology group for project and lifecycle

Project governance concepts also need definitions.

| Term | Definition |
|---|---|
| Repository | Version-controlled storage of source and change history |
| Project | Product or build unit with configuration and source |
| Workspace | Working space containing projects or modules |
| Module | Structural unit with an interface and dependencies |
| Package | Versioned distribution unit |
| Manifest | File describing project/package metadata and configuration |
| Lockfile | File recording exact dependency resolution |
| Dependency | Component a project needs to build or run |
| Artifact | Output generated and suitable for storage/distribution |
| Release | Published product version |
| Deployment | Process delivering artifacts/configuration to a target environment |
| Environment | Resource, configuration, and policy context at runtime |
| Migration | Process transitioning source, schema, or state to a new version |
| Deprecation | Status announcing an API/feature will cease to be supported |

### 13.1. Tie glossary to lifecycle

A word like Release can appear in the CLI, changelog, and deployment records. Its definition must match the actual release process.

## 14. Terminology group for API and data

An API/data glossary should clarify roles and schemas.

| Term | Definition |
|---|---|
| Provider | Component providing an API, event, or capability |
| Consumer | Component using an interface provided by a provider |
| Contract | Agreement on structure and behavior at a boundary |
| Schema | Description of data structure, types, and constraints |
| Serialization | Converting an object/model into a representation for transmission or storage |
| Deserialization | Restoring an object/model from a representation |
| Versioning | Assigning versions and managing interface or data evolution |
| Compatibility | Ability of versions to continue interacting per contract |
| Idempotency | Property that repeating an operation causes no extra side effects beyond defined semantics |
| Pagination | Splitting a large result set into bounded chunks |
| Cursor | Token or value used to continue reading from a position in a result set |

### 14.1. Do not define too generically

For example, "Schema is a data structure" does not distinguish a schema from a model or class. State clearly that a schema describes shape, types, required fields, and constraints.

## 15. Terminology group for security and governance

Security terms require precision because confusion can lead to misconfiguration.

| Term | Definition |
|---|---|
| Authentication | Verifying the identity of a caller |
| Authorization | Deciding which actions a caller is permitted to perform |
| Capability | Specific permission or power granted to a component |
| Least Privilege | Principle of granting only the minimum required permissions |
| Sandbox | Isolated environment limiting resources and permissions |
| Secret | Authentication credential or sensitive data requiring protection |
| Policy | Set of rules determining permitted behavior |
| Audit Trail | History recording actions and actors |
| Resource Limit | Cap on resources a task is allowed to consume |
| Threat Model | Description of assets, attackers, capabilities, and risks to address |
| Supply Chain | Chain of sources, dependencies, builds, and artifact distribution |
| Provenance | Metadata indicating which source and process produced an artifact |

### 15.1. Authentication and authorization

This pair is especially easy to confuse. Successfully verifying identity does not mean the caller is permitted to access every resource.

### 15.2. Policy and configuration

Configuration supplies values for the system to operate. Policy governs permitted behavior or state. A config value may be constrained by a policy.

## 16. Adding examples and relationships between terms

An easy-to-learn glossary should link concepts into groups.

Compiler relationship example:

~~~mermaid
flowchart TD
    S[Source] --> L[Lexer]
    L --> T[Tokens]
    T --> P[Parser]
    P --> A[AST]
    A --> M[Semantic Analysis]
    M --> I[IR]
    I --> B[Backend]
    B --> R[Artifact]
~~~

Some relationships:

- Lexer produces Token.
- Parser consumes Token and produces Parse Tree/AST.
- Semantic Analysis checks AST.
- IR represents intermediate results.
- Backend generates Artifact.

### 16.1. Related terms

Links should indicate direction or rationale:

- See also: related concept.
- Broader term: more general concept.
- Narrower term: more specific concept.
- Synonym: equivalent designation.
- Antonym/contrast: opposite concept or one needing distinction.

### 16.2. Cross-reference

From a Parser entry, readers should be able to navigate to Lexer, AST, Grammar, and Diagnostic. This builds a knowledge network instead of an isolated word list.

## 17. Choosing format and organizing glossary files

A glossary can be stored in multiple formats.

### 17.1. Markdown

Markdown is easy to review in Git, easy to read, and suitable for small or medium projects.

~~~text
docs/
    glossary/
        README.md
        language.md
        compiler.md
        project-lifecycle.md
        api-data.md
        security.md
~~~

### 17.2. Single YAML/JSON file with schema

Structured formats work well when generating websites, search indices, or automated duplicate checks.

### 17.3. Terminology database

Large organizations can use a terminology management system to manage owners, approvals, localization, and versions.

### 17.4. One file or multiple files?

A single file is easy to search when the glossary is small. As entry counts grow, split by domain while keeping a unified index and search.

### 17.5. Stable IDs

If entries are referenced from API docs or UI, assign stable IDs so renaming a term does not break links.

### 17.6. Source of truth

Designate a single authoritative location. Do not maintain the same definition across multiple files without a synchronization process.

## 18. Process for building a project glossary

A practical workflow:

1. Determine audience and scope.
2. Collect candidate terms from grammar, source, docs, and domain experts.
3. Standardize names and group by domain.
4. Detect synonyms, duplicates, and easily confused terms.
5. Write short, clear definitions with context.
6. Add examples and related terms.
7. Attach owner, status, and version as needed.
8. Review with domain experts and API owners.
9. Publish to docs or a terminology registry.
10. Integrate consistency checks into CI.
11. Update the glossary when APIs, grammar, or domain change.

### 18.1. Create candidate list

Start with a broad list, without treating every item as approved yet. Mark them with status candidate.

### 18.2. Group and deduplicate

Find entries with identical meanings or differing only in spelling. Decide the canonical term.

### 18.3. Write definitions

Use a uniform template and keep each definition focused on a single concept.

### 18.4. Domain review

Domain experts confirm business meaning; compiler/API owners confirm technical semantics.

### 18.5. Approve and publish

After review, mark approved and add to index/search. Unclear entries should remain draft rather than being published as canonical.

## 19. Managing synonyms, deprecated terms, and naming conflicts

Project language evolves. A concept may be renamed, or two teams may use the same word with different meanings.

### 19.1. Canonical term

Select a single standard name used across documentation, APIs, and official communication.

### 19.2. Synonyms

Record synonyms for searchability. If a synonym is not recommended in new content, mark it discouraged.

### 19.3. Deprecated terms

If an old word has been replaced, keep the entry with:

- Old name.
- Deprecated status.
- Replacement name.
- Version or date of change.
- Migration link.

### 19.4. Ambiguous terms

If one word has two meanings, either create two entries with separate contexts or pick more specific names.

### 19.5. Naming conflicts

If two modules use the same name for two different concepts, add namespaces or qualifiers to avoid ambiguity.

### 19.6. Do not silently redefine

Do not change the meaning of an existing entry without recording version/history. A word may already be in use across source, docs, and APIs.

## 20. Versioning and glossary history

A glossary should track how terminology changes over time.

### 20.1. Version metadata

Fields like introducedIn, deprecatedIn, and removedIn can be recorded. This helps when meanings are tied to a language version or API version.

### 20.2. Change history

Git history records who changed a definition and why. For large glossaries, maintain a terminology changelog.

### 20.3. Compatibility

If a term is renamed while the API still keeps the old name, the glossary must distinguish the preferred term from the current public identifier.

### 20.4. Translation history

When changing a translation, keep aliases for search and to help readers of older docs.

### 20.5. Review cadence

The glossary can be reviewed periodically or triggered by language releases, API changes, onboarding feedback, and domain model revisions.

## 21. Integrating the glossary into docs and tooling

A glossary is most useful when users can access it right where they encounter a term.

### 21.1. API reference

API pages can link to the glossary for complex types or concepts.

### 21.2. Diagnostics

Diagnostics can link to relevant glossary entries or concept guides, though error messages must still be self-explanatory.

### 21.3. IDE hover

A language server can provide hover documentation for keywords, built-in functions, or types. Glossary content can serve as the explanation source.

### 21.4. Search

Search should index preferred terms, synonyms, acronyms, and context. Users searching for an old term still land on the canonical entry.

### 21.5. Onboarding

Use the glossary in training and tutorials so learners share a common vocabulary.

### 21.6. Localization

UI and multilingual docs should use the same approved terminology database or glossary.

## 22. Glossary quality checks

Both automated and manual checks can be performed.

Automated checks:

- Duplicate terms.
- Entries missing definitions.
- Broken links.
- Non-existent related terms.
- Synonyms pointing to valid canonical terms.
- Status or version violating schema.
- Non-standard spelling.
- Invalid example code blocks if executable.

### 22.1. Duplicate detection

Compare normalized terms to catch casing or hyphenation differences. Do not auto-merge if two entries have different contexts.

### 22.2. Cross-reference validation

If entry A links to B, B must exist or external links must be clearly marked.

### 22.3. Definition review

Humans must verify that definitions are accurate, distinguish the concept, and are non-circular.

### 22.4. Example validation

Source/API examples should be checked against the corresponding tool version when possible.

### 22.5. Terminology lint

Docs lint can warn when documentation uses discouraged terms or non-standard spelling. Avoid false positives inside code identifiers or quotes.

### 22.6. Review status

Draft, in-review, approved, and deprecated need clear semantics. Do not treat every committed entry as approved.

## 23. Governance and ownership

A glossary needs accountable owners.

### 23.1. Glossary owner

The owner maintains structure, rules, and the review process.

### 23.2. Domain owner

Domain experts confirm business meaning.

### 23.3. API owner

API owners confirm public type, method, field, and behavior names.

### 23.4. Technical writer

Technical writers keep definitions clear, consistent, and audience-appropriate.

### 23.5. Contribution process

Contributors can propose entries or changes via pull requests. Reviews should check duplicates, context, and related terms.

### 23.6. Dispute resolution

When two teams disagree, the owner identifies the domain authority and records the decision. Never leave two conflicting definitions both in approved status.

## 24. Example glossary for a DSL platform

The following table illustrates part of a practice glossary:

| Term | Definition | Related |
|---|---|---|
| DSL | Language designed for a specific domain or set of tasks | Grammar, Language |
| Grammar | Set of rules describing valid source structure | Parser, Syntax |
| Lexer | Component converting characters into tokens | Token, Parser |
| Parser | Component building a parse tree or AST from tokens | Grammar, AST |
| AST | Abstract tree structure representing source after parsing | Parser, IR |
| Semantic Analysis | Phase checking meaning, names, and types | Type Checking, Resolver |
| IR | Intermediate representation for compiler passes or backends | AST, Backend |
| Backend | Component generating output for a target | IR, Artifact |
| Project | Development/build unit with manifest and source | Workspace, Module |
| Workspace | Working scope containing one or more projects/modules | Project, Repository |
| Module | Structural unit with declarations and an interface | Import, Package |
| Package | Distribution unit with version and dependency metadata | Module, Registry |
| Manifest | File describing project/package metadata and configuration | Lockfile, Project |
| Lockfile | File recording the exact resolved dependency graph | Dependency, Manifest |
| Target | Platform or output format toward which the compiler aims | Backend, Artifact |
| Artifact | Storable or distributable output produced by build/compile | Release, Target |
| Runtime | Component executing DSL programs or providing host services | Evaluation, Host Function |
| Extension | Component adding capabilities via published extension points | Plugin, Capability |
| Plugin | Extension package loaded into a host under an API contract | Extension API, Registry |
| Capability | Specific permission or power granted to a component | Authorization, Sandbox |
| Provider | Component providing an API or event | Consumer, Contract |
| Consumer | Component using an interface provided by a provider | Provider, Contract |
| Contract | Agreement on structure and behavior at a boundary | Schema, Compatibility |
| Environment | Resource, configuration, and policy context at runtime | Deployment, Target |
| Deployment | Process delivering artifacts or configuration to an environment | Release, Rollback |
| Diagnostic | Structured notification of an error, warning, or info | Error, Source Range |
| Resource Limit | Constraint on resources a task is allowed to consume | Quota, Timeout |
| Sandbox | Isolated environment limiting permissions and resources | Capability, Isolation |

This is a starter glossary, not a complete dictionary for every DSL. Each project needs to tailor definitions to its actual grammar, APIs, and domain.

## 25. Detailed entry examples

A complete entry can be formatted as follows:

### Parser

**Preferred term:** Parser

**Vietnamese:** Bộ phân tích cú pháp

**Context:** Compiler / Language implementation

**Definition:** Component that receives tokens from the lexer and applies the grammar to construct a parse tree or AST. The parser is responsible for determining syntactic structure of the source; whether names exist or data types match typically belongs to semantic analysis.

**Synonyms:** Syntax parser (descriptive), parser component.

**Related terms:** Lexer, Token, Grammar, Parse Tree, AST, Semantic Analysis.

**Example:**

~~~text
let replicas = 3
~~~

The parser recognizes this as a variable declaration with identifier replicas and integer literal 3.

**Do not confuse with:** Compiler. A parser is a phase or component of a compiler, not the entire compiler pipeline.

### Artifact

**Preferred term:** Artifact

**Vietnamese:** Tạo phẩm build / artifact

**Context:** Build and release

**Definition:** Output produced from source, configuration, and dependencies by a build, compile, or packaging process that can be stored, distributed, or deployed.

**Related terms:** Build, Package, Release, Deployment, Provenance.

**Example:** JAR, WebAssembly module, container image, or generated manifest bundle.

**Do not confuse with:** Log or temporary file. These files may appear during a build but are not necessarily release artifacts.

## 26. Template for adding new entries

A Markdown template can be used:

~~~markdown
### Term name

- **Preferred term:**
- **Definition:**
- **Context:**
- **Synonyms:**
- **Acronym:**
- **Example:**
- **Related terms:**
- **Do not confuse with:**
- **Status:**
- **Owner:**
- **Introduced in:**
- **References:**
~~~

Or a YAML template with a schema for tooling to read. Whichever format is chosen, avoid fields without clear semantics or used inconsistently across entries.

## 27. Common mistakes when writing a glossary

| Mistake | Consequence | How to handle |
|---|---|---|
| Circular definition | Reader learns nothing new | Start with concept class and distinguishing point |
| Using one word for multiple meanings | Docs and APIs become ambiguous | Specify context or pick a concrete name |
| No preferred term | Team keeps using multiple variants | Choose canonical name and record synonyms |
| Inconsistent term translation | Bilingual docs hard to align | Use a reviewed terminology mapping |
| Putting every identifier in the glossary | List too long, hard to search | Select valuable public/domain terms |
| No examples | Definitions hard to apply | Add source/API/workflow examples |
| Confusing glossary with tutorial | Entries too long and hard to look up | Keep definitions short, link to guides |
| Omitting context | Polysemous words misunderstood | Record domain or component |
| Not marking deprecated terms | Users keep using old names | Attach status and replacement |
| No owner | Conflicting entries go unresolved | Assign domain/API owner |
| Updating one doc but forgetting others | Terminology drift | Integrate glossary lint and doc reviews |
| No versioning | Old meanings silently altered | Record introduced/deprecated versions |
| Unchecked related links | Broken navigation | Validate cross-references in CI |
| Non-runnable examples | Readers learn incorrect usage | Test examples against matching tool version |
| Unexplained acronyms | Hard for newcomers | Include full form and definition |

## 28. Practice workflow: creating a glossary for a DSL project

A practice exercise can be carried out step by step:

1. **Choose scope:** determine whether the glossary covers the language, compiler, project lifecycle, APIs, or entire platform.
2. **Identify audience:** developers, DSL writers, plugin authors, operators, and learners.
3. **Collect candidates:** gather terms from grammar, source, API docs, manifests, and domain experts.
4. **Categorize:** language, compiler, project, runtime, API/data, and security.
5. **Standardize:** pick preferred terms, spelling, capitalization, and translations.
6. **Write definitions:** keep descriptions concise, semantically accurate, and highlight distinctions.
7. **Add examples:** use realistic source, API, or workflow examples.
8. **Link:** add synonyms, related terms, and detailed docs.
9. **Review:** confirm with domain experts and API owners.
10. **Publish:** place glossary in docs with navigation and search.
11. **Validate:** run duplicate checks, link checks, and terminology lint.
12. **Maintain:** update when grammar, APIs, or domain models change.

### 28.1. Deliverables

Practice deliverables may include:

- A glossary index page.
- Entries grouped by domain.
- Naming rules and preferred terminology.
- An acronym list.
- A template for adding entries.
- Owners and review statuses.
- CI checks for duplicates/links/format.

### 28.2. Review session

In a review session, pick easily confused pairs like Project/Workspace, Module/Package, and Target/Environment. Ask participants to explain them using a source or workflow example. If answers diverge, the definitions need clarification.

### 28.3. Adoption

Link the glossary in README, contribution guides, and API references. Remind contributors to update the glossary when adding public concepts or renaming APIs.

## 29. Integrating the glossary into the development workflow

The glossary needs to stay updated alongside product changes.

### 29.1. Pull request template

Add a question: does this change add or rename public terminology? If yes, require updating the glossary.

### 29.2. Documentation review

Reviewers check whether new wording matches preferred terms.

### 29.3. API design review

When adding types, fields, or commands, consult the glossary to avoid creating synonyms or naming conflicts.

### 29.4. Release process

Releases with breaking terminology changes need migration notes or deprecation entries.

### 29.5. Onboarding

Use the glossary as a reference during onboarding, without requiring newcomers to memorize everything before practicing.

### 29.6. Search analytics

Track terms users search for with no results to add aliases or entries.

## 30. Criteria for a good glossary

A good glossary helps readers understand a concept accurately in the right context and locate related documentation. It has preferred terms, clear definitions, examples, synonyms, owners, and an update process. It is maintained as part of the product rather than created once and forgotten.

Key questions:

- Are glossary scope and audience clear?
- Were terms selected from source, docs, and domain usage?
- Does every entry have a non-circular definition and context?
- Are preferred terms and synonyms distinguished?
- Are easily confused concept pairs explained separately?
- Are spelling, capitalization, and translations consistent?
- Do examples reflect real DSL semantics?
- Are related terms and cross-references valid?
- Do entries have status, owner, and version where needed?
- Is the glossary integrated into API docs, IDE, and onboarding?
- Does CI check for duplicates, broken links, and terminology drift?
- Do deprecation and rename workflows preserve history?

Writing a glossary is part of knowledge design and governance in a DSL project. When concepts are precisely defined, names are standardized, and relationships are linked, the team shares a common vocabulary for designing APIs, writing docs, reviewing code, and discussing the domain. A glossary maintained alongside source and releases continues to provide value as the language, toolchain, and user community grow.
