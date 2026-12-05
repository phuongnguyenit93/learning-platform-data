# Distinguishing Model Training, Inference, and Providing Context

When integrating a large language model (LLM) into a Spring Boot application, three concepts are frequently conflated: **model training**, **inference**, and **providing context**. They are related, but they solve three distinct problems:

- Training creates or adjusts the model's parameters.
- Inference uses an already-trained model to generate an output from an input.
- Providing context supplies appropriate information and instructions to a single inference call so the model answers in line with the application's request and data.

Within the scope of `SPRING_AI_CORE`, applications typically call models already trained by providers through Spring AI. The application focuses on designing prompts, selecting models, supplying data, processing results, and controlling quality. Understanding this boundary properly helps you pick the right solution: you do not need to retrain a model just because business data changes, nor should you expect a prompt to alter the knowledge stored in the model's weights.

## 1. Model Training: Learning Parameters

Training is the process of using a dataset and an optimization objective to adjust the internal parameters of a model. For LLMs, these parameters are commonly called *weights*. During training, the system feeds examples through the model, computes the error against the chosen objective, and updates weights using an optimization algorithm.

You can visualize the process at a high level as follows:

1. Collect, clean, and normalize training data.
2. Convert data into examples the model can process, typically via a tokenizer.
3. Have the model predict on the examples and compute a loss function.
4. Compute gradients and update weights to reduce the loss.
5. Evaluate the model on data not used for training, then release a model version.

LLMs typically go through multiple stages. **Pretraining** learns language patterns and relationships from large-scale data. Post-training stages such as supervised fine-tuning (SFT) or feedback-based optimization help the model follow instructions and exhibit desired behaviors better. Fine-tuning is a form of continued training on curated data; it can modify the model's weights.

Training usually requires carefully prepared data, compute infrastructure, evaluation pipelines, and version management. This is normally the work of model providers or dedicated ML teams. A Spring Boot application consuming a provider's API does not automatically train the model when calling `ChatModel` or `ChatClient`.

**The output of training is a model version with learned or adjusted weights.** If you want to change knowledge or behavior in a way that persists across many calls, fine-tuning may be an option, but it requires proper data and evaluation. Fine-tuning is not a convenient way to continuously update individual records in a business database.

## 2. Inference: Using the Model to Generate Output

Inference is the process of passing an input into a model that already has weights and receiving an output. For generative LLMs, the model typically builds the answer token by token based on the tokens received and the tokens generated so far. In a normal inference call, the model's weights are not updated.

An inference request may include:

- System instructions defining the assistant's role, goal, and boundaries.
- The user's question or request.
- Conversation history included by the application.
- Documents retrieved from a data system.
- Options such as the model, output token limit, and generation parameters.

The provider receives the request, runs the model, and returns the result. The output may be text, structured data, or multimodal content depending on the model and API. The exact same prompt does not necessarily always produce identical results: sampling parameters, model version, serving infrastructure, and provider factors can all influence the output. Setting a low temperature can make results more consistent in many cases, but it is not a guarantee of absolute determinism.

In Spring AI, `ChatModel` is the low-level abstraction for calling a chat model. `Prompt` represents the input sent to the model; `ChatResponse` contains the result and response metadata. `ChatClient` provides a more convenient fluent API for combining instructions, user content, and result handling.

