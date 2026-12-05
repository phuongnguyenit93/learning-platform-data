# Tokens, Tokenization, and the Impact of Input Language

In a Spring Boot application integrating a large language model (LLM) with Spring AI, the content sent to the model is not processed directly as an ordinary character string. Before the model performs computations, a tokenizer converts the text into a sequence of **token IDs**. How this split works affects context limits, usage costs, latency, and how much conversation history can fit into a single request.

Understanding tokens helps us design prompts, manage chat history, and monitor the usage of `ChatModel` or `ChatClient` more accurately. In particular, the word count in Vietnamese cannot be used to accurately infer the token count; the result depends on each model's tokenizer.

## 1. What Is a Token?

A token is the unit a tokenizer uses to represent input for a model. A token can correspond to a short word, part of a word, punctuation, whitespace attached to characters, or an encoded byte sequence. A token does not necessarily match a dictionary word or a single character visible to a human.

A tokenizer typically has a vocabulary. Each entry in the vocabulary is mapped to an integer called a **token ID**. For example, a sentence is turned into a sequence of IDs before embedding layers and neural network layers process it. When generating an answer, the model predicts the next token IDs; the decoder converts them back into text.

Therefore, it is important to distinguish the following concepts:

| Concept | Meaning | Why they are not interchangeable |
|---|---|---|
| Character | A unit of text seen by the reader, such as `a`, `ế`, or `?` | One character can occupy multiple bytes, and one token can contain multiple characters |
| Byte | A unit of binary data, often used to represent text in UTF-8 | Byte count depends on encoding; it is not the token count |
| Word | A linguistic unit separated by language conventions | A tokenizer can split one word into multiple tokens or merge part of a word with whitespace |
| Token | A unit in the tokenizer's vocabulary | This is the unit commonly used to measure context windows and model usage |
| Token ID | An integer representing a token in a specific tokenizer | An ID only has meaning within its corresponding vocabulary, not as a universal code across all models |

A chat prompt can also contain tokens representing roles, message boundaries, formatting instructions, or tool calls. Consequently, counting words in only the user's question often overlooks part of the actual input received by the model.

## 2. How Does a Tokenizer Split Text?

The exact pipeline varies across tokenizers, but it can be understood through the following common steps:

1. **Text preparation:** The tokenizer processes the input string according to its rules. Some systems normalize Unicode or handle whitespace in specific ways; you should not assume all tokenizers follow the same rules.
2. **Initial segmentation:** Text may be split on whitespace, punctuation, digits, or character patterns.
3. **Subword splitting:** The algorithm finds segments matching the vocabulary. Models commonly use subword methods such as Byte Pair Encoding (BPE), WordPiece, or Unigram, each with different ways of learning and selecting segments.
4. **Mapping to IDs:** Each segment found in the vocabulary becomes a token ID. Some tokenizers include byte-level or character-level fallbacks to represent rare sequences as well.

### 2.1. Word Splitting and Subword Splitting

If a word appears frequently in the training data, the tokenizer may store that whole word as a single token. A rare word or a proper noun may be split into multiple pieces. These pieces are not necessarily syllables, morphemes, or independently meaningful units.

The example below only illustrates a possible segmentation, **not the exact tokenizer output of any specific model**:

```text
Text:  Spring AI helps applications call language models.

An illustrative segmentation:
[Spring] [ AI] [ helps] [ applications] [ call] [ language] [ models] [.]

Another tokenizer may split into smaller pieces or group different pieces together.
```

With BPE, the algorithm typically starts from small units and repeatedly merges pairs that occur frequently in the training data. WordPiece also builds subword units but uses a different selection criterion. Unigram learns a set of candidate pieces and chooses an appropriate segmentation under a probabilistic model. You do not need to implement these algorithms yourself when calling Spring AI; what matters is understanding that the vocabulary and algorithm are tied to the model's tokenizer.

### 2.2. Whitespace, Punctuation, and Special Characters

Whitespace may be attached to the preceding or following token. Therefore, the strings `Spring AI` and `Spring  AI` (two spaces) do not necessarily encode the same way. Punctuation, newlines, brackets, quotes, URLs, and identifiers in source code can also create distinct token boundaries.

Content such as JSON, function names, file paths, source code, and tool schemas often contains many repeated symbols. They can consume a substantial number of tokens even when the natural-language word count is low. When sending requests with structured output or tool calling, you must also account for the formatting and tool descriptions that the provider includes in the request.

## 3. Why Does Input Language Change the Token Count?

Tokenizers are built from specific data and objectives. Sequences that appear frequently in training data generally have more compact representations. Proper nouns, domain terminology, languages underrepresented in the data, or unusual spellings can be split into more tokens.

