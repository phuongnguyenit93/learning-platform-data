# Copyright, Software Licenses, and Responsibility When Reusing Code

A developer finds an algorithm library on GitHub. Its source code is public, ready to download and run immediately. Can the developer copy that code into a company product, modify it, package it, and sell it to customers? **No conclusion can be drawn solely from the fact that the code is public.** One must know who holds rights to the code, what actions the owner permits, what the license conditions are, and how the software will be used or distributed.

In software development, **reuse** saves time and avoids rewriting existing components. Yet responsible reuse requires understanding **copyright**, **licenses**, **compatibility between components**, **asset provenance**, **software security**, and **how to preserve compliance evidence**. These concerns connect directly to computational thinking, data structures, algorithms, databases, operating systems, and computer networks.

This lesson belongs to the **Professional Responsibility** chapter of Computer Science Fundamentals. Its content is educational and presents general principles; specific rights and obligations depend on applicable law, contracts, license versions, and how software is combined.

**After this lesson, you will be able to:**

- Distinguish copyright, ownership, usage licenses, and related rights.
- Understand the practical meaning of permissive, copyleft, proprietary licenses, and the absence of a license.
- Identify common obligations when copying, modifying, distributing, or providing networked services.
- Assess risks from direct and transitive dependencies, copied snippets, documentation, images, and datasets.
- Establish workflows to check provenance, licenses, security, and maintain audit records.

## 1. What Does Copyright Protect in Software?

### 1.1. Protected Source Code Does Not Mean Unusable

In many legal systems, source code and the specific expression of a computer program are protected under copyright. Copyright generally arises when a work is created and meets protection requirements, regardless of whether the author placed a copyright notice in every file. Details on ownership, registration, exceptions, and protection duration vary by country.

Distinguish these terms:

| Concept | Meaning | Example |
|---|---|---|
| **Author** | Person who directly creates part of a work under relevant law | Developer writing a sorting algorithm in concrete code |
| **Rights holder** | Individual or organization holding economic or related rights, possibly distinct from the author | Company owning code written under an applicable contract |
| **Copyright** | System of rights over a protected work | Rights to copy, distribute, or adapt within applicable law |
| **License** | Permission to perform specific actions under conditions | Permission to modify and distribute code if license notices are kept |
| **Contract** | Agreement that may specify additional rights and obligations between parties | Commercial licensing agreement or employment contract |

Software can be protected by copyright **and still be openly licensed**. Open-source licenses rely on the rights holder's authority to grant recipients specific rights to use, modify, and distribute under stated conditions. Thus, "copyrighted" and "open source" are not opposites.

### 1.2. Ideas, Algorithms, and Expression

Consider the requirement: "Find the shortest path in a graph with non-negative weights." The problem idea and the principles of Dijkstra's algorithm differ from the **concrete source code** written by an individual, how documentation is structured, and other creative expression.

Typically, copyright protects **expression**, not a monopoly on mathematical ideas or algorithmic principles. However, implementing an idea can still raise other issues, such as **patents**, trade secrets, contracts, or how documentation is used. One must never infer that "an algorithm is common knowledge" means every code implementation of that algorithm can be copied verbatim.

Examples in practice:

- Writing a fresh implementation from an algorithmic description and learned knowledge carries different **expression-copying** risks than copying an authored source file.
- Renaming variables, reformatting files, or deleting copyright headers **does not eliminate** the author's rights over the copied code.
- An API, data structure, or protocol can involve varied technical and legal factors; never assume every form of re-implementation carries the same legal answer.

### 1.3. Other Rights Not to Confuse with Copyright

| Right or Obligation | Applies To | Requires Separate Check |
|---|---|---|
| **Copyright** | Source code, docs, images, and protected works | Conditions for copying, modifying, and distributing |
| **Patents** | Qualifying technical solutions under applicable law | Does the license grant patent rights; is there exploitation risk |
| **Trademarks** | Brand names, logos, identifying marks | May the brand be used for promotion or implied endorsement |
| **Trade secrets** | Non-public info protected by legal rules and confidentiality duties | Was the code disclosed or obtained with proper authority |
| **Contracts and personal data** | Commitments to customers, vendors, users | Are there restrictions on processing or transferring data |

An open-source license typically **does not** grant arbitrary rights to use a project's trademarks; a software license also **does not** automatically legalize feeding personal data into a system. Professional responsibility begins with accurately identifying the asset and rights under review.

