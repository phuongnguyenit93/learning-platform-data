# Reading the Version-Accurate API Instead of Assuming All Evaluators Are Alike

## 1. Why Must You Start from the Version You Are Running?

A developer wants to evaluate answers from a Spring AI application using `RelevancyEvaluator` and `FactCheckingEvaluator`. They find an example online, copy the snippet, and hit a compilation error:

```text
required: List<Document>
found:    List<Content>
```

Once they fix the data type, they run into another error calling the `FactCheckingEvaluator` constructor. Finally the application runs, yet the dashboard claims every answer failed because `getScore()` returns `0` on an evaluator that only supplies a boolean verdict.

These are three **distinct** problems:

1. **API signatures** may differ from older documentation examples.
2. **Instantiation patterns and behavior** change across implementations and releases.
3. **Output semantics** are not defined uniformly for every evaluator just because they implement the same interface.

This lesson belongs to the **Evaluator API** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The overall module focuses on evaluating Spring AI application quality with datasets, relevance, fact checking, and RAG or tool-calling tests; while using metrics, traces, tokens, cost, and latency to locate the cause of quality degradation across prompt, model, and pipeline versions.

**Goal after this lesson:** know how to identify the exact Spring AI version running, locate matching Javadoc and source code, verify each evaluator's signatures, separate API contracts from implementation details, pick compilable examples, and design regression tests when upgrading libraries.

> **Scope:** examples in this lesson use Spring AI 2.1.0 as an illustrative baseline. Do not infer from this that every 1.x, 2.0.x, 2.1.x, or snapshot release shares identical signatures. When applying this, always verify against your project's actual resolved artifacts.

## 2. Five Layers of Information to Distinguish

In the Spring AI ecosystem, a class name can appear in many places, yet those sources do not carry the same level of authority for your project's code.

| Information Source | Question It Answers | Limitation |
|---|---|---|
| **Resolved dependency** | Which JAR does the application compile/run against? | Must inspect transitive versions too, not only direct declarations |
| **Versioned Javadoc** | What are the public classes, constructors, methods, parameter types, and visibility? | Usually does not fully document parsers, rubrics, retries, or score semantics |
| **Source code by release tag/commit** | How does the implementation actually compute pass/score and call the judge? | Never use `main` branch code to draw conclusions about an older release JAR |
| **Branch reference documentation** | What problem does the feature solve and what is the recommended usage? | May contain outdated snippets, missing imports, or lag behind Javadoc |
| **Release notes / migration guide** | What changed during an upgrade and what must be updated? | Does not replace runtime verification and running tests |

Priority order when resolving a **compilation** error:

```text
1. Resolved artifact version
2. Javadoc / class bytecode matching that artifact
3. Source code for the exact release tag
4. Migration guide and reference docs for that same branch
5. Articles, examples, or snippets found elsewhere
```

When investigating **pass/score semantics**, also inspect the implementation and tests of that exact release, because the interface specifies only data types.

### 2.1. "current", "latest", "main", and "snapshot" Are Not Fixed Version Numbers

- `/docs/current/api/...` can point to a different version over time. Search caches and live pages sometimes reflect different update timestamps; always **read the versioned header** on Javadoc pages.
- `/reference/...` usually represents an actively maintained documentation branch, not a code guarantee for every release.
- `/reference/2.1-SNAPSHOT/...` or snapshot Javadoc can change before an official release is cut.
- `github.com/spring-projects/spring-ai/tree/main` is active development code, not the artifact you built last week.
- Git tag `v2.1.0` is a fixed reference point for the 2.1.0 release source; tags/commits must be matched to the corresponding artifact.

On **November 20, 2026**, Spring AI announced the **2.1.0 GA** release. Its availability does not mean your project automatically switched to 2.1.0. If your BOM is still on 2.0.3 or 1.1.x, read the API for that branch.

## 3. Step 1 — Identify Which Dependencies Are Actually Used

Do not guess the version from a snippet you just found, a lesson folder name, or the Spring Boot version. Get it from your build configuration and **resolved dependency graph**.

### 3.1. Spring AI BOM in Maven

Illustrative Maven declaration for Spring AI 2.1.0:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a configuration snippet to place inside a Maven application's `pom.xml` (not a complete POM). The BOM manages a consistent set of Spring AI versions; the application still needs actual dependencies/starters for models, evaluation, and used components.