### 3.1. Characteristics of Vietnamese

Vietnamese typically writes syllables separated by spaces, whereas a single word may consist of multiple syllables. For example, the phrase `mô hình ngôn ngữ` has three visually distinct syllable groups, but you cannot conclude that a tokenizer will produce exactly three tokens. A tokenizer might keep a common phrase intact, split each syllable into pieces, or split a single syllable into multiple tokens.

Vietnamese also uses many tone marks and diacritics. Letters such as `a`, `á`, `à`, `ả`, `ã`, `ạ` are distinct characters in text. Unicode representations can use a precomposed character or a base character followed by combining diacritical marks. Two visually identical strings can have different Unicode forms; the tokenizer and its normalization step determine how they are handled.

There is no universal rule that Vietnamese always consumes more tokens than English, or vice versa. The outcome depends on the model and tokenizer in use, the specific content, punctuation, terminology, proper nouns, and spelling style. A closely translated sentence in another language can have a significantly different token count despite looking similar in length.

### 3.2. Factors That Commonly Change Token Count

| Input factor | Possible impact | How to manage |
|---|---|---|
| Language and frequency in training data | Uncommon words or phrases may be split into multiple pieces | Measure on the actual target model and real dataset |
| Vietnamese diacritics and Unicode form | Accented strings or different normalization forms may be segmented differently | Keep text Unicode consistent; test on real data |
| Proper nouns and domain terminology | Rare segments may not appear whole in the vocabulary | Maintain a clear glossary, avoid arbitrary spelling variants |
| Source code, JSON, and URLs | Brackets, hyphens, dots, and identifiers can generate many tokens | Remove redundant fields; send only necessary schemas and data |
| Whitespace and newlines | Change token boundaries or whitespace-containing tokens | Use consistent formatting, avoid extra whitespace |
| Emoji and rare symbols | May be encoded into multiple tokens | Use only when they carry essential meaning |
| Conversation history and system instructions | Every message included in the prompt contributes to input tokens | Limit history, summarize older turns, and manage templates |

### 3.3. Do Not Estimate Using a Fixed Ratio

Rules of thumb such as "one token equals one word" or "one token equals four characters" are only rough approximations in certain contexts. They are not reliable formulas for every language, tokenizer, or content type. In particular, you should not use space-separated word counts to predict Vietnamese token counts accurately.

If you need to estimate costs or determine whether a prompt fits within the context window, use the tokenizer matching the target model when available, or use the usage figures returned by the provider. When switching providers or model versions, re-measure because tokenizers, chat templates, and usage accounting can change.

## 4. How Do Tokens Affect a Spring AI Application?

Spring AI provides APIs such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse` to build and send requests to models. Spring AI enables applications to work with multiple providers through a unified API layer, but it does not make all providers share the same tokenizer. Tokenization and usage calculation are generally performed by the model or provider.

### 4.1. Context Window

The context window is the maximum number of tokens a model can process in a single request, according to the published limit for that model. Input typically includes system instructions, conversation history, the current question, retrieved documents, tool descriptions, and formatting components. The generated output must also fit within the overall limit per the model's rules.

You can sketch a preliminary budget as follows:

```text
Available input budget
  = context limit
  - budget reserved for the answer
  - instructions and message structure
  - conversation history
  - documents, schemas, and tool descriptions
```

This is a mental model for allocating a budget; exact limits and accounting rules must be checked against the model/provider documentation. If a prompt exceeds the limit, the request may be rejected, truncated, or fail depending on the integration. You should not wait until the provider returns an error to handle it.

### 4.2. Cost and Latency

Many services bill input and output per token, with unit prices that can differ by model. A long prompt increases input tokens; a long answer increases output tokens. Some providers also apply separate pricing for cached prompts, tools, or multimodal data.

Token count can also affect latency because the model has to ingest and process more input, and may subsequently generate more tokens. However, response time also depends on the model, system load, network, generation settings, and provider; you cannot infer exact latency from token count alone.

### 4.3. Conversation History and Prompt Templates

In conversational applications, resending the entire history on every turn causes input token counts to grow over time. A template that looks short in Java code can still produce a long prompt once documents, user data, or history are substituted into variables. You need to evaluate the final rendered content actually sent, not just the raw template string.

For document Q&A applications, the number of retrieved chunks (top-k), the length of each chunk, and overlap directly impact the token budget. Increasing the number of chunks does not always improve quality; long or marginally relevant documents can crowd out the question and critical instructions.

## 5. Tracking Token Usage with Spring AI

After calling `ChatClient`, an application can read metadata from `ChatResponse` to record the usage reported by the provider. The example below illustrates how to retrieve prompt and completion token counts:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class AssistantService {
    private static final Logger log = LoggerFactory.getLogger(AssistantService.class);

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

        var usage = response.getMetadata().getUsage();
        if (usage != null) {
            log.info("promptTokens={}, completionTokens={}, totalTokens={}",
                    usage.getPromptTokens(),
                    usage.getCompletionTokens(),
                    usage.getTotalTokens());
        } else {
            log.debug("Provider did not return usage metadata for this request");
        }

        return response.getResult().getOutput().getText();
    }
}
```