## 2. Source-Available, Open Source, and Unlicensed Code

Three situations are frequently confused:

1. **Source-available code:** anyone can view the code. Copying, modifying, and distributing rights still depend on the license or legal rules.
2. **Open-source software:** carries a license meeting open-source criteria, allowing use, study, modification, and distribution under corresponding terms. A license restricting use to "non-commercial only" is generally not an open-source license under the Open Source Initiative definition.
3. **No license found:** does not automatically mean *public domain*, nor does it mean free to copy. One must seek further rights info, ask the owner, or choose another resource with clear rights.

For example, a repository has a **Download ZIP** button and a `README.md` explaining how to run the app. Those two facts prove users can access the code—they **do not** substitute for a licensing text. Likewise, `"license": "MIT"` in metadata is a key clue, yet rigorous verification still compares it against the `LICENSE` file, specific source files, bundled libraries, and the exact version used.

**Public domain** refers to works not subject to, or no longer subject to, certain exclusive rights under applicable law. `CC0-1.0` is a legal tool designed to waive rights to the maximum extent permitted and provide a fallback license where full waiver is ineffective. One should not equate CC0 with resolving all other rights (such as trademarks, privacy, or patents).

## 3. Common Software License Categories

Licenses are commonly grouped by conditions governing rights when software is modified, combined, and distributed. Always read the **exact text and version**, because similarly named licenses can impose different terms.

### 3.1. Permissive: Broad Permission, Not Unconditional

Permissive licenses generally allow use, modification, and distribution across many models, including commercial or closed-source software. In return, distributors still face obligations such as **preserving copyright and license notices**, depending on the specific text.

| Representative License | Typical Usage Rights | Obligations / Points to Watch |
|---|---|---|
| **MIT** (`MIT`) | Use, copy, modify, merge, publish, distribute, sublicense, sell copies under license terms | Keep copyright notice and permission notice in all copies or substantial portions |
| **BSD 3-Clause** (`BSD-3-Clause`) | Broad permissions similar to permissive family | Keep required notices; do not use rights holder/contributor names to endorse or promote without permission |
| **Apache License 2.0** (`Apache-2.0`) | Broad permissions plus explicit patent grant from contributors within text scope | Keep license and notices; mark modified files as required; include `NOTICE` file contents when present and distributed under applicable terms |

**Example:** an application using an `MIT` library can remain closed-source software. Yet compiling the library into the app and selling the product **does not remove** the obligation to retain appropriate copyright and license notices upon distribution.

One should not claim "MIT has nothing to do with patents"; the MIT text simply differs from Apache-2.0 in how it explicitly addresses patent grants. For products facing significant patent risk, evaluate against the exact license text and applicable law.

### 3.2. Copyleft: Certain Rights Paired with Reciprocal Sharing Conditions

Copyleft permits use and modification while placing conditions on **distributing software or modifications covered by the license**. Its usual goal is ensuring downstream recipients retain equivalent rights over the covered code.

| License | Notable Scope of Conditions | Key Distinctions |
|---|---|---|
| **MPL 2.0** (`MPL-2.0`) | Copyleft operates primarily at the **file level** for covered code | When distributing combined software, assess source-disclosure duties for covered files alongside rights for other files |
| **LGPL 3.0** (`LGPL-3.0-only` or `LGPL-3.0-or-later`) | Copyleft terms focused on libraries, library edits, and linking/combining methods | Certain proprietary combinations are permitted when conditions are met, including requirements for modifying or relinking the library where applicable |
| **GPL 3.0** (`GPL-3.0-only` or `GPL-3.0-or-later`) | Strong copyleft when distributing a combined work covered by GPL | Duties to provide corresponding source code and license under GPL may trigger when *conveying* GPL-covered software |
| **AGPL 3.0** (`AGPL-3.0-only` or `AGPL-3.0-or-later`) | Similar strong copyleft, plus a critical requirement for **modified AGPL versions** interacted with remotely over a network | Look beyond shipping installers; inspect network-interaction terms and the scope of covered works |

The claim "using one line of GPL forces the entire company to open-source all its code" is **inaccurate**. Obligations depend on whether code is copied or combined into a covered work, distribution form, license version, exceptions, and concrete legal factors. Conversely, merely asserting "we only call it via API" or "we only dynamically link" also **does not prove** copyleft obligations vanish. One must inspect actual architecture, license text, and delivery model.

