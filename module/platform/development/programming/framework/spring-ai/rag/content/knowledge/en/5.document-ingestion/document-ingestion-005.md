# Reading HTML with Selectors to Exclude Menus and Irrelevant Content

## Why Filter HTML Before Feeding It into RAG?

HTML pages typically contain substantial content outside what a reader needs: navigation bars, menus, breadcrumbs, sidebars, ads, newsletter prompts, related-articles blocks, share buttons, and footers. If you feed the entire page text into a RAG pipeline, these sections consume extra tokens, dilute embeddings, and cause the retriever to return passages that fail to answer the question.

For example, suppose a user asks "What are the steps to reissue an API key?". The documentation page may contain the main guide, a menu listing dozens of topics, a "latest articles" block, and a footer. If those parts are ingested alongside the main content, the embedding model may represent the whole page across many unrelated topics. When chunked, menus or footers can also repeat across multiple segments and appear frequently in search results.

In Retrieval-Augmented Generation (RAG) applications, the HTML reading step must pinpoint the right content area, strip UI boilerplate, and convert the remainder into traceable text. Spring AI uses `Document` to carry content along with metadata through chunking, embedding, and vector store persistence. Consequently, filtering HTML cleanly upfront improves data quality across the entire pipeline.

This lesson belongs to the **SPRING_AI_RAG** module, which focuses on building RAG applications with Spring AI—from document loading and splitting to retrieval, context augmentation, answer evaluation, source citation, data protection, pipeline observability, and cost optimization.

## HTML Processing Flow in a RAG Pipeline

HTML collection and parsing can be separated into steps with clear responsibilities:

1. **Fetch the page:** download HTML from an allowed source, validate the URL, and enforce timeouts and response size limits.
2. **Parse structure:** use an HTML parser to build a DOM tree queryable via CSS selectors.
3. **Select content region:** locate a root element such as main article, article, or a website-specific selector.
4. **Remove irrelevant content:** strip menus, global headers, footers, sidebars, ads, related links, and unnecessary elements.
5. **Extract and normalize:** convert cleaned content into text; handle tables, links, source code, and heading structure separately when needed.
6. **Create Document:** attach title, source URI, section location, and other metadata.
7. **Chunk and index:** split Documents into chunks, generate embeddings, and store them in the vector store.

~~~mermaid
flowchart TD
    A[Allowed source URL] --> B[Fetch HTML with limits]
    B --> C[Jsoup parses DOM]
    C --> D[Select content root by selector]
    D --> E[Remove menus, sidebars, ads, and boilerplate]
    E --> F[Extract text and structure]
    F --> G[Create Spring AI Document and metadata]
    G --> H[Split into chunks]
    H --> I[Embedding]
    I --> J[(VectorStore)]
~~~

An HTML parser processes document structure; it does not decide on its own which parts hold business value. Selectors and cleaning rules must be tailored to each source type. A selector that works for a technical documentation site may fail for a blog or another documentation portal.

## CSS Selectors for Selecting and Excluding Elements

CSS selectors locate elements by tag name, class, ID, attributes, and relationships between elements. Common patterns include:

| Selector | Meaning |
|---|---|
| `main` | The main element |
| `article` | The article element |
| `main article` | Article located inside main |
| `#content` | Element with ID content |
| `.article-body` | Element with class article-body |
| `nav, footer, aside` | Elements matching any of the selectors |
| `[aria-hidden=true]` | Elements with attribute aria-hidden equal to true |
| `a[href]` | Links having an href attribute |
| `div.related-posts` | Div with class related-posts |

Prefer selecting the main content region with narrow, meaningful selectors. For instance, `main article` is generally safer than `body`, because `body` encompasses nearly the entire UI. For websites with custom layouts, use stable IDs or classes such as `#documentation-content` or `.manual-article`.

Also distinguish between content-root selectors and exclusion selectors. The first defines what to keep; the second defines what to remove inside the selected region.

For example, a page structure might look like this:

~~~html
<body>
  <header class="site-header">
    <nav class="global-nav">...</nav>
  </header>
  <div class="breadcrumb">...</div>
  <main>
    <article class="documentation">
      <h1>Managing API Keys</h1>
      <div class="article-body">
        <p>Main guide content...</p>
      </div>
      <aside class="related-posts">...</aside>
    </article>
  </main>
  <footer class="site-footer">...</footer>
</body>
~~~

With this structure, you can select `main article.documentation` as the root region, then exclude `aside.related-posts` and other non-content elements. Selecting `body` and deleting only a few elements makes it easy to miss new menus or widgets added to the site later.

## Parsing HTML with Jsoup

Jsoup is a Java library for parsing HTML, traversing the DOM, and querying elements with CSS selectors. You can use Jsoup inside a custom loader and then construct Spring AI `Document` objects to continue the pipeline.

The example below accepts already-downloaded HTML and a verified source URI. Network fetching is separated so allowlists, timeouts, size limits, and redirect controls can be enforced before the parser sees the data.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.jsoup.Jsoup;
import org.jsoup.nodes.Element;
import org.springframework.ai.document.Document;

public class HtmlDocumentExtractor {

    public Document extract(
            String html,
            String sourceUri,
            String contentSelector,
            String excludeSelector) {

        org.jsoup.nodes.Document page = Jsoup.parse(html, sourceUri);

        Element root = page.selectFirst(contentSelector);
        if (root == null) {
            throw new IllegalArgumentException(
                    "Content region not found: " + contentSelector);
        }

        Element content = root.clone();

        for (Element unwanted : content.select(excludeSelector)) {
            unwanted.remove();
        }

        String text = content.text().trim();
        if (text.isBlank()) {
            throw new IllegalArgumentException(
                    "Content region is empty after cleaning");
        }

        Element canonical = page.selectFirst(
                "link[rel=canonical][href]");

        String canonicalUri = sourceUri;
        if (canonical != null && !canonical.absUrl("href").isBlank()) {
            canonicalUri = canonical.absUrl("href");
        }

        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("title", page.title());
        metadata.put("source_uri", canonicalUri);
        metadata.put("content_selector", contentSelector);
        metadata.put("ingestion_type", "html");

        return new Document(text, metadata);
    }
}
~~~

Usage:

~~~java
String contentSelector = "main article.documentation";
String excludeSelector = String.join(", ",
        "script",
        "style",
        "noscript",
        "template",
        "nav",
        "aside",
        ".breadcrumb",
        ".pagination",
        ".cookie-banner",
        ".advertisement",
        ".related-posts",
        ".social-share",
        "[hidden]",
        "[aria-hidden=true]"
);

Document document = extractor.extract(
        html,
        verifiedSourceUri,
        contentSelector,
        excludeSelector
);
~~~

In the example, the method clones the content element before removing children so the original DOM stays intact. The exclusion selector then strips unwanted elements from the clone. Text extraction occurs only after cleaning so menu or ad text never enters the Document.

The selector names in the example apply only to websites with a matching structure. Do not apply one fixed exclusion list to all sources. For example, a `nav` tag might be a global menu on one website yet hold a useful table of contents on another. Configure rules per source and inspect actual extraction output.

## Choosing the Content Root Properly

Choosing the wrong content root is the highest-impact mistake. If the selector is too broad, boilerplate slips in. If it is too narrow, articles lose headings, tables, examples, or crucial explanations.

Several strategies:

- **Well-structured documentation pages:** prefer selectors such as `main article`, `.documentation-content`, or `#article-content`.
- **Blog pages:** select `article .post-content` and retain title, publish date, and author in metadata.
- **Product pages:** select description and specification sections, while excluding reviews or recommendations if out of scope.
- **Wiki pages:** select content beneath the title area, preserving heading hierarchy and needed internal links.
- **Multi-template sources:** define separate selector configurations per host or document type.