This snippet assumes the application has already configured a provider and `ChatClient.Builder` according to the guide for the Spring AI version in use. `getUsage()` may have no data if the provider or model does not supply usage metadata. Check the exact data types and APIs for your project's dependency version; do not substitute estimated token counts into actual usage fields.

Common fields:

- `promptTokens`: input tokens recorded by the provider.
- `completionTokens`: tokens generated for the answer.
- `totalTokens`: total tokens as calculated by the provider.

Field names and breakdown details can vary by version or provider. When comparing two models, record the model name, provider, and measurement timestamp to avoid treating figures from different systems as strictly equivalent.

## 6. Practices for Managing Token Budgets

A practical workflow for a Spring AI application can consist of the following steps:

1. **Identify the target model:** Specify the provider, model, and version. Look up the context limit, output limit, and billing rules in the corresponding documentation.
2. **Build a representative dataset:** Include accented Vietnamese text, English sentences, mixed-language content, proper nouns, terminology, JSON, source code, and long conversations.
3. **Measure on real requests:** Call the model via `ChatClient`, collect usage metadata when available, and compare against the provider's official token counter if pre-call estimation is needed.
4. **Set a budget:** Allocate tokens for the answer, instructions, history, and retrieved documents. Leave headroom for templates or schemas that may evolve.
5. **Trim low-value content:** Remove duplicate history, cap the number of retrieved chunks, summarize older turns, and include only necessary data fields.
6. **Re-measure on changes:** Changing the model, provider, prompt template, tools, or data structure can all change token counts.

For example, an internal assistant might send system instructions, 8 conversation turns, a new question, and 4 document chunks. Counting only the new question would severely underestimate input tokens. You must measure the complete request after all components are assembled.

Some helpful principles:

- Preserve Vietnamese diacritics and original spelling. Do not strip accents or switch languages merely assuming it will save tokens; measure both cost and answer quality.
- Bound history by budget and relevance. You can summarize older turns, while preserving active decisions, entities, and constraints.
- For RAG, select relevant document chunks and avoid sending multiple copies of the same content.
- Use structurally stable prompt templates, and avoid repeating long instructions on every turn if they can be managed at an appropriate level.
- Monitor usage percentiles and costs by feature or request type to spot prompts growing abnormally in size.
- Do not log full prompts or sensitive data just to count tokens. Prefer logging usage metrics, request IDs, and necessary model details.

## 7. Tokens in Multimodal Inputs

With multimodal models, inputs are not limited to text. Images, audio, and video can be converted into internal representations or provider-specific billing units. A high-resolution image, long audio clip, or multi-frame video can consume a substantial budget even when the accompanying text is very short.

Therefore, a text token counter is not enough to estimate all multimodal requests. When using multimodal capabilities through Spring AI, consult the model/provider documentation on how image, audio, and video inputs are accounted for, and monitor actual usage if metadata supports it.

## 8. Check Your Understanding

Suppose a Spring Boot application sends a Vietnamese question to a model, along with chat history and three retrieved document chunks. The question itself is only two lines long, yet the provider reports higher input tokens than expected.

When analyzing this, check step by step:

- Which system messages, history, documents, schemas, or tool descriptions are included in the complete prompt?
- Are Vietnamese segments, proper nouns, and technical terms being split into many pieces by the tokenizer?
- Is there duplicate content, excess whitespace, or unnecessary JSON fields?
- Do the usage numbers come from the exact model/provider currently running?
- If the model was changed, did the tokenizer and usage accounting change?

You cannot diagnose the cause from the visible length of the question alone. Cross-check the constructed request content, usage metadata, and model documentation.

## Conclusion

Tokens are the representation units of input and output that an LLM processes. The tokenizer determines how text is split into pieces and mapped to token IDs; therefore, token counts depend on the language, writing style, content, and specific model. With Spring AI, manage budgets across the entire prompt, track usage from `ChatResponse` when supported by the provider, and test with real Vietnamese data before estimating costs or context limits.
