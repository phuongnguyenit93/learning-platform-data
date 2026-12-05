# Tokens Differ from Characters and the Impact of Document Language

When splitting documents for a Retrieval-Augmented Generation (RAG) system, a key question is how many tokens each chunk should contain. A token is not synonymous with a character, byte, word, or syllable. Language models process text as a sequence of tokens produced by their tokenizer; the same passage can be represented by different numbers of tokens depending on the model, tokenizer, and language. Therefore, splitting documents by a fixed character count does not guarantee that a chunk stays within the embedding model's input limit or fits within the context the chat model can handle.

In **SPRING_AI_RAG**, the pipeline typically reads documents, normalizes content, splits into chunks, generates embeddings, stores them in a vector store, and retrieves chunks to augment the prompt. Chunking quality directly affects the ability to find the right passage, the amount of context passed to the model, latency, and cost. Document language also affects token counts, because tokenizers are trained on different data distributions and writing systems. This lesson explains how to understand tokens, how language changes token length, and how to choose, measure, and test chunk sizes for multilingual data.

## 1. Tokens Are the Units of a Tokenizer

A tokenizer converts text into a sequence of units that a model can process. Depending on its design, a token can correspond to a single character, part of a word, a short word, punctuation, whitespace attached to a word, or a common character sequence. Tokenizers do not necessarily split text along human-perceived word boundaries.

Illustrative example:

```text
Text:       Retrieval-Augmented Generation helps find documents.

Characters: Counts visible characters in the string.
Words:      Counts units according to linguistic convention.
Tokens:     Splits according to the specific tokenizer's vocabulary and rules.
```

A long or rare word may be split into multiple tokens. A frequently occurring phrase may be represented by fewer tokens. Punctuation, numbers, URLs, source code, emoji, and identifier strings may also be split differently than expected by eye.

Therefore, there is no fixed rule like "one token equals four characters" that holds across all texts and all models. Approximate ratios can sometimes be useful for rough estimates, but they cannot replace counting with the appropriate tokenizer when you need to guarantee input limits or estimate costs.

## 2. Why Does the Same Text Have Different Token Counts?

Tokenizers have their own vocabularies and algorithms. Different tokenizers can split the same word into different pieces. One tokenizer may keep a common word as a single token, while another splits it into several parts. Updating a model or switching providers can also change how tokens are counted.

Several factors commonly change token counts:

- **Word and phrase frequency:** sequences common in training data often have shorter representations than rare sequences.
- **Word length and morphology:** compound words, technical jargon, proper nouns, and abbreviations may be split into multiple pieces.
- **Punctuation and formatting:** Markdown, tables, JSON, XML, URLs, and source code have different token distributions than ordinary prose.
- **Digits and identifiers:** serial numbers, UUIDs, order IDs, or random character strings are usually not compressed into a single token.
- **Unicode and normalization:** accented characters can be represented as a single precomposed code point or a base character combined with a diacritic; tokenizers and normalization steps may treat the two forms differently.
- **Language and script:** languages with different writing systems, spacing, and character distributions exhibit different tokenization characteristics.

Keep in mind that a token count belongs to a specific text-and-tokenizer pair. When changing the chat model or embedding model, re-measure with the corresponding tokenizer instead of reusing an old conversion factor.

## 3. How Does Document Language Affect Tokens?

### English and Space-Delimited Languages

In English, spaces generally separate words, yet a tokenizer can still split a word into multiple tokens. Compound words, uncommon inflections, technical names, and suffixed words can produce more tokens than short, common words. Source code or API documentation mixed into prose also changes token density.

Consequently, counting words by splitting on spaces is only a text statistic. It does not tell you the exact number of tokens the model will receive.

### Vietnamese

Vietnamese typically writes syllables separated by spaces, while a single word may consist of multiple syllables. For example, the phrase "hệ thống quản lý dữ liệu" has five space-separated units, though semantic word counts may differ. A tokenizer does not necessarily treat each space-separated syllable as one token; an accented syllable may be represented as one or multiple tokens depending on the vocabulary.

Vietnamese also uses many tone marks and diacritics. You must ensure the pipeline reads and normalizes Unicode consistently, preserving Vietnamese diacritics without accidentally corrupting text encoding. Two strings that render identically may have different Unicode representations, such as precomposed characters versus base characters with combining marks. Unicode normalization can make data consistent, but you must verify it does not alter content or identifiers that need to remain exact.