### 3.3. Proprietary Software, Dual Licensing, and Exceptions

**Proprietary licenses** typically regulate user seats, installation hosts, duration, features, distribution channels, or modification rights. Terms may permit certain free uses without making the software open source.

**Dual licensing** lets recipients choose between two licenses when the rights holder genuinely offers that choice. A project may offer GPL alongside a separate commercial license; to use it under commercial terms, one must hold the corresponding rights or agreement.

A **license exception** alters default duties for specific scenarios, such as a linking exception or the *Classpath exception*. One cannot infer obligations from a bare "GPL" label while ignoring the exact version, `-only`/`-or-later` suffixes, exceptions, and per-file license differences.

### 3.4. Documentation, Images, Fonts, and Data Have Separate Licenses

A single repository may contain code under MIT, images under Creative Commons, fonts under `OFL-1.1`, datasets under separate agreements, and protected brand names.

**Creative Commons** licenses are typically intended for prose, photos, and other creative works; Creative Commons advises against using general CC licenses such as CC BY or CC BY-SA for **software**, as they were not designed for software-specific concerns. For source code, prefer dedicated software licenses.

Datasets also require verifying **collection and usage rights**, personal data, contractual restrictions, label provenance, and rights over embedded items. Downloading a dataset from the Internet does not automatically authorize using it to train a commercial product.

## 4. When Do License Obligations Trigger?

Understanding obligations requires distinguishing the **actual activities** the development team will perform.

| Activity | Example | Questions to Check |
|---|---|---|
| **Viewing or evaluating code** | Reading a repository to understand an algorithm | Access terms and lawful source; viewing code does not grant copying rights for reuse |
| **Internal use** | Running a library on dev machines or internal servers | Usage rights and terms may still apply; source-disclosure triggers in several licenses attach to distribution |
| **Modifying code** | Editing a function inside a library | Does the owner permit changes; must edited files carry notices; do licensing duties apply on distribution |
| **Distributing software** | Shipping desktop apps, devices, libraries, or container images to customers | Notices, license texts, corresponding source, recipient rights, and downstream distribution per license |
| **Providing networked services** | Running a backend server for remote user interaction | Distinguish internal execution from distribution; watch AGPL network-interaction clauses when applicable |
| **Serving code to browsers** | Sending JavaScript bundles from servers to user devices | Code is actually transmitted to recipients; evaluate distribution obligations accordingly |
| **Shipping SDKs / API clients** | Publishing packages for partner integration | Inspect licenses of the SDK and bundled components |

Key takeaways:

- **Selling software for money** does not contradict open source; many open licenses allow commercial activity.
- "Merely running GPL software on a server while users call an API" can differ from shipping GPL binaries to users. For AGPL, however, network-interaction clauses on modified versions cannot be ignored.
- Shipping a Docker image containing third-party components **to customers** is not the same as running containers purely on your own infrastructure. Images may bundle code and packages requiring review.
- For GPL/LGPL/AGPL software, obligations do not hinge solely on a "static vs. dynamic" boundary, but can depend on combined works, recipient rights, exceptions, and applicable law.

**Rule of thumb:** determine precisely *who receives what, in what form, at what time, and with what downstream rights*. Only then evaluate obligations. Never draw legal conclusions from a license name alone or an oversimplified architecture diagram.

## 5. Understanding License Compatibility

Programs are rarely built from a single library. They mix team-authored code, open-source libraries, code generators, runtimes, OS packages, and external assets.

**License compatibility** means being able to satisfy all applicable terms simultaneously for the chosen combination and distribution model. Compatibility **does not mean** every component must switch to the exact same license.

### 5.1. Scenarios for Reasoning

| Combination / Activity | Initial Assessment |
|---|---|
| Closed-source app bundling and distributing an MIT library | Usually feasible if MIT terms are met, including appropriate notices |
| GPL project incorporating MIT code | Usually compatible under matching terms; MIT notices and permissions must remain intact |
| Proprietary product integrating GPL code and distributing it | Risk of conflict if combining creates a GPL-governed work; check exceptions, alternatives, or commercial licenses |
| App using an LGPL library | Compatible combinations may exist, provided library-specific conditions and modification/replacement requirements are satisfied where applicable |
| Service running modified AGPL code for remote user interaction | Evaluate duties to offer source code of the modified version under AGPL terms |
| CC BY image displayed inside an app | Comply with attribution and image-specific terms; the app's code license does not override image terms |
| Library with no license info whatsoever | Insufficient basis to assume reuse rights in a product |