The example below illustrates a low-level call using common Spring AI 1.x APIs. Package names or some signatures may change across Spring AI versions, so cross-check with your application's dependency version.

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class BasicInferenceService {

    private final ChatModel chatModel;

    public BasicInferenceService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage("You are a technical assistant. Answer clearly in English."),
            new UserMessage(question)
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

The code above sends two messages to the configured model. It performs **inference**; it does not retrain the model, nor does it automatically query the application's internal data. If the question requires proprietary enterprise knowledge, the application must place relevant data into the prompt or provide a suitable retrieval mechanism.

## 3. Providing Context: Bringing Relevant Information into the Call

Context is the information supplied to the model to understand a request and generate an answer during a single inference call. Context can contain instructions, data, conversation history, and results from earlier processing steps. Providing context is not the same as training: content sent in a prompt does not automatically become new weights in the model.

For instance, a model may already know the general concept of a return policy, yet not know the current policy of a specific store. The application can fetch the policy from a database and send the relevant section alongside the question. The model uses that content to answer within the current call.

Context is typically built from one or more sources:

| Component | Role | Example |
|---|---|---|
| System message | Sets the role and general principles for the call | "Answer in English; state clearly when data is missing." |
| User message | Conveys the specific request | "Can this order be returned or exchanged?" |
| Conversation history | Preserves conversational flow when the application sends prior turns | Clarifying questions and previous answers |
| Retrieved documents | Supplements private or recently updated knowledge | Return/exchange policy, product guide |
| Tool result | Brings the result of a controlled operation into the conversation | Order status queried by the backend |

Context is bounded. The model can only process a number of tokens within the context window supported by the active version and configuration. Instructions, history, retrieved documents, and output all consume the token budget in ways that depend on the API and model. Sending all available data therefore tends to both increase cost and add noise. The application should select relevant portions, remove duplicate content, and leave enough room for the answer.

### 3.1. Prompting and RAG

For small datasets or data already present in the processing flow, the application can pass content directly in the prompt. When data is large, changes frequently, or needs to be searched per question, a common architecture is Retrieval-Augmented Generation (RAG):

1. Split documents into appropriately sized chunks and store the content with metadata.
2. Generate embeddings for the chunks and store the vectors in a vector store. Calling an embedding model to create vectors is an inference call to the embedding model; this operation itself is not training the text-generation LLM.
3. When a question arrives, generate an embedding for the query and search for relevant chunks.
4. Place the selected chunks into the prompt together with the question.
5. Call the LLM to generate an answer grounded in the newly retrieved context.

The diagram below distinguishes the data preparation path from the online question-handling path:

```mermaid
flowchart TD
    A[Business documents] --> B[Chunk and generate embeddings]
    B --> C[(Vector store)]
    Q[User question] --> R[Generate query embedding]
    R --> S[Retrieve relevant chunks]
    C --> S
    S --> P[Assemble prompt and context]
    Q --> P
    P --> I[Inference via ChatModel]
    I --> O[Answer]
    T[Training or fine-tuning] -.-> M[Model version]
    M --> I
```

RAG does not make the LLM learn documents like a training run. It searches documents at query time and places the selected chunks into the context. When source documents change, the system can update the index and vector store without fine-tuning the LLM, provided the embedding model and index structure remain compatible.

### 3.2. Injecting Context into a Prompt with Spring AI

`ChatClient` makes building prompts readable. The following example assumes another component has retrieved documents and passed `retrievedContext` into the service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class PolicyAssistant {

    private final ChatClient chatClient;

    public PolicyAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question, String retrievedContext) {
        return chatClient.prompt()
            .system("""
                You are a store policy support assistant.
                Use the provided context to answer the question.
                If the context is insufficient to conclude, clearly state what is missing.
                Do not invent terms, deadlines, or numbers.
                """)
            .user(user -> user.text("""
                REFERENCE CONTEXT:
                <context>
                {context}
                </context>

                QUESTION:
                {question}
                """)
                .param("context", retrievedContext)
                .param("question", question))
            .call()
            .content();
    }
}
```

In this example, `ChatClient` builds an inference request; `retrievedContext` is simply supplemental data for the request. The service has not performed document retrieval, has not trained the model, and has not verified that the returned content is accurate. In a real application, you should handle the case where no documents are found, cap the number of chunks placed into the prompt, and retain source identifiers so answers can be attributed or verified.

If finer control is required, you can build a `Prompt` directly and invoke `ChatModel`. If streaming responses, structured output, or multimodal inputs are needed, you still must distinguish clearly what is instruction, what is context, and what is output to be validated. How data is passed varies by API, but the boundary between training, inference, and context stays the same.

## 4. Distinguishing the Three Concepts in a Practical Scenario

Suppose a store changes its return policy from 30 days to 14 days. There are three different interventions:

- **Training or fine-tuning:** feed policy examples and data into a controlled training pipeline to produce a new model version. This affects weights and requires evaluation and version release.
- **Inference:** send the question "How long is the return policy?" to the model. Without policy data in the input, the model may answer solely from previously learned knowledge or guess.
- **Providing context:** query the active policy from the store's data source, then include the excerpt "customers may return or exchange items within 14 days..." in the prompt. The model has up-to-date grounding for that reply.

In most Q&A applications over frequently changing business data, providing context via retrieval is usually more appropriate than fine-tuning whenever data changes. Fine-tuning fits better when you need to adjust behavior, format, or capabilities using stable, high-quality examples. The two can be combined: fine-tune to shape general behavior, and use RAG to supply current information.

| Problem to solve | Typically appropriate approach |
|---|---|
| Want the model to learn a stable behavior or output pattern from many examples | Fine-tuning or an appropriate training pipeline |
| Want answers based on private, recently updated, or source-cited data | Retrieve data and provide context (typically RAG) |
| Want to generate an answer for a request that already has all input data | Inference via `ChatModel` or `ChatClient` |
| Want to maintain conversational continuity across multiple turns | Application stores and sends appropriate history, or uses a clearly configured memory mechanism |

No single choice solves every problem automatically. Good prompts do not replace data access authorization; RAG does not guarantee retrieved documents are accurate; fine-tuning does not guarantee the model will recall every fact accurately; and inference does not guarantee answers are always right.

## 5. Controls Needed When Providing Context

**Data quality and freshness.** Only include authoritative, currently valid sources relevant to the question. If documents have effective dates or versions, store that metadata and use it during retrieval. When no sufficiently good results exist, the application should allow the model to state that information is insufficient.

**Token budget.** Choose the number and size of retrieved chunks based on model limits, history length, and output requirements. Chunks that are too short can lose key conditions; chunks that are too long can include irrelevant noise. Test chunking and ranking strategies on a representative set of questions.

**Trust boundaries.** Both retrieved documents and user-supplied content can contain malicious instructions or prompt injection. Treat them as reference data, mark clear boundaries in the prompt, and do not let text inside documents grant itself permission to call tools or access systems. Access permissions must be enforced by the backend before retrieval and before any state-changing operation.

**Sensitive data.** Retrieve only what the user is authorized to view and what the model actually needs. Avoid placing passwords, API keys, unnecessary personal information, or confidential data into prompts. Review the model provider's data retention and usage policies; do not assume all providers handle submitted data the same way.

**Auditability.** Log prompt version, model/provider, inference parameters, identifiers of retrieved documents, processing duration, and token usage metadata when appropriate. Mask or strip sensitive data from logs. This information helps reproduce processing flows and distinguish retrieval failures from generation errors.

## 6. Testing and Evaluation

Because LLM outputs can be non-deterministic, tests should not simply compare a long answer against a fixed string. Split testing into controllable parts:

1. **Context preparation tests:** given sample questions, verify the backend retrieves the right documents, respects access controls, excludes expired documents, and caps chunk counts.
2. **Prompt assembly tests:** verify system instructions, the question, and reference data are placed in the intended positions; user content cannot override backend security rules.
3. **Model integration tests:** use mocks or stubs for routine service tests; reserve dedicated integration tests against a real provider to verify configuration, connectivity, timeouts, and response structure.
4. **Quality evaluation:** curate a question set with reference answers or grading criteria; evaluate correctness, groundedness in sources, ability to report missing information, and behavior when no documents are found.
5. **Failure tests:** cover provider unavailability, rate limits, timeouts, empty responses, irrelevant documents, and prompts exceeding token limits.

With Spring AI, you can separate the retrieval layer from the layer invoking `ChatClient` to test each responsibility independently. When verifying real provider behavior, record the model and configuration used, since changing model versions can alter outputs even when application code stays unchanged.

## 7. Common Misconceptions

- **"Sending documents in a prompt is training the model."** False. That is providing context for the current inference call; weights are not updated by this operation.
- **"Generating embeddings is fine-tuning the LLM."** False. Generating embeddings uses an embedding model to turn text into vectors; vector indexing is a preparation step for retrieval.
- **"Once chat history is saved, the model automatically remembers."** False in a typical stateless integration. The application must resend appropriate history or configure a memory storage and loading mechanism.
- **"RAG guarantees the answer is correct."** False. RAG only supplies retrieved chunks; quality still depends on source data, chunking, search, prompts, and the model's ability to use evidence.
- **"Temperature set to 0 makes results always identical."** That cannot be guaranteed across all providers and versions. Stability must be evaluated across real runs.

## 8. Decision Workflow for a Spring AI Application

When designing an AI feature, start from the problem the application needs to solve:

1. If the application only needs to generate content from already available input, call `ChatModel` or `ChatClient` to perform inference.
2. If the model needs private or frequently changing data, fetch it from an authoritative source and place relevant parts into `Prompt`; when data is large, consider RAG.
3. If you need a stable change in model behavior across many requests, evaluate fine-tuning with a representative dataset and version-management process.
4. In all cases, check access permissions, token limits, sensitive data, provider errors, and output quality.

Keep three corresponding questions in mind: **What has the model learned?** belongs to training; **what request is the model currently processing?** belongs to inference; **what information is being supplied to the model for this request?** belongs to context. Once you distinguish those three questions, you can design Spring AI applications with clear responsibilities, straightforward testing, and business data updates that never confuse changing data with changing the model.