You can inspect resolved Spring AI artifacts with:

```bash
mvn dependency:tree -Dincludes=org.springframework.ai
```

Cross-check artifacts present on both the **compile classpath** and **runtime classpath**. For instance, a dependency transitively pulling `spring-ai-client-chat` from another branch can cause `NoSuchMethodError` or `NoClassDefFoundError` at runtime.

### 3.2. Spring AI BOM in Gradle

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
```

The starter name here is merely an example using OpenAI as the model provider; select the right starter/provider and dependency management matching your actual version.

Reference commands **for learners to run in their own projects**:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai-client-chat --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` instead of `./gradlew`. If compile classpath uses one version while runtime classpath contains another, inspect both. If the project uses version catalogs or dependency constraints, verify where versions enter the graph.

**Key point:** the version string in a declaration line is not always the final version after dependency resolution. If mismatched versions appear, fix dependency configuration before editing evaluator code.

### 3.3. Do Not Infer Compatibility from Spring Boot's Major Version

Spring AI 2.1.0 was released alongside Spring Boot 4.2. However, do not infer from that fact that every Spring Boot 4.2 project uses Spring AI 2.1.0 or that every 2.1-branch AI artifact is compatible with older Boot versions. Read the compatibility matrix in the release/upgrade notes and the chosen BOM.

When recording reproducible evaluation results, store at minimum:

```text
springAiBomVersion
resolvedEvaluationArtifactVersion
springBootVersion
javaVersion
generationModelId
judgeModelId
promptVersion
judgeRubricVersion
retrievalPipelineVersion
```

These fields belong to **the run or report manifest**, and do not appear automatically inside `EvaluationResponse`.

## 4. Step 2 — Check the Exact Javadoc Before Writing Code

Javadoc is where you check **public/protected signatures**, constructors, builder methods, getters, and return types.

For evaluator tasks, start with these packages:

- `org.springframework.ai.evaluation`: `Evaluator`, `EvaluationRequest`, `EvaluationResponse`.
- `org.springframework.ai.chat.evaluation`: `RelevancyEvaluator`, `FactCheckingEvaluator`.

Javadoc lookup order:

1. Open the Javadoc index for **your dependency's version**.
2. Navigate to the exact package and class.
3. Read **Constructor Summary** and **Method Summary**, noting `public`, `protected`, `static`, parameter types, and return types.
4. Check overloads, annotations like `@Nullable`, or deprecated APIs if any.
5. Read the Javadoc of nested builder classes, not just the outer class.
6. If a method does not exist in that version, do not assume the library will magically support an API from `main` or snapshots.

Example of a clearly versioned URL:

```text
https://docs.spring.io/spring-ai/docs/2.1.0/api/
```

Verify the URL path and version header when opening each page. If your version lacks easily accessible public Javadoc, inspect the exact source code by release tag or the source JAR attached to the resolved artifact.

### 4.1. Real-World Example: `List<Content>` vs. `List<Document>`

A snippet on the *Evaluation Testing* page once showed:

```java
private final List<Content> dataList;
```

Whereas the Javadoc of recent versions consulted during authoring lists the constructor:

```java
EvaluationRequest(
    String userText,
    List<Document> dataList,
    String responseContent
)
```

This is a sign that **illustrative documentation and published APIs can drift out of sync**.

If your actual dependency requires `List<Document>`, the proper call is:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