These rows are **analytical starting points**, not substitutes for reading actual license texts and concrete integration mechanics.

### 5.2. Distinguishing "Code I Wrote" from "Code I Have Rights to Distribute"

Suppose a team writes `app.py` themselves but copies `helper.py` from an unclear source. The team may hold rights to their original parts, yet that does not resolve distribution rights for the copied code.

Likewise, **modifying source code** does not turn the reused portion into the modifier's exclusive property. Rights to edits and underlying code may belong to different parties depending on the license and law.

**Project licensing** also depends on contributor rights. When outside contributors participate, mechanisms are needed to verify they have authority to contribute code and that the project can distribute it under its published license. Some projects use Contributor License Agreements (`CLA`) or Developer Certificate of Origin (`DCO`); these serve distinct purposes and legal effects, and neither replaces reading licenses.

## 6. Reusing Dependencies: The Dependency Tree Is a Responsibility Problem

A web app might declare only three direct packages while the package manager pulls in dozens or hundreds of **transitive dependencies**.

~~~mermaid
flowchart TD
    A[Order Application] --> B[UI Library]
    A --> C[Data Processing Library]
    B --> D[Icon Library]
    B --> E[Formatting Library]
    C --> E
    C --> F[File Reader Library]
~~~

Checking only `B` and `C` misses `D`, `E`, and `F`. Shared packages can enter through multiple branches. Rights and risk checks must examine the **actual dependency graph of the build or release artifact**.

### 6.1. Traversing the Dependency Graph

Each library or package version can be modeled as a vertex, with "depends on" as directed edges. DFS or BFS collects all reachable packages from the root application.

Simple Python example using purely **synthetic** data:

~~~python
dependencies = {
    "app": ["ui", "data"],
    "ui": ["icons", "format"],
    "data": ["format", "file-reader"],
    "icons": [],
    "format": [],
    "file-reader": [],
}

def reachable_packages(root, graph):
    stack = [root]
    visited = set()

    while stack:
        package = stack.pop()
        if package in visited:
            continue
        visited.add(package)
        stack.extend(graph.get(package, []))

    return sorted(visited - {root})

print(reachable_packages("app", dependencies))
# ['data', 'file-reader', 'format', 'icons', 'ui']
~~~

With adjacency lists, visiting each vertex and edge once typically runs in **`O(V + E)`** time, where `V` is the number of packages and `E` is the number of dependency edges. `visited` prevents duplicate processing and infinite loops if cycles exist.

**Limitations of the example:** a list of names does not capture exact versions, bundled contents, per-file licenses, or distribution rules. Package managers resolve versions by OS, architecture, lockfiles, feature flags, and timing. Results must reflect **packages actually present in the concrete build**, not merely a theoretical list.

### 6.2. Information to Track for Each Component

A software component inventory typically records:

| Field | Why Needed |
|---|---|
| Name and **exact version** | Terms and code can change across versions |
| Download source, repository, and integrity checksum | Verifies which artifact actually entered the product |
| License or **multiple licenses** at component/file level | A package may embed code and assets under different licenses |
| Direct vs. transitive status | Traces dependency paths introducing the component |
| Build-time, server runtime, or shipped to client | Obligations depend on usage and distribution mode |
| `LICENSE`, `NOTICE`, and copyright files | Preserves evidence and constructs required notice bundles |
| Owner and approval decision | Enables accountability when questions or updates arise |
| Associated app/release versions | Tracks which releases are affected by an obligation |

A **Software Bill of Materials (SBOM)** inventories software components. Formats like **SPDX** and **CycloneDX** standardize tool and organizational exchange. Still, **an SBOM does not by itself prove compliance**: license metadata may be incomplete or wrong, pasted snippets bypass package managers, and single packages can carry mixed file-level licenses.

### 6.3. Identifying Licenses with SPDX

SPDX provides standardized identifiers to prevent confusion among similar names. Examples:

~~~text
MIT
Apache-2.0
BSD-3-Clause
MPL-2.0
GPL-3.0-only
GPL-3.0-or-later
AGPL-3.0-only
LGPL-3.0-only
~~~

`GPL-3.0-only` and `GPL-3.0-or-later` are **not identical**: `or-later` expresses permission to choose later versions under license terms, whereas `only` restricts to the specified version.