If a selector finds no content region, mark the document as failed for reprocessing or rule updates. Do not silently fall back to the entire `body`, as that risks ingesting full menus and UI chrome into the vector store.

Some pages have multiple elements matching a selector. If using `selectFirst`, the application captures only the first match. If a page contains multiple articles or content blocks, decide explicitly whether to capture all of them or just one primary block. When extracting multiple regions, create separate Documents or merge them according to traceable rules.

## Building Rules to Exclude Irrelevant Content

Elements to exclude can be grouped into several categories:

| Group | Example Selectors | Reason to Exclude |
|---|---|---|
| Navigation | `nav`, `.global-nav`, `.sidebar`, `.breadcrumb` | Repeats across many pages and is not part of article content |
| Page chrome | `.site-header`, `.site-footer` | Contains logos, global links, and copyright notices |
| Advertisements | `.advertisement`, `.sponsored`, `.ad-slot` | Content outside business documentation |
| Secondary widgets | `.related-posts`, `.recommended`, `.social-share` | Can dilute chunk topic focus |
| Interactive/non-text | `script`, `style`, `noscript`, `template` | Not instructional prose for embedding |
| Hidden content | `[hidden]`, `[aria-hidden=true]` | Usually not rendered as visible main content |

Avoid excluding generic class names like `.content`, `.header`, or `.footer` without inspecting the actual DOM. Some articles place a `<header>` inside `<article>` containing the title and valuable author info. Excluding all `header` tags would strip that section. Prefer classes dedicated to page chrome such as `.site-header`.

Exclusion selectors can be managed in per-source configuration:

~~~yaml
app:
  ingestion:
    html:
      sources:
        - host: docs.example.org
          content-selector: "main article.documentation"
          exclude-selector:
            - "nav"
            - "aside"
            - ".breadcrumb"
            - ".related-posts"
            - ".cookie-banner"
            - ".advertisement"
~~~

This is custom application configuration, not default Spring AI properties. A configuration class should map the source list, validate hosts and selectors, and pass approved rules to the extractor.

## Preserving Useful Content Structure

Cleaning HTML does not mean stripping everything except plain paragraphs. A technical documentation page can contain headings, lists, tables, code blocks, and reference links. These structures often carry vital information for RAG.

For headings, preserve titles and hierarchical order so chunks retain context. For example, a paragraph on "Configuring tokens" should keep the parent section name "API Authentication"; otherwise a reader may not know which token type the excerpt refers to.

For tables, calling `text()` can concatenate cell contents into one string, losing row/column associations. Traverse `table`, `tr`, `th`, and `td` to convert tables into Markdown or column-labeled text before putting them into a Document. For source code, preserve whitespace and newlines; avoid normalization steps that corrupt code formatting.

Links also require care. If anchor text carries useful meaning, keep the text. If the target URL is a source needing citation, store the normalized URL in metadata or record it separately. Do not include query strings containing tokens or credentials in extracted text.

Jsoup parses static HTML and does not execute JavaScript like a browser. For Single-Page Applications (SPAs) where content loads only after JavaScript execution, initial HTML may contain only an empty shell. In those cases, use the site's official data API, an approved export source, or a controlled rendering mechanism to obtain the rendered DOM. Do not assume Jsoup will load JavaScript-generated data.

## Fetching HTML Safely Before Parsing

The parser only processes the provided HTML string. If the application fetches user-submitted URLs, the fetch step must enforce independent controls to prevent SSRF and unintended downloads.

A safe fetching workflow should:

- Accept only hosts or domains on an application-managed allowlist.
- Allow only appropriate schemes, typically HTTPS; reject unnecessary schemes.
- Validate DNS and target IP addresses, blocking loopback, link-local, private networks, or cloud metadata addresses unless permitted.
- Re-validate destinations after redirects and cap redirect hops.
- Set connect timeouts, read timeouts, and maximum response sizes.
- Accept only appropriate content types such as `text/html` and handle charsets explicitly.
- Enforce rate limits, page counts, and crawl depth to avoid overloading sources.
- Never forward cookies, `Authorization` headers, or internal credentials to a different domain on redirect.