EvaluationRequest request = new EvaluationRequest(
    "Refund deadline?",
    List.of(new Document(
        "Customers may request a refund within 30 days."
    )),
    "The refund deadline is 30 days."
);
```

Do not "patch" around it using raw types, unsafe casts, or suppressing compiler warnings. Fix the types according to **the Javadoc of your resolved artifact**.

Seeing `Content` in an older article is insufficient evidence that every Spring AI version ever used `Content`. It may simply be stale documentation.

## 5. Step 3 — Read the Shared Contract, Then Read Each Implementation

All evaluators below fulfill the type contract:

```java
EvaluationResponse evaluate(EvaluationRequest request);
```

Yet implementing `Evaluator` **does not mean** the classes:

- Use the same constructors or builders.
- Read the same fields of `EvaluationRequest`.
- Use the same judge prompt and parser.
- Return scores on the same scale.
- Supply feedback or metadata with the same schema.
- Call providers with the same number of turns, timeouts, or models.
- Allow using the same quality-gate threshold.

Checklist when reading source code:

| Aspect to Inspect in Each Class | Questions While Reading |
|---|---|
| **Construction** | Created via public constructor, static factory, or builder? |
| **Input mapping** | How are `userText`, `dataList`, and `responseContent` interpreted? |
| **Prompt** | Which template placeholders exist, and can the prompt be replaced? |
| **Judge I/O** | Does it expect `YES/NO`, JSON, a numeric score, or another structure? |
| **Parser** | What counts as a valid verdict? How are null/unexpected strings handled? |
| **Response** | How are `pass`, `score`, `feedback`, and `metadata` populated? |
| **Exceptions** | Are model/parse errors thrown or converted into verdicts? |
| **Tests** | Which behaviors are locked down by that release's test suite? |

Avoid writing a generic wrapper modeled after one evaluator and forcing all other evaluators to conform to that behavior.

## 6. RelevancyEvaluator: Verify Constructors, Builders, and Parsing

`RelevancyEvaluator` checks whether an answer fits the question and context. In implementations examined around Spring AI 2.x, it builds a prompt using three parts:

```text
query   ← EvaluationRequest.userText
context ← supporting Document data
response← EvaluationRequest.responseContent
```

The default prompt instructs the judge to reply `YES` or `NO`. In the inspected source code, the reply is trimmed/stripped and compared full-string against `yes` (case-insensitive); when matching, the response carries `pass=true`, `score=1`, and otherwise `pass=false`, `score=0`.

This is **a description of one concrete implementation**, not a mandatory rule of the `Evaluator` interface. When changing releases, re-check the source/tag and test the parser.

### 6.1. Instantiation Patterns Published in Javadoc

Using the public constructor in corresponding API branches:

```java
RelevancyEvaluator evaluator = new RelevancyEvaluator(
    ChatClient.builder(judgeModel)
);
```

If you want to use the builder to configure a custom prompt, **read the Builder Javadoc for your active version**. On source branches that provide the builder, usage is:

```java
RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
    .chatClientBuilder(ChatClient.builder(judgeModel))
    .promptTemplate(relevancePrompt)
    .build();
```

The second snippet assumes `judgeModel` and `relevancePrompt` already exist with corresponding imports. It is only valid if that release's builder exposes those methods. Never guess a syntax like `new RelevancyEvaluator(..., prompt)` unless that constructor is public.

### 6.2. When Copying a Custom Prompt

If the builder permits replacing the prompt, keep the exact placeholders the evaluator passes internally when rendering. For `RelevancyEvaluator` per docs on matching branches, the placeholders are:

```text
{query}
{response}
{context}
```

If a custom prompt uses different variable names, rendering may fail or the judge may miss information. You must also preserve the output parser contract: a prompt asking for verbose JSON while the parser accepts only `YES/NO` will produce wrong verdicts.

Before deploying a custom prompt, check both the **TemplateRenderer** and how that exact release renders templates.

## 7. FactCheckingEvaluator: Do Not Assume Its Constructor Matches RelevancyEvaluator

`FactCheckingEvaluator` scores whether a claim/answer is supported by a grounding document. Semantically, it differs from relevance: a response that looks on-topic can still contradict numbers in the document.

In some older documentation, you may encounter:

```java
new FactCheckingEvaluator(ChatClient.builder(judgeModel))
```

However, the Spring AI 2.1 branch Javadoc documents a **`protected` constructor** taking `ChatClient.Builder` and a prompt parameter, while providing a static factory/builder.

Example builder API usage in that branch:

```java
FactCheckingEvaluator evaluator = FactCheckingEvaluator
    .builder(ChatClient.builder(judgeModel))
    .build();
```

And a dedicated factory method for a specialized fact-checking judge might be:

```java
FactCheckingEvaluator minicheck = FactCheckingEvaluator
    .forBespokeMinicheck(ChatClient.builder(minicheckModel));