Illustrative source file header:

~~~python
# SPDX-FileCopyrightText: 2026 Example Team
# SPDX-License-Identifier: MIT

def normalize_score(value, maximum):
    if maximum <= 0:
        raise ValueError("maximum must be positive")
    return value / maximum
~~~

A header inside a **team-authored file with licensing authority** helps automated scanners detect terms. Never slap `SPDX-License-Identifier: MIT` onto third-party code to "relicense" it. Headers also do not replace full license texts, notices, or other license-mandated obligations.

## 7. Safe Reuse Workflow in Projects

An effective workflow runs **before merging to main or publishing a product**, and continues throughout maintenance.

### Step 1 — Clarify Need and Provenance

Document needed functionality, release source, author or maintainer, version, and intended use. Verify whether downloads originate from official or trusted sources. Do not copy code merely because it appeared in an online answer.

### Step 2 — Verify Usage Rights

Read `LICENSE`, `COPYING`, `NOTICE`, metadata, and licensing guides; verify whether terms cover source files, images, generated code, and bundled assets. For ambiguous, conflicting, missing licenses, or restrictive agreements, seek clarification from rights holders or legal owners before distributing.

### Step 3 — Assess Integration and Delivery Mode

Ask concrete questions: will code live in a desktop app, SDK, library, firmware, browser bundle, Docker image, or backend? Who has access? Will the team modify original code? Do copyleft or network clauses apply? Can an alternative library or commercial license be used if needed?

### Step 4 — Fulfill Required Notices and Source Duties

Preserve copyright notices, license texts, attribution, `NOTICE` files, or corresponding source code **whenever the specific license requires**. Do not collapse everything under a single umbrella license: preserve each component's exact rights.

Partial `THIRD-PARTY-NOTICES.md` example illustrating structure only:

~~~markdown
# Third-party notices

## example-format (hypothetical name)
- Version: 2.4.0 (hypothetical)
- Source: verified project release repository
- License: MIT (hypothetical; verify against original)
- Copyright notice: preserved verbatim from upstream package
- Full license text: included in appropriate release artifact/documentation
~~~

**Do not** paraphrase copyright lines or license clauses instead of retaining the exact text provided by the rights holder. A summary table **is insufficient** when a license requires shipping full license texts, corresponding source, or specific source-access mechanisms.

### Step 5 — Embed Checks into Engineering Pipelines

A workflow can be structured as:

~~~mermaid
flowchart TD
    A[Propose library or asset] --> B[Verify provenance and version]
    B --> C{Rights and license clear?}
    C -->|No| D[Ask owner, replace, or pause]
    C -->|Yes| E[Analyze usage, delivery, and compatibility]
    E --> F{Can terms be met?}
    F -->|No| D
    F -->|Yes| G[Check security, quality, and data]
    G --> H[Record SBOM, notices, and decision]
    H --> I[Integrate and test]
    I --> J[Verify final release artifact]
    J --> K[Monitor updates and rights changes]
~~~

Automate straightforward checks in CI, such as flagging missing license metadata, license changes across upgrades, newly added dependencies, or known security vulnerabilities. **Automated scanners are supporting signals**; complex cases still require human review of actual license texts and practical fit.

## 8. Common Professional Scenarios

### 8.1. Copying Snippets from Online Forums

Someone spots a snippet solving a bug and wants to paste it into an internal library. Snippets can be copyrighted works, and site terms apply differently depending on platform, content type, posting date, and usage context.

Verify **provenance, license, and usage rights**, especially for longer or creative code blocks. Adding a forum link gives credit, yet **attribution does not replace a license**. One can re-implement the solution from technical understanding and requirements, or rely on clearly licensed resources.

### 8.2. Forking a Repository and Removing Copyright Headers

A team forks a permissive library, optimizes performance, and strips original headers thinking "we rewrote most of it." Doing so can violate notice-preservation terms of the original license. The right approach is keeping existing rights holders' notices, documenting modifications, and providing whatever information the license mandates on release. To relicense the whole library, rights across every included file must be verified.

### 8.3. Using a GPL Library in a Commercial Product

It is false to claim "GPL bans selling software": GPL allows commercial distribution under its terms. The real issue is **whether the combined product is distributed in a way that satisfies GPL duties**. If the goal is keeping code closed inside a combined product whose distribution falls under GPL, the team must analyze integration boundaries, applicable exceptions, feasibility of providing source, and options to buy a commercial license or swap libraries.

