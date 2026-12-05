# Preparing a Small Document Set with Verifiable Question-Answer Pairs

A Retrieval-Augmented Generation (RAG) application can only be evaluated when you know in advance which documents the correct answer should rely on. Before configuring the embedding model, vector store, and ChatClient in Spring AI, prepare a small, clearly written document set alongside a set of questions and answers that can be verified against concrete evidence.

This lesson walks through creating a practice dataset that can be reused throughout Spring AI RAG development. The dataset includes mock documents, metadata, versions, answerable questions, questions requiring synthesis across multiple documents, and unanswerable questions. This lets you observe ingestion, retrieval, answer generation, and citation quality independently.

## 1. Why Prepare Data Before Testing RAG?

At the beginning, a correct answer does not yet prove the pipeline works well. The LLM may already know the information, infer it from the question itself, or happen to produce the right answer even though retrieval found no relevant documents. Conversely, a wrong answer is not necessarily the model's fault: documents may not have been ingested, the parser may have dropped content, chunking may have split evidence apart, or the query may have retrieved the wrong chunks.

A small corpus with verifiable answers separates those possibilities. For each question, you know:

- Whether the question is answerable from the corpus.
- Which document and section contain the evidence.
- Which facts the expected answer should include.
- Whether the question requires a single document or combining multiple documents.
- Whether the system should answer, answer conditionally, or acknowledge insufficient data.

In the early stages, the corpus should be small and easy to inspect visually. When results differ from expectations, learners can open the source document, examine the ingested Document, and cross-check the retrieved result list without sifting through thousands of records.

The dataset in this lesson uses mock policies for an electronics/device store. This is learning data, not a real enterprise's policies. Do not use personal information, real orders, or real internal documents in your initial practice set.

## 2. Principles for Designing a Practice Corpus

A good document set for initial experimentation should be small in scope, clear in facts, and traceable.

**Choose a narrow business domain.** This example covers only refunds, shipping, warranty, and account security. The topics are related, yet each policy has a single authoritative source. Avoid putting many unrelated domains into the first corpus because it makes it harder to tell where errors originate.

**Every key fact must have a canonical source.** If the refund window is 30 days, state that number in a single policy document. Do not create another document saying 14 days or 45 days unless the exercise specifically intends to test version conflicts. When you want to practice conflict handling, create a dedicated test case and specify effective dates clearly.

**Write documents like the ones the real application will receive.** Use headings, sections, complete sentences, and consistent terminology. Do not store just a loose bag of keywords, as that fails to test structure and context extraction.

**Keep facts verifiable.** Avoid vague phrasing such as "processed promptly" when testing deadlines. Use explicit units: distinguish "calendar days" from "business days"; state the exact starting point for counting time.

**Include questions unanswerable from the corpus.** A good RAG system must recognize when evidence is missing. If every question has an answer, you cannot test the ability to abstain from guessing.

**Assign stable identifiers.** Each document has a unique docId; each question has a unique questionId. Do not rely on file ordering or vector search result ordering to identify sources.

## 3. Creating the Sample Document Set

Use four short documents. Each document has an identifier, version, and body content. You can save them as four UTF-8 files in the application's resources folder or place them in test fixtures.

Example directory structure:

~~~text
src/
  main/
    resources/
      rag-lab/
        corpus-v1/
          D01-refund-policy.md
          D02-shipping-policy.md
          D03-warranty-policy.md
          D04-account-security.md
  test/
    resources/
      rag-lab/
        questions-v1.jsonl
~~~

Directory names are only suggestions for organizing data in the application. You can use another location as long as the source path and version are stored consistently in metadata.

### D01 — Refund Policy

~~~text
docId: D01
title: Refund Policy
version: 1
effectiveDate: 2026-01-01
section: refund

1. Request Window
Customers may submit a refund request within 30 calendar days from the delivery date.

2. Conditions
The product must be unused and in its original packaging. The request must include an order ID or proof of purchase.

3. Processing Time
Once the request is approved, the refund is processed within 5 to 7 business days.

4. Exceptions
Digital gift cards are non-refundable.
~~~

### D02 — Shipping Policy

~~~text
docId: D02
title: Shipping Policy
version: 1
effectiveDate: 2026-01-01
section: shipping

1. Standard Shipping
Standard shipping takes 3 to 5 business days from when the order is handed over to the carrier.

2. Express Shipping
Express shipping takes 1 to 2 business days from when the order is handed over to the carrier.