```

Here `judgeModel` and `minicheckModel` are already configured from providers; **do not swap models arbitrarily** when a prompt/output format is tailored for a specific judge type.

**Takeaway when checking APIs:** if the constructor you want to call is not public, do not try to bypass visibility or place classes in the same package. Look for the public builder/static factory in **the exact version's Javadoc**. Do not assume every evaluator shares an identical zero-argument `builder()`: `FactCheckingEvaluator.builder(ChatClient.Builder)` and `RelevancyEvaluator.builder()` are two distinct signatures in their respective versions.

### 7.1. Same EvaluationResponse Return Type, Different Score Scales

`FactCheckingEvaluator` is used to verify whether a claim is supported by evidence. In some implementation branches, it constructs `EvaluationResponse` using the constructor without a dedicated `score` parameter. In that case `getScore()` may hold a default value, yet **it is not a comparable confidence score**.

Conversely, a `RelevancyEvaluator` with a binary parser may set score to `1` on pass and `0` on fail.

Do not write:

```java
// Unsafe across evaluators with different semantics.
boolean factuallyCorrect = factualityResult.getScore() >= 0.5f;
```

For pass-rate reporting, read `factualityResult.isPass()`. If you want a continuous `[0,1]` score, choose or build an evaluator/rubric **that explicitly documents its scale, optimization direction, and threshold**.

## 8. EvaluationResponse: Constructors, Score, and Metadata Must Be Read per Version

The Javadoc signatures of `EvaluationResponse` in the inspected branches provide two constructors:

```java
new EvaluationResponse(
    boolean pass, float score,
    String feedback, Map<String, Object> metadata
);

new EvaluationResponse(
    boolean pass,
    String feedback, Map<String, Object> metadata
);
```

These are **illustrative signatures**, not Java statements to compile directly.

| Aspect | Guaranteed by API? | Must Check Implementation/Rubric? |
|---|---|---|
| `isPass()` getter exists | Yes in inspected Javadoc | Which criterion determines pass |
| `getScore()` getter exists | Yes in inspected Javadoc | Whether score is binary, continuous, or unassigned |
| `getFeedback()` getter exists | Yes | Whether real explanatory text exists or empty string |
| `getMetadata()` getter exists | Yes | Which keys appear and whether they are stable |
| Score `0.8` means "80% right" | No | Only if calibrated into a probability with evidence |
| Every evaluator uses a `0.5` threshold | No | Threshold is defined per rubric/application |

For example, a custom evaluator might return:

```java
import java.util.Map;
import org.springframework.ai.evaluation.EvaluationResponse;

EvaluationResponse response = new EvaluationResponse(
    true,
    0.75f,
    "Met 3 of 4 optional conditions.",
    Map.of(
        "criterion", "optional-fields",
        "rubricVersion", "v1",
        "matched", 3,
        "total", 4,
        "minimumRequired", 3
    )
);
```

Here score `0.75` is **the ratio of 3/4 satisfied conditions**, not a 75% probability of correctness. Metadata keys are application conventions.

### 8.1. Do Not Equate Execution Errors with Quality Failures

If `evaluate(...)` throws an exception due to a judge timeout, the caller may **not receive** an `EvaluationResponse`. If the judge returns a valid `NO`, the caller receives a response with `isPass()==false`.

A reporting layer should separate:

```text
EVALUATED_PASS  — Verdict returned and criterion passed.
EVALUATED_FAIL  — Verdict returned and criterion failed.
EVALUATION_ERROR— Error calling judge or no reliable verdict.
INVALID_INPUT   — Missing required data per rubric.
INVALID_OUTPUT  — Raw judge output violated schema, if detected.
```

These are **application-defined statuses**, not Spring AI enums. If an internal evaluator maps every raw output other than `YES` to `false`, `isPass()==false` alone cannot distinguish a `NO` verdict from malformed output. To detect that, control the parser/adapter or trace raw judge outputs securely.

## 9. Complete Example: Calling Two Evaluators Against Verified APIs

Suppose the application has a judge `ChatModel` and a saved RAG answer. The sample below uses instantiation compatible with the signatures described for the Spring AI 2.1 branch:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public final class VersionAwareEvaluationExample {

    public record Verdicts(
        EvaluationResponse relevance,
        EvaluationResponse factuality
    ) {}

    public static Verdicts evaluate(ChatModel judgeModel) {
        String question = "How long is the refund window?";

        List<Document> context = List.of(
            new Document(
                "refund-policy-v3",
                "Refunds may be requested within 30 days of delivery.",
                Map.of("source", "policies/refund", "version", "v3")
            )
        );

        String answer =
            "The refund request window is 30 days from delivery.";

        EvaluationRequest request = new EvaluationRequest(
            question, context, answer
        );

        var relevance = new RelevancyEvaluator(
            ChatClient.builder(judgeModel)
        );

        var factuality = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        return new Verdicts(
            relevance.evaluate(request),
            factuality.evaluate(request)
        );
    }
}
```