### 8.4. SaaS Service Running Modified AGPL Code

A team modifies AGPL software and hosts it on servers for remote customer interaction. AGPL contains provisions concerning offering corresponding source code of the modified version to remote network users, subject to applicable terms. Teams must read the exact version and prepare compliant source-delivery mechanisms when duties trigger. Simply not shipping an installer **is not enough** to sidestep the issue.

### 8.5. Using Images, Fonts, and Datasets from the Same Repo

A UI repository has `LICENSE: MIT` at the root, yet fonts carry a separate license and sample datasets come from external sources. Teams must verify the **scope of coverage** for each text. A root license file does not automatically cover images, documentation, test fixtures, or bundled data. Privacy and data-processing rules also apply if personal information is present.

### 8.6. Using AI-Generated Code

AI-suggested code still requires **appropriate functional testing, security review, rights verification, and provenance checks**. Never assume every generated snippet is unique or free of similarity to copyrighted code. If output appears to copy a library verbatim or retains third-party headers, verify origin and terms before shipping. Furthermore, do not paste proprietary code or personal data into external AI tools without authorization under relevant policies and contracts.

## 9. Responsibility Beyond "License Compliance"

A project can be fully license-compliant yet still cause harm through outdated libraries, vulnerabilities, privacy violations, or opaque behavior.

| Responsibility | Question to Answer | Technical Action |
|---|---|---|
| **Legality and provenance** | Do we have rights to use and distribute components? | Record license, source, version, contributor rights |
| **Security safety** | Does the library carry CVEs, malware, or supply-chain risks? | Verify signatures/hashes, vulnerability alerts, patching, and tests |
| **Quality** | Does code handle edge cases, network faults, concurrency? | Testing, complexity review, observability, and error handling |
| **Privacy** | Is data collected, shared, and stored under proper authority? | Data minimization, access controls, retention, and deletion |
| **Transparency** | Do recipients know their rights, limits, and reused parts? | Notices, docs, SBOM, source-access instructions where needed |
| **Maintainability** | Is there a plan if a package becomes unmaintained, changes license, or breaks APIs? | Pin versions, watch releases, identify alternatives |
| **Respect for contributors** | Are attribution and creator terms honored? | Never strip required notices; credit contributions appropriately |

A valid license **does not prove code is secure**, and a clean security scan **does not prove license compliance**. Both checks must run independently and feed into overall engineering decisions.

## 10. Connecting to Computer Science Foundations

Reuse looks legal and ethical on the surface, yet daily execution rests on foundational computer science concepts.

| Foundation | Practical Connection |
|---|---|
| **Computational thinking** | Decomposing reuse into components, rights, actions, conditions, and verifiable outputs |
| **Logic** | Formalizing "if distributing a covered work, fulfill corresponding obligations"; avoiding invalid converse inferences |
| **Data structures and graphs** | Modeling dependency graphs, running DFS/BFS to find all reachable libraries |
| **Algorithms and complexity** | Inventorying packages, finding replacements, and updating large dependency trees efficiently |
| **Information representation** | License metadata, SPDX expressions, version hashes, signatures, and SBOM schemas |
| **Databases** | Storing rights, provenance, versions, approvals, release dates, and audit trails |
| **Operating systems** | OS packages, shared libraries, firmware, binaries, and runtimes can also be third-party assets |
| **Networks and software architecture** | Distinguishing client/SDK distribution from server execution; tracking browser JS delivery, container images, and SaaS interactions |

Crucially, **architecture shapes obligations**. Software making API calls to an external service differs structurally from compiling an entire library into a binary. Even so, never rely on cosmetic tricks—like renaming modules or shuffling transport layers—to claim obligations vanish; evaluate actual structure and applicable legal scope.

A strong dependency management system answers: "Which components ship in release `1.8.0`?", "Through which dependency branch did this library enter?", "Did the license change on upgrade?", and "If this package is yanked or vulnerable, which apps are affected?" That is how graph theory, database queries, and version control directly support professional responsibility.

## 11. Practice Exercise: Choosing Libraries for an Application

A team prepares to release a classroom management application. It includes a **backend** running on servers, a **JavaScript frontend** sent to browsers, and a **desktop** build distributed to schools. The team evaluates these assets (all names hypothetical):