For instance, the strings "tài liệu", "tai lieu", and an encoding-corrupted string are not the same text to a tokenizer. Stripping diacritics to reduce tokens can change meaning, cause proper-noun confusion, or degrade retrieval quality. Do not strip Vietnamese diacritics as a chunk optimization trick.

### Languages That Do Not Delimit Words With Spaces in the Same Way

Chinese and Japanese represent text differently from English. Spaces may not appear between word units in the familiar way, and a short sequence of characters can carry dense semantic information. Counting words by whitespace is therefore even less reliable. Tokenizers trained for these languages may split text by character, character cluster, or subword unit depending on the vocabulary.

Languages using other scripts, mixed-language text, and content containing emoji can also have markedly different token-to-character ratios. Do not take measurement results from an English corpus and extrapolate an appropriate chunk size for a Vietnamese, Japanese, or Chinese corpus.

### Multilingual Documents and Mixed Content

A technical document might mix Vietnamese, English, Java class names, SQL statements, URLs, and Markdown tables. These segments have different token distributions. If you use a fixed character limit, a chunk containing heavy source code or URLs may exceed the token limit despite having the same character count as a prose paragraph.

For multilingual knowledge bases, measure token counts by language and document type. At a minimum, group prose, source code, tables, structured data, and mixed-content documents to understand the real distribution.

## 4. Tokens Affect Chunk Size and Model Limits

Chunks must satisfy multiple constraints simultaneously:

1. **Embedding model input limit:** a chunk's text must fit within the token limit accepted by the embedding model.
2. **Chat model context budget:** retrieved chunks, system prompt, user question, instructions, conversation history, and expected response must all fit within the context window.
3. **Retrieval quality:** a chunk must contain enough content to express a complete idea, yet not be so long that unrelated topics get mixed together.
4. **Cost and latency:** large chunks increase embedding tokens and prompt tokens; small chunks increase the number of vectors, metadata entries, and candidates to rank.

The context window limit is not a budget dedicated exclusively to RAG documents. For example, if a model has a 16,000-token context window, you cannot simply put 16,000 tokens of documents into the prompt. You must reserve space for the system prompt, question, history, instructions, source metadata, and answer. Furthermore, the embedding model has its own input limit, which may be much lower than the chat model's context window.

A simple budgeting formula:

\[
T_{docs} = T_{context} - T_{system} - T_{history} - T_{question} - T_{instructions} - T_{answer} - T_{margin}
\]

Where:

- (T_{docs}) is the maximum total tokens allocated to retrieved chunks.
- (T_{context}) is the context limit of the chat model in use.
- The remaining terms are the budgets for prompts, questions, history, answers, and safety margin.

If you retrieve (k) chunks of roughly equal size, you can estimate the average budget per chunk as (T_{docs}/k). This is only an estimate; the actual token count must be measured on the fully assembled prompt because metadata, delimiters, and citations also consume tokens.

## 5. Do Not Confuse Embedding Model Tokens With Chat Model Tokens

A RAG pipeline typically uses an embedding model to encode chunks and queries, then uses a chat model to generate answers. The two models may use different tokenizers and have different input limits.

This creates two separate checks:

- During ingestion, chunks must fit the embedding model's tokenizer and input limit.
- During generation, the selected set of chunks must fit the chat model's tokenizer and context budget.

For example, a chunk may fit within the embedding model's limit, yet when combined with the system prompt, history, and other chunks, push the prompt past the chat model's limit. Conversely, a passage might fit within the chat model's context window while exceeding the embedding model's input limit during ingestion.

Therefore, do not store a single `token_count` field and treat it as exact for every model. If you need to track it, explicitly record the model/tokenizer or version used for the calculation, such as `embedding_token_count` alongside the embedding model name. Generation prompt token counts should be measured at prompt-assembly time using the corresponding chat model's tokenizer.

## 6. Choosing Chunk Size Based on Real Data

There is no single optimal chunk size for every document corpus. Chunks that are too small can detach headings from explanations, separate conditions from exceptions, or break references in tables. Chunks that are too large can include unrelated ideas, lower retrieval precision, and waste prompt tokens.

Start from the characteristics of your documents and expected questions:

| Content Type | Risk When Chunks Are Too Small | Risk When Chunks Are Too Large |
|---|---|---|
| Policies, procedures | Separates conditions and exceptions from rules | Mixes multiple unrelated clauses |
| Technical docs | Breaks relationship between description and example | Packs too many topics into one result |
| Source code | Separates a function from its signature or class context | Mixes multiple functions and responsibilities |
| Tables | Loses column headers or units | Combines unrelated tables or rows |
| FAQ | Separates question from answer | Combines multiple distinct questions |
| Multilingual text | Cuts mid-phrase or mid-sentence | Crowds multiple languages and topics into the same chunk |