Even when document sources are pre-configured by administrators, still validate URLs and access permissions before downloading. Never extract selectors, hosts, or target URLs from downloaded HTML and use them to open arbitrary outbound connections.

## Creating Multiple Documents and Chunking

One page may contain several independent sections. For example, a guide page might have sections for "Configuration", "Error Handling", and "Rate Limits". Depending on retrieval needs, the application can create one Document for the whole article and split it, or create a separate Document per section for cleaner section metadata.

When creating Documents, attach metadata such as title, source URI, section path, and document version. After chunking, every chunk must retain source fields so citations can be generated. If a chunk spans multiple sections or pages, metadata must reflect the actual span.

~~~mermaid
flowchart LR
    A[Filtered HTML] --> B[Documents per article or section]
    B --> C[Source and location metadata]
    C --> D[TextSplitter]
    D --> E[Chunks with metadata]
    E --> F[Embedding]
    F --> G[(VectorStore)]
~~~

Chunking should happen after removing boilerplate. Splitting first and filtering later duplicates menus or footers across many chunks and wastes processing. After ingestion, inspect representative chunks to verify they contain complete content, no repeated menus, and intact source metadata.

## Evaluating HTML Filter Quality

Do not judge an extractor solely by whether it runs without throwing exceptions. Compare output content against the source page and measure its impact on retrieval quality.

You can build checks per site template:

| Check | Expected Outcome |
|---|---|
| Content root | Found exactly one content region or the configured count |
| Title | Retained article title and title metadata |
| Boilerplate | No remaining menus, sidebars, footers, or irrelevant ads |
| Main content | No lost paragraphs, lists, headings, or essential examples |
| Tables and code | Retained row/column relationships and meaningful formatting |
| Source URI | Points to canonical source without credentials |
| Empty content | Detected and logged as an ingest error |
| Metadata | Preserved after Document creation and chunking |

Save a few permitted sample HTML pages alongside their expected extraction outputs to detect when a website changes its DOM. When a selector stops matching, route the document to an error queue or alert rather than silently ingesting the entire page.

At the RAG level, compare retrieval quality before and after cleaning: relevant chunk ratio in top K, citation accuracy, and rate of answers polluted by UI text. Tracking character or token reduction after boilerplate removal also helps spot overly broad or overly narrow selectors, though smaller volume alone does not prove higher quality.

## Observability and Ingest Error Handling

Record status per URL or document: fetch timestamp, HTTP status, content type, content length, selector used, number of removed elements, post-filter text length, chunk count, and any errors. These metrics help spot website layout changes, broken selectors, or anomalous responses.

Do not write full HTML or sensitive content to default logs. Log source ID, normalized host, selector ID, element counts, and error codes. If storing raw HTML for debugging, enforce retention limits, access controls, and deletion policies.

Common errors:

- **Content root not found:** selector is outdated or the site changed its DOM. Mark the URL as failed to update rules.
- **Text empty after filtering:** exclusion selector removed too many elements or content was missing from initial HTML.
- **Menus still appearing:** exclusion selector missed new classes or the menu sits inside the content root.
- **Missing article title:** selected region is too narrow or exclusion selector matched the content header.
- **Table cells mashed together:** convert table structure before calling `text()`.
- **Missing SPA content:** initial HTML lacks JavaScript-rendered content.
- **Pages too large or slow to fetch:** enforce size limits, timeouts, redirect caps, and crawl rate limits.

## Key Takeaways

Reading HTML for RAG requires selecting the right content region with CSS selectors, stripping irrelevant UI elements, and only then turning the remaining text into Spring AI `Document` objects. Configure selectors per source, preserve valuable headings, tables, code, and metadata, and enforce safety controls during fetching. Ingestion quality must be verified with sample HTML and real chunk outputs; if the filter is wrong, downstream embeddings and retrieval inherit the noise or missing content.