**Usage notes:**

- The code requires matching Spring AI 2.1 dependencies and a configured `ChatModel` provider; it cannot run standalone without a judge model.
- Two separate `ChatClient.Builder` instances are used so each evaluator can be configured independently.
- The `Document` is illustrative evidence; in real RAG, pass the exact context from the answer-generation turn.
- Do not assume `isPass()==true` across every judge model; verdicts depend on prompts, data, parsers, and models.
- Read `isPass()` separately per criterion; never average `getScore()` without verifying score semantics.

For projects on a different version, adjust **the instantiation calls** per the corresponding Javadoc, then compile and test. Never treat this snippet as proof that any arbitrary Spring AI version supports all of these methods.

## 10. Step 4 — Read Source and Tests for the Exact Release

When Javadoc shows the signatures yet does not explain why `score` is 0 or why the parser turns `YES.` into a failure, read the source code.

### 10.1. Pick the Exact Git Tag or Commit

On the Spring AI GitHub repository, open **Releases/Tags** and choose the corresponding release, such as `v2.1.0`. Then locate the class source in the chat evaluation module.

Do not read source from:

```text
.../blob/main/.../FactCheckingEvaluator.java
```

and claim it reflects the logic in the `2.1.0` JAR. `main` may already contain post-release changes.

Inspect these points:

1. Constructors, builders, static factories, and visibility modifiers.
2. How `evaluate(...)` maps `EvaluationRequest` into the prompt.
3. Which placeholders the prompt/template uses.
4. Which judge output values the parser accepts.
5. Whether `EvaluationResponse` is built using a constructor with or without a score.
6. Whether exceptions are propagated, wrapped, or converted into responses.
7. Which behaviors the accompanying unit/integration tests assert.

### 10.2. Source Code and Javadoc Answer Two Different Kinds of Questions

For example, Javadoc confirms `getScore()` returns `float`. Yet to know whether `FactCheckingEvaluator` **assigns a score based on its verdict**, you must inspect `evaluate(...)` for **that exact artifact/release**.

Conversely, to know which constructors **are legal to call from application code**, reading source casually is not enough: a constructor present in source but marked `protected` cannot be invoked from outside its package like a public constructor. Javadoc shows visibility, and the compiler is the ultimate check.

## 11. Step 5 — Use the Compiler and Tests as Final Verification

You do not need to wire the whole RAG application into a test immediately. Verify across three tiers:

| Tier | What It Checks | Example Failures Caught |
|---|---|---|
| **Compile smoke test** | Imports, constructors, builders, getters, generics | Wrong `List<Content>`, missing factory, non-public constructor |
| **Deterministic unit test** | Custom evaluator `pass`/`score` rules | Wrong threshold or metadata contract |
| **Judge integration test** | Prompt, parser, model connectivity, raw output | Judge violates output schema, timeout, quota |
| **RAG integration test** | Retrieval → context → generation → evaluator | Wrong source, truncated document, hallucination |
| **Dataset regression** | Pass rate and false pass/fail across many labeled cases | Judge/pipeline behavior shifts after upgrade |

### 11.1. Example Compile Smoke Test for Both Evaluator Constructors/Builders

JUnit example verifying that the **signatures** used are callable in your project's version:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.Mockito.mock;

class EvaluatorApiSmokeTest {