Preserve document structure before applying token limits: split by headings, sections, paragraphs, table rows, or function boundaries first; only then merge overly small units or split overly long ones. This yields more meaningful chunks than slicing text at an arbitrary character offset.

### What Role Does Overlap Play?

Overlap is content repeated between two adjacent chunks. It can preserve context when a chunk boundary falls in the middle of an explanatory passage. However, excessive overlap increases the number of tokens embedded, vector store size, and the risk of retrieving multiple near-duplicate chunks.

For example, if a section is 900 tokens and split into two chunks, you can retain the tail of the first chunk at the start of the second. Overlap levels should be evaluated on a real question set; do not assume a fixed percentage fits every language and document type. For documents with clear headings or section boundaries, preserving heading metadata and structure is often more helpful than increasing overlap significantly.

## 7. Using TokenTextSplitter in Spring AI

Spring AI provides `TokenTextSplitter` as an option for splitting documents using a token-based strategy. This component can be placed in the transform step between a reader and a vector store. APIs and configuration parameters may change across Spring AI versions, so consult the documentation/Javadoc for the exact version declared in your project.

Basic usage example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;

class IngestionService {

    private final VectorStore vectorStore;

    IngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void ingest(List<Document> documents) {
        TokenTextSplitter splitter = new TokenTextSplitter();
        List<Document> chunks = splitter.apply(documents);
        vectorStore.add(chunks);
    }
}
```

This snippet illustrates the reader → splitter → vector store flow. Inspect the `TokenTextSplitter` implementation in your pinned Spring AI version to understand exactly how it estimates tokens, caps chunk sizes, handles separators, and manages metadata. Do not assume every version or every splitter invokes the exact tokenizer of your active provider. If you must strictly guarantee token limits for a specific model, use the matching tokenizer or a verified counter and validate chunks after creation.

A controlled ingestion step should log chunk counts, token count distributions, empty chunks, oversized chunks, and source metadata. If the splitter only provides an approximate estimate, you can run a model-specific counter as a validation step before sending data to the embedding API.

## 8. Measuring Tokens for Multilingual Data

To choose a reliable chunk size, take a representative sample from your actual corpus. The sample should span multiple languages, formats, and content types—not just easy-to-read prose paragraphs.

Recommended measurement workflow:

1. **Stratified sampling:** pick Vietnamese documents, English documents, other languages, bilingual docs, source code, tables, and extracted PDFs.
2. **Keep planned text processing intact:** apply the same decoding, Unicode normalization, header/footer removal, and OCR cleanup as the production pipeline.
3. **Measure with the embedding model's tokenizer:** compute token counts for the document units to be embedded.
4. **Measure with the chat model's tokenizer:** construct sample prompts containing system prompt, question, chunks, and citations, then calculate total tokens.
5. **Inspect distributions rather than averages alone:** track median, p90, p95, and maximum values to spot high-token-density text groups.
6. **Test multiple chunk configurations:** compare sizes, overlaps, and structure-preservation strategies on the same document set.
7. **Evaluate quality:** measure ability to retrieve the right chunk, context completeness, citation rate, and limit-exceeded errors.

An example tracking table might look like:

| Document Group | Avg Characters / Chunk | Embedding Tokens p50 | Embedding Tokens p95 | Chat Tokens p95 | Notes |
|---|---:|---:|---:|---:|---|
| Vietnamese | Measure on corpus | Measure on corpus | Measure on corpus | Measure on actual prompt | Watch diacritics and syllable spacing |
| English | Measure on corpus | Measure on corpus | Measure on corpus | Measure on actual prompt | May mix technical terms and code |
| Source code | Measure on corpus | Measure on corpus | Measure on corpus | Measure on actual prompt | Symbols and identifiers |
| Tables/JSON | Measure on corpus | Measure on corpus | Measure on corpus | Measure on actual prompt | Keys, delimiters, numbers, and values |
| Bilingual | Measure on corpus | Measure on corpus | Measure on corpus | Measure on actual prompt | Mixed token distribution |

Do not fill the table with guessed estimates and treat them as hard limits. Values must come from your active tokenizer and production dataset. If you cannot access the provider's tokenizer, use a provider-recommended counter or a conservative estimate, then verify via API responses and monitor for input-too-long errors.

## 9. Example: Same Character Limit, Different Chunk Token Counts

Suppose a pipeline cuts every document into segments of at most 1,000 characters. An English chunk with common words and short sentences may produce fewer tokens than a chunk of the same character length containing class names, URLs, JSON, or rare terminology. An accented Vietnamese chunk, a Japanese passage, or a code snippet can also have different token-to-character ratios. Exact counts depend on the tokenizer, so you cannot draw conclusions from character count alone.

This leads to two scenarios:

- **Chunk exceeds token limit despite short character length:** the embedding request is rejected or the input gets truncated. If truncated silently, the trailing content may vanish while the pipeline assumes full ingestion succeeded.
- **Chunk is very short in tokens despite long character length:** the chunk may contain many Unicode characters or long serialized strings with sparse semantic content; splitting further by characters can destroy structure without helping retrieval.

Thus, a character cap can act as a secondary guardrail against pathological text, but token limits must be measured independently. Inspect both the largest chunk and the full chunk distribution rather than checking a single example.

## 10. Impact on Cost and Retrieval Quality

Chunk size impacts cost across multiple stages:

- **Embedding:** the number of tokens sent to generate vectors affects embedding service cost or quota. Overlap increases repeated text that must be embedded.
- **Storage:** smaller chunks typically increase vector counts, IDs, and metadata; larger chunks reduce record counts, though each record carries more content.
- **Retrieval:** large chunks can bring unrelated information into top-k; small chunks may require retrieving more results to assemble sufficient context.
- **Generation:** total tokens across chunks, citations, and prompts drive chat model cost and latency.
- **Evaluation:** many overlapping chunks can reduce result diversity and force rerankers to process redundant content.

Do not optimize cost solely by shrinking chunk size or top-k. Simultaneously evaluate recall of relevant sources, answer accuracy, citation rate, latency, and token consumption. A cheaper configuration that drops a critical condition from a document can increase rework costs or cause business errors.

## 11. Common Mistakes When Handling Tokens and Languages

- **Treating tokens as characters or words:** leads to misestimating model limits.
- **Using the chat model's tokenizer to check embedding input:** the two models may have different vocabularies and limits.
- **Applying one character-to-token ratio across all languages:** ignores differences in language, script, formatting, and technical content.
- **Stripping Vietnamese diacritics to save tokens:** alters meaning, proper nouns, and search accuracy.
- **Inconsistent Unicode normalization:** creates mismatched content or identifier keys between ingestion and querying.
- **Measuring only average tokens:** misses extreme outliers or high-token-density document groups.
- **Failing to budget for prompts and answers:** causes total context to exceed limits even when individual chunks are valid.
- **Assuming splitters always use the provider's tokenizer:** can cause discrepancies between estimates and actual requests.
- **Increasing overlap excessively:** raises embedding costs and creates many near-duplicate results.

## 12. Practical Workflow for Multilingual Document Repositories

When designing or tuning document chunking, follow this sequence:

1. Identify your actual embedding model and chat model, including versions, tokenizers, and input limits.
2. Collect a representative document sample covering every language, format, and content type.
3. Normalize encoding and Unicode consistently, preserving diacritics and meaningful content.
4. Split by document structure first, then apply token limits tailored to the embedding model.
5. Re-measure chunk token counts with the appropriate tokenizer; inspect p95 and maximum chunk sizes.
6. Build sample prompts to verify total tokens under the chat model's tokenizer, reserving budget for history and answers.
7. Test chunk size and overlap configurations on a benchmark question set, including Vietnamese and multilingual queries.
8. Measure retrieval, answer accuracy, citations, latency, and cost before choosing a configuration.
9. Store the chunking strategy version and embedding model in metadata so you can reproduce or re-index on changes.

For Vietnamese data, specifically test cases with diacritics, multi-syllable compound words, proper nouns, interspersed English terms, and OCR-extracted text. For multilingual corpora, evaluate per group rather than relying on a single monolingual question set. A strong configuration is one that preserves meaningful units, stays within model token limits, and performs well on real retrieval data.

## 13. Self-Check

1. Why can character count or word count not replace the token count of a specific tokenizer?
2. Why does Vietnamese, despite having spaces between syllables, still prevent counting tokens by splitting words on spaces?
3. During ingestion, should you check the embedding model's or the chat model's token limit? When assembling the prompt, which limit should you check?
4. Why should you not strip Vietnamese diacritics or apply arbitrary Unicode normalization just to reduce tokens?
5. Besides retrieved chunks, what other components must be included in the chat model's context budget?
6. Why should you monitor p95 and maximum chunk size rather than only average token counts?