| Component | Collected Info | Planned Use | Action Plan |
|---|---|---|---|
| `calendar-utils` | MIT; has LICENSE file | Bundled in desktop app | Verify and preserve copyright/license notices |
| `report-engine` | Apache-2.0; has LICENSE and NOTICE | Generates reports on server, possibly bundled in desktop | Check requirements for license, NOTICE, and edit notices across release scopes |
| `legacy-parser` | GPL-3.0-only | Linked directly into closed-source desktop app | Assess combined-work scope and distribution duties; consider alternatives or valid license |
| `attendance-api` | AGPL-3.0-only; team plans edits | Hosted service with remote network users | Inspect AGPL terms for modified code and source-offer obligations if triggered |
| `classroom-icons` | CC BY 4.0 | Rendered on frontend | Preserve attribution, license link, and modification notes per terms |
| `sample-students.csv` | Unclear owner and usage rights | Demo dataset | Exclude from release; verify rights and personal data or replace with synthetic data |

The team can record a **decision log** such as:

~~~text
Component: calendar-utils (hypothetical name)
Version: 1.2.3 (hypothetical)
Source: verified official URL/commit/tag
Scope: desktop distribution
Verified license: MIT
Applicable terms: retain copyright and license notice
Required release artifact: matching license text in release bundle
Other risks: monitor security advisories and runtime compatibility
Approver: authorized review owner
Approval date: YYYY-MM-DD
Evidence: location of LICENSE file for exact version
~~~

This record is neither a contract nor a replacement for the original license. It documents **what was checked** and **where to re-verify** when versions or delivery channels change.

Before releasing the desktop build, the team must inspect the final binary/container to verify which components are actually present. Before shipping the frontend, inspect the JavaScript bundle, images, and fonts sent to user devices. Before modifying an AGPL service, review obligations matching networked usage. These checks make professional responsibility a verifiable step of engineering pipelines.

## 12. Misconceptions to Discard

| Misconception | Why Wrong or Incomplete |
|---|---|
| "If I can view the code, I can sell it." | Access rights do not grant copying or distribution rights |
| "No copyright notice means no copyright." | Protection generally does not depend on a notice line |
| "Open source forbids making money." | Many open licenses allow selling, consulting, and commercial distribution |
| "MIT means I don't need to keep any notices." | MIT requires retaining copyright and permission notices |
| "Using GPL forces all company code public." | Obligations depend on work scope, distribution, and specific terms |
| "Running in the cloud removes all copyleft duties." | AGPL includes provisions tied to remote network interaction |
| "Renaming variables and comments clears original copyright." | Superficial edits do not create rights over copied code |
| "A root LICENSE file covers every image and dataset in the repo." | Bundled assets may carry separate rights or terms |
| "Package manager saying MIT is sufficient proof." | Metadata can be wrong/incomplete; verify version, text, and bundled contents |
| "License scanning passed, so the software is safe." | Security, privacy, and quality require separate verification |

## 13. Checklist Before Reusing or Releasing

Before incorporating third-party assets into a product, answer every item:

1. **Provenance:** Who created or has authority to distribute it? Are source URL, version, checksum, and asset scope verified?
2. **Rights:** Does a valid license exist for the exact files and permit the intended use? Are there dual licenses, exceptions, or special terms?
3. **Integration:** Will the software run internally, link into binaries, ship as browser JS, release as an SDK, ship inside containers, or serve over a network?
4. **Obligations:** Must copyright notices, license/`NOTICE` files, modification marks, corresponding source, relinking capability, or network source offers be provided?
5. **Dependencies:** Have transitive dependencies, embedded files, images, fonts, datasets, and code generators been inventoried?
6. **Quality and safety:** Were functional tests, vulnerability scans, privacy reviews, and download-source integrity checks performed?
7. **Evidence:** Are decisions, exact-version license texts, owners, SBOMs, and release notices archived?
8. **Monitoring:** Who owns tracking upgrades, license changes, or rights-holder inquiries?

**Conclusion:** Software reuse is both an engineering activity and a professional judgment. **Copyright** defines rights to respect; **licenses** specify which actions owners permit under what conditions; **responsible reuse** demands checking provenance, obligations, compatibility, security, and transparency throughout the product lifecycle. Mastering logic, dependency graphs, review workflows, and traceability turns respect for others' work into concrete, verifiable engineering steps.