    @Test
    void createsEvaluators() {
        ChatModel judgeModel = mock(ChatModel.class);

        var relevance = new RelevancyEvaluator(
            ChatClient.builder(judgeModel)
        );

        var factuality = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        assertNotNull(relevance);
        assertNotNull(factuality);
    }
}
```

**Run prerequisites:** the example requires JUnit 5 and Mockito on the test classpath (typically included via Spring Boot's test starter). Mocking `ChatModel` only lets us create builders to verify signatures and instantiation; do not call `evaluate(...)` because the mock is not stubbed to return model output.

In a Spring Boot project with a `ChatModel` bean, `@SpringBootTest` or a test configuration can supply the dependency. When a test invokes `evaluate(...)` for real, treat it as an integration test incurring cost and latency.

### 11.2. Test Behavior, Not Just Class Existence

Compiling a class is not enough to trust how it scores:

- `RelevancyEvaluator` may require exact `YES/NO`; a newer model might append explanations.
- `FactCheckingEvaluator` may use a different prompt/formatter or a dedicated Minicheck variant.
- When supplying a custom prompt, placeholders and parsers may no longer align.
- Different judge models can produce different verdicts even on identical inputs.
- Providers can hit quota/timeouts; that does not prove the application's answer is wrong.

Maintain a sample suite covering correct answers, wrong answers, negations, wrong numbers, missing context, conflicting sources, and malformed judge outputs. If an upgrade changes a parser, run these cases before comparing application pass rates.

## 12. Reproducible Spring AI Upgrade Workflow

When upgrading from an older release to 2.1.0 (or another release), follow these steps:

1. **Capture baseline:** record the dependency graph, BOM version, prompt/model/index/judge versions, dataset, and current evaluation results.
2. **Read release/upgrade notes:** list changed APIs, deprecated classes, required migrations, and Spring Boot/JDK compatibility.
3. **Select target artifacts:** update the BOM and required dependencies to one consistent version.
4. **Read version-matched Javadoc:** verify types and constructors used in the project.
5. **Diff source/tags:** pay close attention to `evaluate(...)`, prompts, parsers, `pass/score` calculation, and error handling.
6. **Fix code per compiler:** use valid overloads/builders; avoid raw casts or calling non-public constructors.
7. **Run tiered tests:** compile → deterministic tests → judge integration → RAG/tool integration → dataset regression.
8. **Compare under control:** conclude the application model/prompt improved only when other variables and the rubric/judge were held constant or explicitly documented.

### 12.1. Why Pin the Judge When Evaluating Regressions?

Suppose the generation prompt did not change, yet after upgrading Spring AI the evaluator's parser interprets judge outputs differently. Pass rates can shift even though every application answer stayed identical.

To isolate sources of variance, save a fixed set of `EvaluationRequest` objects or answers from before the upgrade and re-score them with the old/new judges. If verdicts differ on the exact same inputs, the change likely came from **the judge, parser, rubric, or data mapping**. Only after verifying the scorer should you evaluate changes in generation/retrieval.

## 13. Case Study: Fixing an Old Snippet Against the Resolved API

Suppose you have this snippet from an old blog post:

```java
// Abbreviated snippet; may not compile on your active version.
List<Content> docs = loadContext();
EvaluationRequest request =
    new EvaluationRequest(question, docs, answer);

FactCheckingEvaluator fact =
    new FactCheckingEvaluator(ChatClient.builder(judgeModel));
```

On a Spring AI dependency whose Javadoc specifies `List<Document>` and declares only a `protected` `FactCheckingEvaluator` constructor, the compiler will report errors.

**Fix step 1 — verify the JAR:** inspect the dependency graph to confirm which version the evaluator and request actually belong to.

**Fix step 2 — update context types to match that version's API:**

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

List<Document> documents = List.of(
    new Document("Refund policy: 30 days from receiving the order.")
);

EvaluationRequest request =
    new EvaluationRequest(question, documents, answer);
```

**Fix step 3 — switch fact-checking instantiation per versioned Javadoc:**

```java
FactCheckingEvaluator fact = FactCheckingEvaluator
    .builder(ChatClient.builder(judgeModel))
    .build();
```

**Fix step 4 — verify behavior:** build, evaluate one positive case and one negative case, read `isPass()`; inspect source before interpreting `getScore()`.

**Fix step 5 — avoid wrong substitutions:** do not replace `RelevancyEvaluator` with `FactCheckingEvaluator` just because both are `Evaluator` implementations. Relevance and grounded factuality measure two different things.

The lesson from this case study is to fix **by compiler diagnostics and versioned contracts**, never guessing "if constructor A changed, constructor B probably changed the same way."

## 14. RAG: The Right Evaluator Is Not Enough If Context Is from the Wrong Run

Standard APIs themselves can be called accurately while the evaluation remains wrong if `EvaluationRequest` grabs the wrong context.

With `RetrievalAugmentationAdvisor`, Spring AI documentation describes extracting context from `ChatResponse` metadata via the key `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT`. Verify your advisor/version because not every pipeline populates the same metadata.