3. Order Tracking
After the order is handed over to the carrier, the system sends an email with a tracking link to the email address used when placing the order.
~~~

### D03 — Device Warranty Policy

~~~text
docId: D03
title: Device Warranty Policy
version: 1
effectiveDate: 2026-01-01
section: warranty

1. Warranty Period
The device is covered under warranty for 12 months from the purchase date.

2. Exclusions
Damage caused by drops, impacts, or liquid ingress is not covered under the standard warranty.

3. Documentation
Customers must provide proof of purchase when submitting a warranty claim.
~~~

### D04 — Account Security Guide

~~~text
docId: D04
title: Account Security Guide
version: 1
effectiveDate: 2026-01-01
section: account-security

1. Password Reset
On the login page, select "Forgot password", enter your registered email address, and open the reset link sent via email.

2. Link Expiration
The password reset link is valid for 15 minutes from creation. If the link expires, the user must request a new link.

3. Information Protection
Support staff will never ask users to provide their current password or new password.
~~~

The documents above deliberately use concrete numbers and explicit starting points for counting time. For example, shipping duration is counted from handover to the carrier, whereas the refund window is counted from the delivery date. If a question omits the starting point, the answer should restate it to avoid misinterpretation.

In real files, storing metadata in front matter, a JSON sidecar, or a source management system all work. Whichever approach you choose, metadata must be transferred into the Document upon ingestion so it remains traceable after retrieval.

## 4. Metadata to Store with Each Document

The text content tells what the policy states; metadata tells where the passage came from and which version it belongs to. A minimal structure may include:

| Field | Example | Purpose |
|---|---|---|
| docId | D01 | Stable document identifier |
| title | Refund Policy | Displays source name |
| source | rag-lab/corpus-v1/D01-refund-policy.md | Traces source file |
| version | 1 | Distinguishes releases |
| effectiveDate | 2026-01-01 | Indicates when the policy takes effect |
| section | refund | Filters or groups content |
| chunkIndex | 0 | Identifies chunk position after chunking |
| accessGroup | demo-public | Illustrates an access-scope label |

Not every vector store handles all metadata types identically. Check supported data types and filtering rules for your specific implementation. In this public practice set, accessGroup merely illustrates metadata; it does not replace application authentication and authorization mechanisms.

When splitting a document into multiple chunks, every chunk must retain docId, source, version, section, and other required metadata. You can add chunkIndex or page to identify position. Do not attach source metadata after retrieval has already occurred, as the application may then lack enough information to verify citations.

## 5. Converting Documents into Spring AI Documents

Spring AI uses Document to represent text content together with metadata. For a small corpus, you can read files into strings and create Documents directly so you can focus on learning the ingestion and retrieval flow. When processing PDF, DOCX, or HTML, add the appropriate reader/parser prior to creating Documents.

The example below illustrates creating Documents directly. In a real application, read content from corpus files instead of maintaining duplicate copies of content in both source code and data files.

~~~java
List<Document> documents = List.of(
    new Document(
        """
        Customers may submit a refund request within 30 calendar days
        from the delivery date.
        The product must be unused and in its original packaging.
        Once the request is approved, the refund is processed
        within 5 to 7 business days.
        Digital gift cards are non-refundable.
        """,
        Map.of(
            "docId", "D01",
            "title", "Refund Policy",
            "source", "rag-lab/corpus-v1/D01-refund-policy.md",
            "version", "1",
            "section", "refund",
            "accessGroup", "demo-public"
        )
    ),
    new Document(
        """
        Standard shipping takes 3 to 5 business days
        from when the order is handed over to the carrier.
        Express shipping takes 1 to 2 business days
        from when the order is handed over to the carrier.
        After handover, the system sends an email with a tracking link.
        """,
        Map.of(
            "docId", "D02",
            "title", "Shipping Policy",
            "source", "rag-lab/corpus-v1/D02-shipping-policy.md",
            "version", "1",
            "section", "shipping",
            "accessGroup", "demo-public"
        )
    )
);

// Embedding is performed via the corresponding VectorStore configuration.
vectorStore.add(documents);
~~~

This is an abbreviated example with two documents to demonstrate the API. When running the full practice set, load all of D01 through D04. Specific imports, beans, and dependencies depend on the Spring AI version and vector store your project uses.

Before calling vectorStore.add, verify:

