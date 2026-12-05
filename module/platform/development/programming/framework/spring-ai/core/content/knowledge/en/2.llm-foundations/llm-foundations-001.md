# Large Language Models and the Token Prediction Mechanism at a Conceptual Level

## Learning Objectives

After this lesson, you can:

- Explain what a Large Language Model (LLM) does when receiving and generating text.
- Distinguish tokens from words, and understand the role of the tokenizer and the context window.
- Describe the next-token prediction loop and the factors that cause outputs to vary.
- Connect that mechanism to `Prompt`, `ChatModel`, `ChatClient`, and `ChatResponse` in Spring AI Core.

## 1. What Is a Large Language Model?

A large language model is a neural network trained on large volumes of data to learn patterns in language and predict the continuation of an input sequence. Depending on the architecture and provider implementation, a model may accept text, source code, or other forms of data. In this lesson, we focus on how an LLM processes and generates text.

The word "large" typically refers to the scale of the model, such as the number of parameters, training data, and compute resources used during training. Parameters are numerical values adjusted during learning. They enable the model to represent the relationships and patterns it has learned; a model is not simply a repository that looks up every document it has ever seen verbatim.

Its operation can be divided into two phases:

- **Training:** The model processes examples, predicts the next token, and adjusts its parameters based on the error between its predictions and the training data. After pre-training, many models are further fine-tuned to follow instructions, hold conversations, or adhere to desired formats.
- **Inference:** The application sends an input to the trained model. The model uses its existing parameters to generate an output for that request; normally, it does not update its parameters after each question.

Therefore, when a Spring Boot application calls an LLM, the application is asking the model to perform inference over the provided context. It does not inherently perform a database query, an Internet search, or fact verification.

## 2. Text Is Converted into Tokens

An LLM does not process words directly the way humans read them on a screen. Before passing text into the model, a component called a **tokenizer** splits the text into units called **tokens**, and then maps each token to a numerical ID (token ID).

A token is not synonymous with a complete word. Depending on the tokenizer and language, a token can represent a word, part of a word, punctuation, accompanying whitespace, a character, or a code snippet. Thus, a ten-word sentence does not necessarily have ten tokens. Different models or providers may also use different tokenizers, so the token count for the exact same text can vary.

For example, the sentence `Spring AI helps Java applications call AI models.` is converted into a sequence of token IDs. The exact split is not fixed across all models; you should not infer exact token IDs or token counts merely by counting words in a sentence.

The high-level process:

1. The application creates the input content, such as instructions and the user's question.
2. The tokenizer converts the content into token IDs.
3. The model transforms the IDs into numerical representations (embeddings) for the neural network layers to process.
4. On the generation side, the model computes scores for candidate tokens that could appear next. The decoder selects a token according to the configured generation strategy.

Tokens have practical implications for applications: they affect context limits, input and output lengths, processing time, and cost on services billed per token.

## 3. The Next-Token Prediction Mechanism

In the common autoregressive text generation approach, the model predicts the next token based on the existing sequence of tokens. This idea can be expressed as:

\[
P(x_{t+1} \mid x_1, x_2, \ldots, x_t)
\]

Where `x₁ ... xₜ` are the existing tokens and `xₜ₊₁` is the token to predict. The model computes a probability distribution over the set of tokens it can emit. It does not necessarily choose the word that seems most reasonable by human intuition; the decoder applies a selection rule to decide the next token.

Suppose the current text is "Today the weather is". The table below illustrates a hypothetical distribution only, not measured results from a specific model:

| Candidate token | Illustrative probability |
| --- | ---: |
| `rainy` | 0.52 |
| `sunny` | 0.21 |
| `nice` | 0.08 |
| Other tokens | 0.19 |

After selecting a token, the model appends that token to the current sequence and predicts the next token based on the entire permitted context. This process repeats until the model emits a stop token, reaches the output token limit, or meets a stop condition set by the system.

```text
Current context
       |
       v
Model scores next-token candidates
       |
       v
Decoder selects a token
       |
       v
Append token to output sequence
       |
       +------> allowed to continue? ------ Yes ------> predict next
                         |
                         No
                         |
                         v
                   Return result
```

The key point is that the model builds an answer step by step. A newly generated token becomes part of the context for the next step. As a result, choices made early in a sentence can influence how the rest of the response is formed.

## 4. Transformers, Attention, and the Context Window

Many modern LLMs are based on the **Transformer** architecture. A key component of this architecture is **self-attention**: when processing a position in a sequence, the model can compute how relevant that position is to other positions in the context. This allows the model to draw on information from different parts of the input to predict the next token.

Self-attention does not mean all preceding tokens are weighted equally. Their degree of influence depends on content, position, how the model was trained, and internal network computations. LLM architectures are not all identical either; conversational generative models typically use Transformer variants suited for sequence generation.

The **context window** is the amount of context that a single inference call can process, usually bounded and measured in tokens. The context sent to the model can include system instructions, conversation history, the current question, retrieved data, or tool results. The tokens allocated for the answer must also fit within the limits allowed by the model and service. Specific accounting rules, input limits, and output limits depend on the model, provider, and configuration.

If an application sends a conversation history that is too long, it may exceed the limit or force the application to truncate, drop, or filter content before calling the model. An LLM also does not automatically retain long-term memory across requests: to persist information across sessions, the application usually has to store it and actively re-inject relevant parts into the context.

## 5. Prompt as the Model's Input Context

A **Prompt** is the content an application sends to guide an inference call. In a conversation, a prompt can consist of multiple messages with different roles, such as:

- `system`: guides the assistant's overall behavior.
- `user`: the question or data provided by the user.
- `assistant`: previous responses retained in the history.

Some workflows also place tool results or retrieved documents into the context. Once formatted in a structure the model understands, all of these messages become input to the inference process.

Prompts help the model understand the task, scope, and desired presentation, but they do not guarantee that the model will always get it right. Ambiguous instructions, missing data, conflicting information, or overly long contexts can all degrade output quality. When using retrieval, the model gains additional grounding information, yet the application still needs to verify citations and answer accuracy.

In a Spring AI application, `Prompt` represents the input to the model, including messages and request-related information. Constructing structured prompts helps the application separate instructions from user data, manage history, and control the amount of context sent.

## 6. Why Can the Same Prompt Produce Different Answers?

A model typically produces a probability distribution rather than always locking onto a single token. The **decoding strategy** determines how a token is chosen from that distribution.

- **Greedy decoding** selects the highest-scoring token at each step. This approach usually has less variance, but the locally best choice at each step does not necessarily yield the best answer over the entire sequence.
- **Temperature** adjusts how concentrated the distribution is before selecting a token. Lower values generally make selections more concentrated; higher values generally produce more variation. Temperature is not a measure of correctness.
- **Top-p** restricts the candidate token set to the group whose cumulative probability reaches a configured threshold, then samples from that group. This is one way to control generation diversity.

Supported options and exact interpretations may differ across providers. Even when temperature is configured very low, you should not assume every call will return identical results: model versions, serving infrastructure, parallel execution, and provider-side settings can also have an effect.

Therefore, LLM outputs are non-deterministic. For tasks requiring stable results, applications should narrow the prompt scope, request explicit formatting, validate outputs in code, and design evaluation suites across multiple sample inputs. Low temperature alone should not be treated as a guarantee of correctness.

## 7. Connecting to Spring AI Core

Spring AI provides an abstraction layer so Spring Boot applications can work with chat models through a consistent API. The abstraction layer helps application code organize requests and receive results; generation behavior still depends on the model, provider, prompt, and per-call options.

Core concepts:

| Component | Role |
| --- | --- |
| `Prompt` | Represents the input, typically consisting of one or more messages. |
| `ChatModel` | Low-level API for sending a `Prompt` to a model and receiving a `ChatResponse`. |
| `ChatClient` | Higher-level fluent API for building prompts, calling the model, and extracting content or streams. |
| `ChatResponse` | Wraps the generated output along with related information provided by the API and provider. |

The example below illustrates how a service uses `ChatClient` to send instructions and a question to a model. The snippet assumes the application has already configured a Spring AI chat model and can inject `ChatClient.Builder`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistant {

    private final ChatClient chatClient;

    public SupportAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("You are a customer support assistant. Answer clearly and honestly.")
                .user(question)
                .call()
                .content();
    }
}
```

When `.call()` is invoked, Spring AI forwards the request to the configured chat model. On the model side, text and messages are converted into token context, and the model generates output according to the mechanism described above. `.content()` extracts the text content from the `ChatClient` result; when working with metadata, usage, or generation options, the application can use the API level that returns `ChatResponse`.

This also explains why switching providers can change results even when the `ChatClient` calling code stays almost identical. Each provider may use different models, tokenizers, context limits, parameters, and usage accounting. API consistency does not mean model uniformity.

## 8. Tracing a Request from Application to Answer

Suppose the user asks: "Briefly explain what Spring AI is used for". A typical call can be visualized as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot Application
    participant S as Spring AI Core
    participant M as Chat Model / Provider
    U->>A: Send question
    A->>S: Create Prompt or ChatClient request
    S->>M: Send messages and options
    Note over M: Tokenize context, predict and select tokens iteratively
    M-->>S: Generated content and available metadata
    S-->>A: ChatResponse / content
    A-->>U: Display answer
```

Spring AI manages the integration between the application and the provider. The provider operates the model and performs inference. The application is responsible for preparing appropriate data, selecting options, handling errors, and deciding how to use or validate the results.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| A token is always a word. | A token can be a word, part of a word, punctuation, or another unit of text. |
| The model looks up pre-written answers in a data store. | During generation, the model predicts the next token based on context and learned parameters. |
| A fluent answer means a correct answer. | A model can generate false or ungrounded information; verification is needed when accuracy matters. |
| The context window is the assistant's long-term memory. | It is the context limit for a single inference call; remembering across sessions requires an application mechanism or dedicated service. |
| Low temperature guarantees correct and identical results. | Temperature mainly affects token selection; it does not verify facts and does not guarantee strict repeatability. |
| Using the same Spring AI API gives identical results across providers. | The API can be consistent while models, limits, and generation behavior differ. |

## 10. Key Takeaways

An LLM takes a sequence of tokens as context, computes a distribution for the next token, and generates text across multiple steps. The tokenizer determines how text is split; the context window limits how much information the model can use in a single call; and the decoding strategy affects output diversity.

In Spring AI Core, `Prompt` describes the input, `ChatModel` and `ChatClient` provide ways to invoke the model, and `ChatResponse` represents the result. Understanding the token prediction mechanism helps you design better prompts, manage tokens, and evaluate outputs more realistically—especially when an application needs to switch providers or handle non-deterministic results.

## Self-Check Questions

1. Why does the number of tokens in a sentence not necessarily equal the number of words in that sentence?
2. After the model selects a token, what is the next step in the generation process?
3. How does the context window affect the conversation history an application sends?
4. Why can low temperature not be treated as a guarantee that an answer is always correct?
5. In Spring AI Core, what roles do `ChatClient` and `ChatResponse` play?