Distinct data groups:

| Group | Purpose |
|---|---|
| Original query `userText` | Score whether the answer matches user intent |
| Rewritten search query | Diagnose retrieval; may differ from original query |
| Retrieved candidates | Evaluate retrieval before filtering/reranking |
| Final generation context | Score answer against sources the model actually saw |
| Gold documents / expected answer | Measure correctness or recall@k against ground-truth labels |
| `responseContent` | Actual answer content of the turn under test |

With multi-round retrieval or tool calls, record each step and data version. `EvaluationRequest` has no built-in field for the entire tool-call timeline; to score **tool selection/arguments**, also capture traces or event logs.

When upgrading advisor/vector store versions, compare outputs and context snapshots by `runId` to pinpoint whether a regression originated in retrieval, generation, or evaluation.

## 15. Observability and Reproducibility

An evaluator is also software dependent on APIs and models, so it needs observability:

| Signal | Purpose |
|---|---|
| Quality verdict per criterion | Track relevance/factuality pass rates |
| Judge output validity | Know whether parser/judge model produces valid schema |
| Evaluation errors/retries | Distinguish infrastructure failures from quality fails |
| Judge latency and token usage | Measure evaluation cost and latency |
| Generation latency and token usage | Measure application serving cost and latency |
| Retrieval/tool spans | Identify wrong sources or faulty tool calls |
| Version manifest | Identify BOM, judge, prompt, model, pipeline, dataset |

**Do not confuse `EvaluationResponse.getScore()` with latency, cost, or token usage.** Score belongs to the rubric, while operations belong to model/provider telemetry and application-recorded spans.

### 15.1. Example Versioned Report Record

```json
{
  "caseId": "refund-030",
  "runId": "eval-run-2026-11-27",
  "criterion": "factual-support",
  "springAiBomVersion": "2.1.0",
  "evaluatorImplementation": "FactCheckingEvaluator",
  "generationModel": "generation-model-id",
  "judgeModel": "judge-model-id",
  "judgeRubricVersion": "fact-v2",
  "retrievalIndexVersion": "refund-index-v3",
  "promptVersion": "prompt-v8",
  "status": "EVALUATED_PASS",
  "pass": true,
  "scoreSemantics": "implementation-specific",
  "traceId": "trace-example-001"
}
```

This is a **custom-designed schema**, not JSON emitted by `EvaluationResponse`. Model names are placeholders and do not indicate an actual production model used. If an evaluator lacks a useful quantitative score, do not fabricate a default value into `normalizedScore` as a quality metric.

Do not use `caseId`, raw `userText`, or full feedback as **metric labels**: cardinality and data-leak risks are too high. Store details in secured reports/logs/traces with access control and sensitive-data redaction.

## 16. Common Pitfalls When Reading the Wrong API Version

| Mistake | Symptom | Fix |
|---|---|---|
| Reading only an old Reference page | Example uses types mismatched with Javadoc | Verify signatures against versioned JAR/Javadoc |
| Treating `/current` as immutable | Docs change while code stays still | Pin versions explicitly and check page titles |
| Reading `main` source for an older release | Learns new builders/parsers by mistake | Check out the matching release tag or commit |
| Changing only the BOM without checking resolved graph | Mixed dependencies or linkage errors | Inspect compile/runtime classpaths |
| Assuming all evaluators share identical constructors | Non-public constructor, different static factory signature | Read Constructor Summary and Builder individually |
| Using `List<Content>` when API expects `List<Document>` | Compilation error | Construct `Document` instances per API |
| Treating every `score` as a probability | Meaningless dashboards/thresholds | Check scale, parser, and rubric in implementation |
| Classifying `score=0` as fail automatically | Discards valid passing verdicts | Read `isPass()` and check score semantics |
| Using a JSON prompt while parser accepts only YES/NO | False negatives or invalid outputs | Check parser, output schema, and test |
| Equating judge failures with generation model errors | Misdiagnosed regressions | Separate evaluation errors from quality fails |
| Mixing context across two runs | Judge scores against wrong evidence | Preserve `runId`/context snapshots |
| Ignoring judge/rubric versions | Pass rate shifts with no explanation | Version the scorer and freeze the dataset |

## 17. Practice: Verifying Versions and Behavior