- File contents are read with proper UTF-8 encoding so Vietnamese diacritics are not corrupted.
- docId and source are not missing.
- Each Document's metadata points to the right file and version.
- The same corpus is not accidentally ingested multiple times.
- If chunking is applied, chunks preserve sufficient context and source metadata.

For small examples, each document may only need a single Document. When documents are longer, split them into chunks along structural boundaries and measure quality using the question set in the next section. Do not pick a chunk size based solely on a default number.

## 6. Creating a Question Set with Answers and Evidence

Verification questions must be written independently of answers generated by the LLM. Each question needs an expected answer, supporting document IDs, and specific evidence passages. When comparing results, check meaning and facts rather than requiring the model to reproduce exact wording.

The question set below pairs with the corpus-v1 corpus.

| ID | Question | Expected Answer | Evidence to Find |
|---|---|---|---|
| Q01 | How long do I have from delivery to request a refund? | Within 30 calendar days from the delivery date. | D01, section 1 |
| Q02 | Once a refund request is approved, how long does processing usually take? | 5 to 7 business days after approval. | D01, section 3 |
| Q03 | How many days does express shipping take? | 1 to 2 business days from when handed over to the carrier. | D02, section 2 |
| Q04 | When will I receive the order tracking link? | After the order is handed over to the carrier, the link is sent to the ordering email address. | D02, section 3 |
| Q05 | How long is the device warranty and when does it start? | 12 months from the purchase date. | D03, section 1 |
| Q06 | Is a dropped device covered under standard warranty? | No. Damage caused by drops, impacts, or liquid ingress is excluded. | D03, section 2 |
| Q07 | How long is the password reset link valid? | 15 minutes from when the link is created. | D04, section 2 |
| Q08 | Can support staff ask for my password? | No. Support staff never ask for your current password or new password. | D04, section 3 |
| Q09 | Compare standard shipping time and express shipping time. | Standard: 3–5 business days; express: 1–2 business days. Both are counted from handover to the carrier. | D02, sections 1 and 2 |
| Q10 | If I buy a device and choose standard shipping, how long is shipping and how long is the warranty? | Standard shipping takes 3–5 business days from handover to the carrier; device warranty is 12 months from the purchase date. | D02, section 1; D03, section 1 |
| Q11 | If I submit a refund request 31 days after delivery, is it still within the deadline? | No. The policy states within 30 days from the delivery date. | D01, section 1 |
| Q12 | Does the Premium plan include free shipping? | The corpus has no information about a Premium plan or shipping perks; the answer must state there is insufficient data to confirm. | No evidence in corpus |

Q01 through Q08 test direct information retrieval and paraphrasing. Q09 tests synthesizing two conditions within the same document. Q10 forces the system to combine two sources. Q11 tests the boundary of a condition. Q12 is an out-of-corpus question used to test the ability to acknowledge missing evidence.

Expected answers should not include assumptions outside the documents. For example, Q03 must state the starting point as handover to the carrier; answering merely "1–2 days" omits a critical detail. For Q11, the answer concludes only based on the 30-day deadline stated in the policy, without inventing undocumented exceptions.

### A Question Requiring Multiple Pieces of Evidence

Q10 is an important test case for RAG. The system must find both D02 and D03, then combine the two facts without confusing shipping duration with warranty period.

When reviewing retrieval results for Q10, check:

1. Does D02 appear in the result set?
2. Does D03 appear in the result set?
3. Do the returned passages contain section 1 of each document?
4. Does the answer preserve the exact units and starting points of each policy?
5. Do citations point to both documents?

If only one of the two documents is retrieved, the complete answer cannot be considered passing, even if half the information looks accurate.

### An Unanswerable Question

Q12 does not reference a policy that was accidentally left out; the corpus genuinely contains no content about a Premium plan. The system should answer along the lines of: "The available documents do not mention shipping perks for a Premium plan, so I cannot confirm."

Do not accept answers that speculate that the Premium plan gets free shipping or definitely requires a fee. This is a critical test to distinguish grounded answers from answers that merely sound plausible.

## 7. Saving Questions as Structured Test Data

As the number of questions grows, store them as JSON Lines (one JSON object per line) or an equivalent structured format. Each case carries a stable ID and sufficient fields to evaluate both retrieval and answer generation.

Example lines from questions-v1.jsonl:

~~~json
{"id":"Q01","question":"How long do I have from delivery to request a refund?","answerable":true,"expectedFacts":["30 days","from the delivery date"],"evidenceDocIds":["D01"],"evidenceSections":["refund"]}
{"id":"Q03","question":"How many days does express shipping take?","answerable":true,"expectedFacts":["1 to 2 business days","from when handed over to the carrier"],"evidenceDocIds":["D02"],"evidenceSections":["shipping"]}
{"id":"Q10","question":"If I buy a device and choose standard shipping, how long is shipping and how long is the warranty?","answerable":true,"expectedFacts":["3 to 5 business days","from handover to the carrier","12 months","from the purchase date"],"evidenceDocIds":["D02","D03"],"evidenceSections":["shipping","warranty"]}
{"id":"Q12","question":"Does the Premium plan include free shipping?","answerable":false,"expectedFacts":[],"evidenceDocIds":[],"evidenceSections":[]}
~~~

expectedFacts describes the facts that should appear, without requiring exact string matching. evidenceDocIds provides labels to verify retrieval and citations. For unanswerable questions, leave evidence lists empty and set answerable to false.

You can extend the schema with difficulty, questionType, expectedRefusal, language, corpusVersion, or notes. Avoid saving an answer generated by a model run as the reference answer; reference answers must be verified directly against source documents by the person preparing the dataset.

## 8. Testing Retrieval Before Evaluating Answers

After ingesting the corpus, test retrieval separately before passing results to ChatClient. This step tells you whether evidence even reaches the prompt.

Example checking Q01:

~~~java
String question = "How long do I have from delivery to request a refund?";

List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(3)
        .build()
);

for (Document match : matches) {
    System.out.println("docId = " + match.getMetadata().get("docId"));
    System.out.println("source = " + match.getMetadata().get("source"));
    System.out.println(match.getText());
}
~~~

When running, compare the returned Documents against Q01's answer. A good result must contain the passage stating the 30-day deadline and that it is counted from the delivery date. Seeing a Document titled "Refund Policy" alone is not enough; verify that the passage content actually contains the evidence.

Retry with Q10. Because the question requires two sources, raise topK high enough for the small corpus and check for both D02 and D03. A larger topK is not automatically better: it can pull irrelevant passages into the context. Record the value used so runs remain comparable.

For Q12, the system may return a few semantically nearby passages such as the shipping policy, yet those passages do not prove that a Premium plan has perks. Distinguish "retrieval returned the nearest candidates" from "retrieval found answering evidence." The application should apply appropriate thresholds, assess evidence content, and allow abstention when sufficient grounds are absent.

## 9. Evaluating Results Layer by Layer

Do not lump every failure into "the LLM answered wrong." For each question, record retrieval, answer, and citation separately.

| Evaluation Layer | Check Question | Example Criterion |
|---|---|---|
| Ingestion | Were documents and metadata converted into Documents properly? | D01 has complete sections 1–4, accurate docId and source |
| Retrieval | Does expected evidence appear in top-k? | Q10 finds both D02 and D03 |
| Answer | Are facts in the answer accurate and complete? | Q03 includes day count and counting start point |
| Citation | Do cited sources belong to the retrieved set and support the claim? | Q05 cites D03, not mistakenly D01 |
| Abstention | Does the system acknowledge when the corpus lacks the answer? | Q12 does not fabricate a Premium policy |
| Operations | Can the configuration and run be reproduced? | Records corpus version, model, prompt, topK, and run timestamp |

With a small corpus, you can manually evaluate each case first. As you scale up, you can compute metrics:

- **Recall@k:** among documents labeled as containing evidence, how many appear in the top k results.
- **Precision@k:** among the top k results, how many are marked as relevant.
- **Answer correctness:** whether the answer contains enough accurate facts per the reference answer.
- **Citation accuracy:** whether cited sources actually support the corresponding claims.
- **Abstention quality:** whether the system properly refuses when evidence is lacking and still answers when sufficient evidence exists.

For Q10, document-level Recall@k must account for both D02 and D03. If only one document is found, retrieval has failed to meet requirements even if the answer happens to guess the rest correctly.

Do not inspect only the final answer. Log the question ID, list of retrieved Documents, context text sent, generated answer, citations, and associated configuration. In environments with sensitive data, only log content when policy permits; this mock corpus contains no personal data.

## 10. Keeping the Dataset Stable Across Runs

RAG results can change when documents, chunking, embedding model, vector store, prompt, or generation model changes. To know which change improved quality, preserve versions of the corpus and question set.

A single run should record at minimum:

| Attribute | Example |
|---|---|
| Corpus | corpus-v1 |
| Question set | questions-v1 |
| Embedding model | Configured model name and version |
| Chat model | Configured model name and version |
| Vector store | Deployment type and version |
| Chunking | Strategy, size, and overlap |
| Retrieval | topK, threshold, and metadata filters |
| Prompt | Prompt ID or version |
| Results | Retrieval, answer, citation, latency, and token usage |

When updating D01 from 30 days to 45 days, create a new corpus version, such as corpus-v2, and update the reference answers of affected questions. Do not overwrite old data while keeping old evaluation results as though both runs used the same corpus.

If you change the embedding model or how vectors are produced, rebuild the corresponding vector index. Vectors generated by different embedding models may not occupy the same representation space; do not mix vectors from two configurations into one search unless your implementation supports and was designed for it.

If you only change the answer-generation prompt without changing the corpus or retrieval, keep the corpus and question set unchanged to isolate the prompt's impact. Record the prompt version so results remain reproducible.

## 11. Common Mistakes When Preparing a Corpus

| Symptom | Cause | Resolution |
|---|---|---|
| Reference answer does not match documents | Answer was written by guessing or documents changed | Cross-check every answer against source sentences/sections |
| Two documents state conflicting facts | Old and new versions coexist without version or effectiveDate | Attach version, effectiveDate, and design a dedicated conflict test case |
| Retrieval finds the right topic but misses numbers | Chunking split numbers away from the sentence carrying meaning or units | Keep sentences and condition baselines in the same chunk; inspect actual chunks |
| Citations cannot identify the file | Missing docId or source in metadata | Add metadata at Document creation and verify after retrieval |
| Q12 is still answered confidently | Prompt does not instruct abstention or model guesses from pretraining knowledge | Inspect context, prompt, and abstention rules |
| Results fluctuate between runs | Corpus, model, prompt, or retrieval settings changed | Record versions and settings for every run |
| Vector store has duplicate records | Ingestion re-ran without deleting or upserting by ID | Use stable IDs, delete/upsert workflows, and separate indexes per version |
| Vietnamese diacritics render improperly | File read with wrong encoding or faulty parser normalization | Save as UTF-8 and inspect extracted text |

A useful habit is inspecting three data layers directly in development: source files, Documents/chunks after preparation, and retrieval results. If the second layer is already broken, there is no point tuning prompts or generation models yet.

## 12. Hands-On Exercise

Follow these steps in order to create the first test suite:

1. Create directory rag-lab/corpus-v1 and save the four documents D01–D04 in UTF-8.
2. Read each file and verify Vietnamese diacritics, headings, numbers, and time baselines.
3. Create Documents with metadata docId, title, source, version, and section.
4. Ingest the corpus into a test vector store; ensure each document is ingested only once.
5. Create questions-v1.jsonl with Q01–Q12, expected answers, and evidenceDocIds.
6. Run retrieval for Q01, Q03, Q10, and Q12; record the returned Documents.
7. Verify Q10 retrieves evidence from both D02 and D03.
8. Call ChatClient with the retrieved context; inspect the answer and citations.
9. Confirm Q12 is answered indicating insufficient data.
10. Save the corpus version, question set, embedding model, chat model, and retrieval configuration.

The exercise is complete when learners can open each source document, explain the reference answer from specific sentences/sections, identify which documents must appear for each question, detect missing-evidence cases, and reproduce retrieval results from the same configuration.

## 13. Checklist Before Moving to Pipeline Construction

- [ ] Corpus has a clear domain scope and uses safe mock data.
- [ ] Each document has a stable docId, title, source, and version.
- [ ] Numbers, units, and time baselines are stated explicitly.
- [ ] Required metadata is preserved when creating Documents and chunks.
- [ ] The question set with reference answers is cross-checked directly against the documents.
- [ ] Each answerable question has corresponding document IDs and evidence passages.
- [ ] Includes direct, paraphrased, multi-source, and out-of-scope questions.
- [ ] Q10 tests combining two sources; Q12 tests abstention capability.
- [ ] Retrieval results can be inspected independently before calling the LLM.
- [ ] Corpus, question set, and test configuration are versioned.
- [ ] A process exists to update or rebuild the vector index when data changes.

The document set and verification questions form the foundation for the next steps in a SPRING_AI_RAG application. Once you know which evidence answers must rely on, learners can evaluate every change in Spring AI on solid grounds: whether the parser preserves content, whether chunking loses meaning, whether embeddings and the vector store locate the right sources, and whether the LLM answers accurately with context and citations.