### Exercise 1 — Finding the Right Signature

The project reports `required: List<Document>`, while your snippet uses `List<Content>`. Describe the resolution order.

**Hint:** check resolved dependencies, open the version-matched `EvaluationRequest` Javadoc, verify the constructor, migrate data to `List<Document>`, and compile. Never use raw casts.

### Exercise 2 — Non-Public Constructor

Javadoc lists `protected FactCheckingEvaluator(ChatClient.Builder, String)` and `static builder(ChatClient.Builder)`. How do you instantiate the evaluator from application code?

**Hint:** use the public builder with `ChatClient.builder(judgeModel)`, then call `build()`. Never call a protected constructor directly from an outside package.

### Exercise 3 — Verdict and Score

An evaluator returns `isPass()==true`, `getScore()==0`. The dashboard reports 0% quality. Is that conclusion valid?

**Answer:** unfounded. Inspect how the score is populated and the evaluator's rubric; an implementation may omit meaningful numeric scores. For pass rate, count `isPass()`.

### Exercise 4 — Differences Between Release and Snapshot

You read code on `main` showing a zero-argument `builder()`, yet your project on an older release fails to compile. How should you handle this?

**Hint:** inspect the source/Javadoc for the exact release tag in use, confirm which factory methods are public, and use matching syntax. Do not switch your build to a snapshot merely to match a snippet unless an upgrade is intended.

### Exercise 5 — Judge-Induced Regression

After upgrading Spring AI, application answers stay unchanged yet the relevance pass rate drops. Several judge outputs say "YES, because ...".

**Hint:** inspect the evaluator's parser and prompt across both releases, re-score a fixed set of answers, and inspect raw judge outputs securely. Do not claim the generation model degraded before isolating variables.

### Exercise 6 — Context from the Wrong Turn

An integration test runs RAG with a new vector store but passes gold documents from an external fixture into `EvaluationRequest`. The test passes. Does that prove retrieval works well?

**Answer:** no. Inspect actual retrieved documents and compare against gold document IDs; if scoring groundedness against what the model saw, pass the exact generation context from that run.

## 18. Quick Pre-Use Checklist for Any Spring AI Snippet

- [ ] Identified the actual resolved BOM and evaluation artifact versions?
- [ ] Opened version-matched Javadoc and verified exact package and class names?
- [ ] Checked `public/protected` visibility, constructors, and static factories?
- [ ] Checked overloads, generic types, and nullable contracts?
- [ ] Read Builder Javadoc instead of guessing methods are identical across evaluators?
- [ ] Inspected source/tests by release tag when needing to understand prompts, parsers, or scores?
- [ ] Confirmed `EvaluationRequest` contains matching query/context/answer?
- [ ] Separated `isPass()`, `getScore()`, and judge invocation errors by implementation?
- [ ] Compiled before calling real models, then tested against labeled cases?
- [ ] Recorded prompt/model/judge/index/version manifests when comparing regressions?
- [ ] Separated judge metrics/traces and cost from serving telemetry?
- [ ] Protected context, prompts, and logs from exposing sensitive data?

## 19. References

1. [Spring AI 2.1.0 GA — release announcement on November 20, 2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): release details and Spring Boot 4.2 baseline.
2. [Spring AI — Release/Upgrade notes](https://github.com/spring-projects/spring-ai/releases): pick the pinned version and review changes.
3. [Spring AI Documentation — Versioned Javadocs](https://docs.spring.io/spring-ai/docs/): select `2.1.0/`, `2.0.3/`, or the exact version in use.
4. [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluator contract, relevance/fact-checking usage, and RAG examples; always cross-check Javadoc when copying.
5. [Spring AI 2.1 — FactCheckingEvaluator Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): builder/factory and public methods for that branch.
6. [Spring AI — EvaluationRequest Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructor signature example; re-check the version shown on the page.
7. [Spring AI — GitHub Source Releases](https://github.com/spring-projects/spring-ai/tags): inspect source by fixed tag rather than equating `main` with a release.
8. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics, traces, and operational data to correlate with evaluation results.

*Signatures and behaviors in this lesson illustrate a version-aware API reading workflow. Actual project APIs depend on resolved artifacts; after every upgrade, verify the corresponding Javadoc, source tag, and tests before assuming an implementation still behaves the same way.*
