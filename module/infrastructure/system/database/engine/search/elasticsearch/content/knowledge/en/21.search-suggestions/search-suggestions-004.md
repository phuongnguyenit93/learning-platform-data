# Term Suggester and Phrase Suggester

**Chapter:** Search Suggestions  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Using the Term suggester to suggest per-word corrections and the Phrase suggester to suggest context-aware phrases; understanding analyzers, term dictionaries, shingles/n-grams, `direct_generator`, `confidence`, `suggest_mode`, and `collate`; designing REST APIs, evaluating suggestion quality, and integrating with Java/Spring Data Elasticsearch.

## 1. The Problem: Users Make Typos but Still Want the Right Results

A user types:

- elastisearch
- spring data elsticsearch
- distrubuted search
- how to tunning relevnce

The system might find no documents or return irrelevant results. A good search experience can offer suggestions:

- “elastisearch” → “elasticsearch”
- “elsticsearch” → “elasticsearch”
- “distrubuted search” → “distributed search”
- “how to tunning relevnce” → “how to tuning relevance”

There are two levels of suggestion:

- **Term suggester:** proposes replacement words per token based on indexed terms and string similarity. It does not understand full-sentence context.
- **Phrase suggester:** proposes whole phrases based on probabilities of n-grams/shingles appearing in the corpus. It uses neighboring-word context to choose more plausible phrases.

Both are suggesters inside the Search API. They return suggestion choices; the application decides whether to display them, let the user accept one, or resubmit the corrected query. Suggesters do not automatically alter the original search query and do not guarantee capturing the user's true intent.

### Learning Objectives

After this lesson, learners will be able to:

- Explain the differences between the Term suggester and Phrase suggester.
- Create fields and analyzers suitable for spelling suggestions.
- Use the suggest API inside a search request and read its response.
- Tune `suggest_mode`, `max_edits`, `prefix_length`, `min_word_length`, `sort`, and `size`.
- Understand how the Phrase suggester uses a shingle/n-gram language model.
- Configure `direct_generator`, `gram_size`, `confidence`, and `max_errors`.
- Use `collate` to verify whether a phrase suggestion matches documents.
- Distinguish suggestions from fuzzy queries, the completion suggester, and `search_as_you_type`.
- Design a safe experience for Vietnamese and multilingual data.
- Integrate suggest requests/responses in Java/Spring Data Elasticsearch.

## 2. Where Does the Suggest API Operate?

Suggesters are sent inside a Search API request, typically under the top-level `suggest` field:

~~~http
POST /articles/_search
{
  "size": 0,
  "suggest": {
    "title_suggest": {
      "text": "elastisearch",
      "term": {
        "field": "title"
      }
    }
  }
}
~~~

In the request:

- `title_suggest` is the application-chosen name for the suggest result.
- `text` is the input to generate suggestions for.
- `term` selects the Term suggester.
- `field` is the field used as the term dictionary.
- `size: 0` omits top-level search hits when only the suggestion response is needed.

You can send both `query` and `suggest` in the same request:

~~~http
POST /articles/_search
{
  "query": {
    "match": {
      "body": "elastisearch"
    }
  },
  "suggest": {
    "did_you_mean": {
      "text": "elastisearch",
      "term": {
        "field": "body"
      }
    }
  }
}
~~~

The response has two independent sections:

- `hits`: search results matching `query`.
- `suggest`: suggestions produced from the `suggest` request.

The application can render current `hits` alongside a “Did you mean…?” prompt if a suitable suggestion exists. When the user clicks the suggestion, the application issues a new Search API request with the corrected text.

### 2.1. Global Text vs. Per-Suggester Text

You can declare a shared `text` for all suggesters:

~~~json
{
  "suggest": {
    "text": "elastisearch",
    "term_suggest": {
      "term": {
        "field": "title"
      }
    },
    "phrase_suggest": {
      "phrase": {
        "field": "body.trigram"
      }
    }
  }
}
~~~

Or declare `text` separately inside each suggester. Per-suggester `text` is helpful when a single request generates suggestions across multiple fields or different inputs.

### 2.2. Multiple Suggesters in One Request

Example running term suggestion on `title` and phrase suggestion on `body`:

~~~http
POST /articles/_search
{
  "size": 0,
  "suggest": {
    "title_terms": {
      "text": "elastisearch",
      "term": {
        "field": "title",
        "size": 3
      }
    },
    "body_phrases": {
      "text": "distrubuted search",
      "phrase": {
        "field": "body.trigram",
        "size": 3
      }
    }
  }
}
~~~

Suggest entry names are chosen by the client and echoed in the response. Avoid duplicate entry names within the same `suggest` object.

## 3. Preparing the Sample Index and Data

We create a technical documentation index with `title`, `body`, and a subfield for phrase suggestions.

~~~http
PUT /articles-suggest-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "body_shingle": {
          "type": "shingle",
          "min_shingle_size": 2,
          "max_shingle_size": 3,
          "output_unigrams": true
        }
      },
      "analyzer": {
        "body_trigram": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "body_shingle"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "article_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "body": {
        "type": "text",
        "fields": {
          "trigram": {
            "type": "text",
            "analyzer": "body_trigram",
            "search_analyzer": "body_trigram"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
~~~

### 3.1. Why Create `body.trigram`?

The Phrase suggester relies on term statistics and adjacent-word sequences. The `shingle` token filter combines consecutive tokens into multi-word tokens:

For example, input after `lowercase` and the `standard` tokenizer:

~~~text
Elasticsearch supports distributed search
~~~

A shingle filter with `min_shingle_size` 2, `max_shingle_size` 3, and `output_unigrams` true can emit tokens:

~~~text
elasticsearch
elasticsearch supports
elasticsearch supports distributed
supports
supports distributed
supports distributed search
distributed
distributed search
search
~~~

Unigrams, bigrams, and trigrams supply context for the Phrase suggester to evaluate phrases. This is an illustrative token stream; verify actual token order and positions using the Analyze API with the index's analyzer.

The root `body` field remains for regular search. Subfield `body.trigram` is dedicated to phrase suggestions, avoiding forcing all search queries through a shingle analyzer.

### 3.2. Loading Sample Documents

~~~http
POST /articles-suggest-lab/_bulk
{"index":{"_id":"a-101"}}
{"article_id":"a-101","title":"Elasticsearch fundamentals","body":"Elasticsearch supports distributed search and scalable indexing for documents.","category":"search","published_at":"2026-10-10T00:00:00Z"}
{"index":{"_id":"a-102"}}
{"article_id":"a-102","title":"Spring Data Elasticsearch","body":"Integrate Spring Boot with Elasticsearch repositories and the Java API client.","category":"java","published_at":"2026-10-11T00:00:00Z"}
{"index":{"_id":"a-103"}}
{"article_id":"a-103","title":"Distributed search architecture","body":"Distributed search uses shards, replicas, routing and cluster coordination.","category":"search","published_at":"2026-10-12T00:00:00Z"}
{"index":{"_id":"a-104"}}
{"article_id":"a-104","title":"Search relevance tuning","body":"Tune relevance with BM25, analyzers, field boosts and ranking evaluation.","category":"search","published_at":"2026-10-13T00:00:00Z"}
{"index":{"_id":"a-105"}}
{"article_id":"a-105","title":"Phrase and spelling suggestions","body":"Phrase suggestions use neighboring terms and shingle language models to recommend corrections.","category":"search","published_at":"2026-10-14T00:00:00Z"}
{"index":{"_id":"a-106"}}
{"article_id":"a-106","title":"Elasticsearch operations","body":"Operate Elasticsearch clusters, monitor nodes and maintain index lifecycle policies.","category":"operations","published_at":"2026-10-15T00:00:00Z"}
~~~

Check the Bulk response and refresh:

~~~http
POST /articles-suggest-lab/_refresh
GET /articles-suggest-lab/_count
~~~

Expect six documents if all Bulk items succeeded.

## 4. Term Suggester: Correcting Individual Words

The Term suggester produces suggestions for each token in `text`. It uses terms present in the indexed field, computes similarity between the input word and candidate terms, and ranks choices.

Example:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "elastisearch",
      "term": {
        "field": "title",
        "size": 5
      }
    }
  }
}
~~~

If the input is close to a word appearing in `title`, the response can return `elasticsearch` as a candidate. Results depend on the index vocabulary, analyzer, and suggester options.

### 4.1. Response Structure

Abbreviated term suggestion response:

~~~json
{
  "suggest": {
    "term_correction": [
      {
        "text": "elastisearch",
        "offset": 0,
        "length": 12,
        "options": [
          {
            "text": "elasticsearch",
            "score": 0.92,
            "freq": 6
          }
        ]
      }
    ]
  }
}
~~~

Values above are illustrative:

- `text`: input token.
- `offset`: starting offset in the original string.
- `length`: length of the input token span.
- `options`: candidate list.
- `options[].text`: suggested term.
- `options[].score`: string similarity score per the suggester algorithm.
- `options[].freq`: document frequency of the candidate in the field.

Do not interpret the Term suggester's `score` as the Search API's `_score`. This is a suggestion candidate score, not the relevance score of a document search hit.

### 4.2. Choosing the Dictionary Field

The Term suggester pulls vocabulary from the indexed field. Choose a field with appropriate tokenization and content:

- `title`: terminology in headings, usually less noisy.
- `body`: broader vocabulary, but may contain rare words, codes, and proper names.
- Dedicated suggest field: can index only curated or normalized terms for spelling.

Do not pick a whole-string `keyword` field if you want per-word correction in a sentence; the `keyword` analyzer usually keeps the entire string as one term.

### 4.3. Term Suggester Analyzer

You can specify an analyzer for the input text:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "Elastisearch",
      "term": {
        "field": "title",
        "analyzer": "standard",
        "size": 5
      }
    }
  }
}
~~~

If omitted, the suggester uses the field's default analyzer. The analyzer determines how `text` is tokenized prior to comparison.

Inspect the analyzer with the Analyze API:

~~~http
POST /articles-suggest-lab/_analyze
{
  "analyzer": "standard",
  "text": "Spring Data Elasticsearch"
}
~~~

Analyze API output confirms tokenization and lowercasing. The analyzer does not linguistically know which words are valid; it solely normalizes and tokenizes per its configuration.

### 4.4. `suggest_mode`

The Term suggester supports three common modes:

| `suggest_mode` | Meaning |
|---|---|
| `missing` | Suggest only when the input token is absent from the field dictionary |
| `popular` | Suggest only candidates more frequent than the input token |
| `always` | Always search for candidates, even if the input token already exists |

`missing` example:

~~~json
{
  "term": {
    "field": "title",
    "suggest_mode": "missing"
  }
}
~~~

If the typed term already exists in the field, `missing` will not suggest corrections for it. This mode typically fits “Did you mean…?” when a typo is absent from the vocabulary.

`popular` example:

~~~json
{
  "term": {
    "field": "title",
    "suggest_mode": "popular"
  }
}
~~~

`popular` is useful when correcting a rare word to a more common one. However, a rare word may be a valid product name, code, or proper noun; do not automatically replace it simply because a candidate is more frequent.

`always` example:

~~~json
{
  "term": {
    "field": "title",
    "suggest_mode": "always"
  }
}
~~~

`always` is useful when you want candidates even when the original term exists in the index—for instance, during testing or in proactive suggestion UIs. This mode can generate unnecessary suggestions.

### 4.5. `max_edits` and `prefix_length`

Parameters controlling candidate generation:

- `max_edits`: maximum edit distance; supported values are `1` or `2`.
- `prefix_length`: number of leading characters that must match exactly before examining the rest.
- `min_word_length`: consider only tokens meeting this minimum length.
- `size`: maximum candidates returned per token.
- `sort`: rank candidates by `score` or `frequency`.

Example:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "distrubuted",
      "term": {
        "field": "body",
        "suggest_mode": "always",
        "max_edits": 2,
        "prefix_length": 1,
        "min_word_length": 4,
        "size": 5,
        "sort": "score"
      }
    }
  }
}
~~~

Higher `max_edits` widens the candidate pool and can increase noise and cost. Capping edits at 1 or 2 is an intentional design choice of the Term suggester; it is not an arbitrary corrector for vastly different words.

`prefix_length` prunes candidates by requiring identical prefixes. However, if the typo occurs in the first character, a larger `prefix_length` can exclude the right candidate. Choose based on real typo patterns.

### 4.6. `sort`: `score` or `frequency`

- `score`: prioritizes candidates with higher string similarity.
- `frequency`: prioritizes candidates appearing more frequently in the field.

For spelling correction, `score` is usually the safer starting point. `frequency` can help surface common words first, but it risks favoring frequent words that fit poorly in context.

~~~json
{
  "term": {
    "field": "body",
    "sort": "frequency",
    "size": 5
  }
}
~~~

### 4.7. `min_doc_freq` and `max_term_freq`

Two parameters for controlling vocabulary:

- `min_doc_freq`: ignores candidates that are too rare by document frequency.
- `max_term_freq`: limits input term frequency; input terms that are already very common can be assumed correct and skipped.

They help curb unreliable candidates and overhead. Check the semantics and defaults of your Elasticsearch version before tuning; thresholds set too high can exclude proper names or domain terms appearing in only a few documents.

### 4.8. `shard_size` and Distribution

Term candidates are searched per shard. `shard_size` controls how many candidates are fetched from each shard before merging results. Raising `shard_size` can improve finding good candidates in multi-shard indices at the expense of extra work and data transfer.

Start with the default, then benchmark on an index whose shard count and vocabulary resemble production. Do not raise `shard_size` blindly.

### 4.9. `string_distance`

The Term suggester supports string similarity algorithms such as:

- `internal`: Elasticsearch's optimized internal algorithm.
- `damerau_levenshtein`: counts insertions, deletions, substitutions, and adjacent character transpositions.
- `levenshtein`: counts insertions, deletions, and substitutions.
- `jarowinkler`: useful for certain string variations, especially at prefixes.
- `ngram`: compares based on character chunks.

Example:

~~~json
{
  "term": {
    "field": "title",
    "string_distance": "damerau_levenshtein",
    "max_edits": 2
  }
}
~~~

Distance algorithms do not replace vocabulary or linguistic context. A character-close candidate is not guaranteed to be semantically right. Keep the default algorithm unless a typo test suite proves another choice performs better.

## 5. Phrase Suggester: Context-Aware Phrase Correction

The Term suggester evaluates each token independently. On multi-word queries with several typos, fixing each token separately can produce an unnatural phrase.

Example:

~~~text
Input:  distrubuted seach archtecture
Term-level candidates:
        distributed / search / architecture
~~~

The Phrase suggester uses an n-gram model built from co-occurring terms to choose phrases likely to appear in the corpus. It can even reconsider tokens that exist in the vocabulary but rarely appear together.

### 5.1. Why Is a Shingle Field Needed?

The Phrase suggester needs a field containing shingles/n-grams to compute phrase probabilities. In the lab, `body.trigram` was created using a `shingle` filter emitting bigrams and trigrams.

If you point it at an ordinary `text` field lacking appropriate shingle terms, the Phrase suggester lacks the expected phrase model statistics. Design mappings before indexing data and reindex if index-time analyzers need to change.

### 5.2. Basic Phrase Request

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "size": 5,
        "gram_size": 3
      }
    }
  }
}
~~~

- `phrase` selects the Phrase suggester.
- `field` points to the shingle/n-gram field.
- `size` is the maximum number of phrase candidates returned.
- `gram_size` should match the largest indexed shingle size.

### 5.3. `direct_generator`

The Phrase suggester needs term candidates for each token. `direct_generator` configures how candidates are generated, often targeting the original field like a Term suggester:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2,
            "prefix_length": 1,
            "min_word_length": 3
          }
        ]
      }
    }
  }
}
~~~

`direct_generator` can list multiple field configurations—for example, one generator using `title` and another using `body`; this helps when `title` holds product names and `body` holds broader terminology.

If a generator uses a field with an unsuitable analyzer or vocabulary, candidates may be missing or excessive. Test each generator via a term suggester before adding it to the phrase suggester.

### 5.4. `confidence`

`confidence` sets the score threshold relative to the input phrase. A candidate is typically kept only when its score sufficiently exceeds the input score by the `confidence` factor.

- Higher `confidence`: more conservative, fewer weak suggestions.
- Lower `confidence`: allows more lower-scoring candidates.
- `confidence` of `1.0`: uses the input's score as the baseline threshold.

Example:

~~~json
{
  "phrase": {
    "field": "body.trigram",
    "confidence": 1.0,
    "size": 5
  }
}
~~~

Do not interpret `confidence` as an absolute correctness probability. It is a relative threshold inside the phrase suggester's scoring model, not a calibrated 0–1 probability like a classifier score.

### 5.5. `max_errors`

`max_errors` defines the maximum errors the phrase suggester may accept when replacing tokens in the phrase. It can be expressed as an integer count or a fraction of tokens in the phrase.

Larger values allow replacing more tokens, enabling candidates further from the input. This can help on long queries with multiple typos, but risks producing phrases that drift from the original intent.

Example:

~~~json
{
  "phrase": {
    "field": "body.trigram",
    "max_errors": 1.0,
    "size": 5
  }
}
~~~

Choose `max_errors` based on query length and edit tolerance. On short queries, altering a single token can dramatically change meaning.

### 5.6. `gram_size`

`gram_size` is the maximum n-gram size used in the phrase model. If the analyzer produces bigrams and trigrams, `gram_size: 3` is the matching configuration.

If `gram_size` is smaller than the largest shingle, some indexed statistics go unused. If larger than the indexed shingle size, the model lacks corresponding grams. Keep mapping analyzers and phrase options aligned.

### 5.7. `highlight`

The Phrase suggester can return strings highlighting changed portions:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "highlight": {
          "pre_tag": "<em>",
          "post_tag": "</em>"
        }
      }
    }
  }
}
~~~

The response can include a `highlighted` field on each option. Use it to emphasize suggested edits; never render untrusted HTML directly. If using custom `pre_tag`/`post_tag`, escape the surrounding text at the UI layer.

### 5.8. `collate`: Verifying Phrase Suggestions Against Documents

A phrase candidate may look plausible statistically yet match no actual documents. `collate` runs a query template with the candidate substituted in to check whether any documents match.

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2
          }
        ],
        "collate": {
          "query": {
            "source": {
              "match_phrase": {
                "body": "{{suggestion}}"
              }
            }
          },
          "prune": true
        }
      }
    }
  }
}
~~~

How it works:

1. The Phrase suggester generates candidates.
2. Elasticsearch substitutes the `{{suggestion}}` placeholder in the query template with the phrase candidate.
3. The query runs to check if any document matches.
4. With `prune: true`, non-matching candidates are dropped from the suggestion list.
5. The response can include `collate_match` indicating whether the candidate matched.

`collate` checks against existing indexed data; it does not prove semantic correctness. If the index lacks documents or `match_phrase` is too strict, useful candidates may be pruned.

`collate` runs extra queries for candidates, increasing cost. Use it when filtering zero-result suggestions justifies the overhead, and keep `size` bounded.

## 6. Term vs. Phrase Suggester: Choosing the Right Tool

| Criterion | Term suggester | Phrase suggester |
|---|---|---|
| Suggestion unit | Individual token | Whole phrase |
| Candidate basis | Term vocabulary and string distance | Term candidates combined with n-gram language model |
| Neighboring-word context | Limited | Yes |
| Field | Field with suitable terms | Field indexed with shingles/n-grams |
| Key tuning options | `max_edits`, `prefix_length`, `suggest_mode`, `sort` | `gram_size`, `direct_generator`, `confidence`, `max_errors` |
| Collate | Not available in the phrase suggester form | Yes |
| Cost | Typically simpler | Higher due to phrase scoring and `collate` |
| Example | `elastisearch` → `elasticsearch` | `distrubuted seach` → `distributed search` |

A common strategy:
- Use the Term suggester to correct simple single words.
- Use the Phrase suggester when queries have multiple tokens and require context.
- Run both during evaluation to measure quality on a real query set.
- Pick a production strategy based on latency, suggestion precision, and user acceptance behavior.

## 7. How Do Suggesters Differ from Fuzzy Query, Completion, and `search_as_you_type`?

These mechanisms solve different needs:

| Mechanism | Purpose | Characteristics |
|---|---|---|
| Term suggester | Correct potentially misspelled tokens | Returns candidate terms based on vocabulary |
| Phrase suggester | Correct phrases | Uses n-gram context to rank phrase candidates |
| Fuzzy query | Find documents with terms similar to input | Document search query, not a separate suggestion list |
| Completion suggester | Suggest as user types a prefix | Based on `completion` field / prefix-oriented lookup |
| `search_as_you_type` | Search while typing incrementally | Field mapping supporting prefix/infix-like search-as-you-type |

### 7.1. Fuzzy Query

A fuzzy query uses edit distance to match similar terms. Results are search hits:

~~~http
POST /articles-suggest-lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "elastisearch",
        "fuzziness": "AUTO"
      }
    }
  }
}
~~~

If the goal is retrieving documents despite typos, a fuzzy query may fit. If you want the UI to show a spelling correction candidate before re-searching, suggesters are more appropriate.

### 7.2. Completion Suggester

The Completion suggester is typically used for autocompleting product names, places, or titles as the user types a prefix. It requires a `completion` field mapping and dedicated input indexing. Do not use term/phrase suggesters as a replacement for prefix autocomplete.

### 7.3. Search-as-you-type

`search_as_you_type` creates subfields for querying while the user types. It addresses prefix/word-order matching rather than typo detection. A product can combine `search_as_you_type` for autocomplete with the Phrase suggester for spelling correction.

## 8. Suggestions for Vietnamese and Multilingual Data

In Vietnamese, typing errors can include:
- Missing or wrong tone marks.
- Mixing accented and unaccented letters.
- Omitted or transposed characters.
- Incorrect spacing/splitting of words.
- Abbreviations, product names, and place names.
- Mixing Vietnamese and English within the same query.

The Term suggester relies on the field's token vocabulary and string distance algorithms. It does not inherently understand linguistic equivalence between accented and unaccented words, nor does it solve all Vietnamese word segmentation errors.

### 8.1. Do Not Assume `lowercase` Is Enough

The `standard` analyzer and `lowercase` normalize letter case and split tokens by tokenizer rules. They do not automatically convert accented Vietnamese words into unaccented forms or guarantee lexical Vietnamese word segmentation.

If your product needs to support unaccented queries:
- Build a separate field normalized according to a tested diacritic-stripping policy.
- Keep the original accented field for exact search and display.
- Use multi-fields or an ingest pipeline to index both in parallel.
- Evaluate collisions when distinct words collapse into the same unaccented form.
- Do not automatically replace the original query if suggestion confidence is insufficient.

### 8.2. Dedicated Fields for Suggestions

You can create separate fields:
- `title`: original content for search.
- `title.suggest`: normalized vocabulary for term suggestions.
- `body.trigram`: shingle field for phrase suggestions.
- `title.raw`: `keyword` for sorting/filtering.

You do not need a single analyzer for every purpose. Search relevance, sorting, and spelling suggestions have different requirements.

### 8.3. Proper Names and Rare Words

A rare word may be a person's name, place name, SKU, or valid API name. `popular` mode can favor more frequent words and mistakenly alter proper nouns. You should:
- Use `missing` or `always` depending on UX.
- Keep the original query so users can revert.
- Never auto-correct proper nouns solely by frequency.
- Maintain a domain dictionary/vocabulary if needed.
- Track user acceptance and dismissal rates.

### 8.4. Multi-Language

If a corpus spans multiple languages:
- Use fields or indices with language-appropriate analyzers.
- Route suggestions by locale or language detection.
- Avoid mixing vocabularies across languages if it creates noisy candidates.
- Test code-switching queries (mixing multiple languages).
- Record locale to evaluate quality per segment.

## 9. Designing the User Experience

A good suggestion does not merely have a high score. It must align with user intent, stay understandable, and avoid discarding the original query.

Suggestion flow:

~~~mermaid
flowchart TD
    A["User enters query"] --> B["Send search + suggest"]
    B --> C["Receive hits and suggestion options"]
    C --> D{"Confident suggestion available?"}
    D -- "No" --> E["Display original results"]
    D -- "Yes" --> F["Show 'Did you mean...'"]
    F --> G{"User selects?"}
    G -- "No" --> E
    G -- "Yes" --> H["Send new search with selected query"]
    H --> I["Display new results"]
~~~

Principles:
- Preserve the query the user entered.
- Present suggestions as selectable choices unless your product has a carefully evaluated auto-correction policy.
- If a suggestion modifies multiple words, show the full phrase so the user recognizes the change.
- Avoid showing too many options; 1–3 choices are usually enough for the UI.
- Log suggestion impressions, acceptances, and reformulations under privacy policies.
- Do not treat suggestion clicks as absolute relevance labels; display position and wording also affect behavior.

### 9.1. Do Not Mix Suggestions with Search Hits

A suggestion is not a document. The `suggest` response contains candidate text and metadata; `hits` contains documents and `_score`. Use distinct DTO models in the UI so suggestion options are not confused with search results.

### 9.2. Display Thresholds

You can start with a policy like:
- Show term suggestions only when the original token is absent or a candidate exceeds a tested threshold.
- Show only the top 1–3 phrase candidates, with `collate` match if documents must exist.
- When multiple candidates have close scores, do not auto-pick a single winner.
- If a candidate is identical to the input, hide the “Did you mean…?” prompt.
- Measure acceptance rate, query reformulation, and zero-result rate after selecting a suggestion.

Calibrate thresholds with real data rather than using a single hardcoded score across all languages or fields.

## 10. Lab 1 — Term Suggester

### Step 1 — Verify Data and Analyzer

~~~http
GET /articles-suggest-lab/_count
POST /articles-suggest-lab/_analyze
{
  "field": "title",
  "text": "Elastisearch fundamentals"
}
~~~

Confirm the index holds data and the analyzer produces the expected tokens.

### Step 2 — Find Candidates for a Misspelled Word

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "elastisearch",
      "term": {
        "field": "title",
        "suggest_mode": "always",
        "max_edits": 2,
        "prefix_length": 1,
        "min_word_length": 4,
        "size": 5,
        "sort": "score"
      }
    }
  }
}
~~~

Observe:
- Input token in the `suggest` response.
- Candidate `options`.
- `score` and `freq`.
- Differences when switching `sort` to `frequency`.

Do not assume the exact candidate will always appear: it depends on vocabulary, shards, and indexed data.

### Step 3 — Compare `suggest_mode`

Re-run the request with:
- `missing`
- `popular`
- `always`

Test a word definitely present in `title` and a misspelled word. Record when each mode returns or omits options.

### Step 4 — Test `prefix_length` and `max_edits`

Compare:
- `max_edits` 1 and 2.
- `prefix_length` 0 and 2.
- `min_word_length` 3 and 5.

Record candidate counts, true candidates, and noisy candidates. Do not simply pick the configuration yielding the most suggestions.

### Step 5 — Test Field Vocabulary

Run the same input against `title` and `body`. Compare candidates. `body` may offer a wider vocabulary alongside more rare terms.

## 11. Lab 2 — Phrase Suggester with Shingles and Collate

### Step 1 — Verify the Shingle Analyzer

~~~http
POST /articles-suggest-lab/_analyze
{
  "analyzer": "body_trigram",
  "text": "Elasticsearch supports distributed search"
}
~~~

Observe unigrams, bigrams, and trigrams in the token output. If shingles do not appear as expected, check the analyzer, filter, and subfield mapping.

### Step 2 — Run the Phrase Suggester

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2,
            "prefix_length": 1
          }
        ],
        "highlight": {
          "pre_tag": "<em>",
          "post_tag": "</em>"
        }
      }
    }
  }
}
~~~

Inspect phrase `options`, `score`, and `highlighted` phrases if returned.

### Step 3 — Add `collate`

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2
          }
        ],
        "collate": {
          "query": {
            "source": {
              "match_phrase": {
                "body": "{{suggestion}}"
              }
            }
          },
          "prune": true
        }
      }
    }
  }
}
~~~

Compare `options` before and after `collate`. Candidates with no matching documents can be dropped when `prune: true`. Try switching `match_phrase` to `match` to see how the collate condition changes; choose the query type reflecting product requirements.

### Step 4 — Tuning `confidence` and `max_errors`

Test different `confidence` and `max_errors` values on the same query set. Record:
- Number of candidates returned.
- Candidates confirmed accurate by evaluators.
- Candidates that distort meaning or alter intent.
- Latency of the suggest request.

Do not optimize solely for option count. Fewer, accurate suggestions are usually far more helpful than a long, noisy list.

## 12. Evaluating Suggestion Quality

You need a labeled query set similar to ranking evaluation, except the unit evaluated is the suggestion.

An evaluation record can contain:

| Field | Meaning |
|---|---|
| `query_id` | Query identifier |
| `original_text` | Original query |
| `expected_correction` | Desired correction phrase or set of acceptable answers |
| `suggestion_text` | Candidate returned by the system |
| `rank` | Candidate position |
| `accepted` | Whether the user selected it (if measured online) |
| `locale` | Language/region |
| `intent` | Query intent |

Metrics you can use:
- Suggestion Precision@k: fraction of top-k candidates judged correct.
- Suggestion Recall@k: fraction of queries with at least one right answer in top k, or fraction of right answers found, depending on dataset definition.
- MRR: position of the first correct candidate.
- Acceptance rate: fraction of users selecting a displayed suggestion.
- Reformulation success: fraction of corrected queries yielding better results per labels/feedback.
- Zero-result reduction: drop in zero-result queries after selecting a suggestion.

Define measurement units and ground truth clearly. Acceptance rate is influenced by UI, placement, wording, and user habits; do not treat it as absolute accuracy.

### 12.1. Segment Breakdown

Evaluate separately:
- Short vs. long queries.
- Single-typo vs. multi-typo queries.
- Accented vs. unaccented Vietnamese.
- English and code-switching.
- Proper nouns, SKUs, and API names.
- Popular vs. long-tail queries.
- `title` vs. `body` fields.

### 12.2. Offline and Online

Offline tests compare analyzers/options on a fixed labeled query set. Online experiments verify whether suggestions are genuinely helpful in the UI. Combine both before enabling automatic query replacement.

## 13. Java and Spring Data Elasticsearch

### 13.1. Sending Suggestions with the Elasticsearch Java API Client

REST JSON is the easiest reference for requests. The Java API Client provides typed builders for `SearchRequest` and `Suggest`, though exact class and builder names vary by client version.

Pseudocode:

~~~java
// PSEUDOCODE: builder/generated type names vary by Elasticsearch Java API Client version.
SearchRequest request = SearchRequest.of(s -> s
    .index("articles-suggest-lab")
    .size(0)
    .suggest(sg -> sg
        .suggesters("term_correction", t -> t
            .text("elastisearch")
            .term(ts -> ts
                .field("title")
                .suggestMode(SuggestMode.Always)
                .maxEdits(2)
                .prefixLength(1)
                .size(5)
            )
        )
    )
);

SearchResponse<Void> response =
    elasticsearchClient.search(request, Void.class);
~~~

The snippet illustrates request structure; generated APIs may use `Suggestion`/`TermSuggest` types or different overloads. Check your dependency version and use your IDE/compiler to confirm the exact builders available. Do not treat pseudocode as guaranteed-compilable source code verbatim.

### 13.2. Phrase Suggester

Structural pseudocode:

~~~java
// PSEUDOCODE: verify phrase/directGenerator/collate builder names for your client version.
SearchRequest request = buildSearchRequestWithPhraseSuggestion(
    "articles-suggest-lab",
    "distrubuted seach",
    "body.trigram",
    3,
    true
);

SearchResponse<Void> response =
    elasticsearchClient.search(request, Void.class);
~~~

In practice, build requests via the typed Java API Client or send JSON via a version-compatible REST client. Either way, test request serialization and response parsing.

### 13.3. Spring Data Elasticsearch

Spring Data Elasticsearch provides `ElasticsearchOperations` and `NativeQuery` for native queries. The Suggest API may require using the underlying Elasticsearch Java API Client/transport depending on version; do not assume every repository abstraction offers identical dedicated suggest APIs.

A suitable service architecture:

1. `SuggestionService` receives the original query and locale.
2. Query validator enforces length, token count, and input type limits.
3. Analyzer/field resolver picks the suggestion field for the locale.
4. Suggest query builder constructs the term or phrase request.
5. Elasticsearch client executes the request.
6. Response mapper transforms options into Suggestion DTOs.
7. UI displays candidates; when the user selects one, `SearchService` runs a new query.

### 13.4. Response DTOs

~~~java
public record SuggestionOption(
    String text,
    double score,
    Long frequency,
    boolean collateMatch
) {}

public record SuggestionResponse(
    String originalText,
    String suggestionType,
    List<SuggestionOption> options
) {}
~~~

These DTOs are illustrative application models. Term options may include `frequency`; phrase options may include `highlighted`/`collate_match`. The mapper should handle response differences across suggesters rather than assuming every option carries identical fields.

### 13.5. Input Validation and Access Control

- Limit query length and token count.
- Allowlist fields and analyzers per locale.
- Never let clients pass arbitrary index or field names.
- Preserve tenant/security filters when running searches after a suggestion.
- Do not log verbatim queries if they may contain personal or sensitive data.
- Rate-limit suggestion endpoints because autocomplete/suggest can be called frequently.
- Cache only when keys include all result-affecting factors such as locale, tenant, field, and appropriate data version.

## 14. Common Errors

| Symptom | Cause | Fix |
|---|---|---|
| No candidates | Field dictionary lacks matching terms | Check field, analyzer, and indexed data |
| Wrong-language candidates | Mixed vocabularies across languages | Separate fields/indices by locale |
| Typo exists, yet `missing` returns nothing | Input token exists in field vocabulary | Try `popular`/`always` per UX |
| Valid word corrected to common word | Uncontrolled `popular` or `always` | Preserve original and suggest only above threshold |
| Too many candidates | `max_edits`/`prefix`/`min_word_length` too permissive | Lower edit distance, increase prefix or min length |
| First-character typo not fixed | `prefix_length` too large | Lower `prefix_length` |
| Phrase suggester returns weak results | Field lacks appropriate shingles/n-grams | Create shingle field and inspect Analyze API |
| Phrase model misses trigrams | `gram_size` mismatches analyzer | Align `gram_size` with `max_shingle_size` |
| Phrase candidate matches no documents | Missing `collate` or sparse corpus | Use `collate` appropriately and verify qrels/corpus |
| Collate prunes useful candidates | Collate query too strict or incomplete index | Adjust `match`/`match_phrase` and `prune` policy |
| Suggestion `score` treated like `_score` | Confusing candidate score with document relevance | Handle responses according to their score semantics |
| Original query changes unexpectedly | Application auto-replaces text from options | Keep original, require selection, or define clear policy |
| Latency rises | Phrase scoring/`collate` or multiple simultaneous suggesters | Reduce `size`, candidates, and `collate`; benchmark |
| Proper nouns get altered | Vocabulary frequency does not reflect domain | Dedicated domain field/dictionary, allowlist, and targeted evaluation |

## 15. Production Readiness Checklist

- [ ] Decided whether per-token or whole-phrase correction is needed?
- [ ] Suggestion field has suitable analyzer and vocabulary?
- [ ] Phrase field indexes shingles/n-grams at the right size?
- [ ] Analyze API verified the token stream?
- [ ] `suggest_mode` matches the UX?
- [ ] `max_edits`, `prefix_length`, `min_word_length`, and `size` benchmarked?
- [ ] `title`/`body`/dedicated suggestion field chosen deliberately?
- [ ] Phrase `gram_size` matches analyzer?
- [ ] `confidence` and `max_errors` evaluated on a query set?
- [ ] Confirmed `collate` is genuinely needed and its query template is right?
- [ ] Original query always preserved?
- [ ] Candidates never auto-replace the query without explicit policy?
- [ ] Locales and multilingual vocabularies appropriately separated?
- [ ] Proper nouns, product codes, and rare terms tested?
- [ ] Offline and online metrics in place to measure suggestion quality?
- [ ] Endpoint has rate limiting, input validation, and privacy policies?
- [ ] Latency and payload measured on production-like data?

## 16. Self-Check Questions

1. At what suggestion unit do the Term suggester and Phrase suggester differ?
2. Why does the Term suggester lack full sentence-context awareness?
3. How do `suggest_mode` values `missing`, `popular`, and `always` differ?
4. What values does `max_edits` support?
5. In what scenario can `prefix_length` drop a valid candidate?
6. How does `sort: score` differ from `sort: frequency`?
7. Why should a whole-string `keyword` field not be used for per-token correction?
8. What tokens does a `shingle` filter produce?
9. What kind of field does the Phrase suggester require, and why?
10. How should `gram_size` relate to the shingle configuration?
11. What is the role of `direct_generator`?
12. Is `confidence` the probability that a candidate is correct?
13. How does `max_errors` affect how many tokens can be corrected?
14. What query does `collate` run, and what does `prune: true` do?
15. Why can `collate` increase latency?
16. How does a fuzzy query differ from the suggest API in the type of results returned?
17. How does the Completion suggester differ from the Phrase suggester?
18. Why is `lowercase` insufficient for handling all Vietnamese typos?
19. Is acceptance rate a measure of absolute precision?
20. How should an application handle the original query and suggestion options?

### Scenario Exercise

A technical documentation portal receives queries in Vietnamese, English, and code-switching. Users frequently mistype technology names, API names, domain terminology, and long phrases. The product team wants to display at most two suggestions, keep the original query intact, and leave results unchanged unless the user selects a suggestion.

Design:

1. Mappings for `title`, `body`, a dedicated term-suggest field, and a `body` shingle field.
2. Analyzers per locale and field-selection rules.
3. Term suggester for single-token typos.
4. Phrase suggester with `direct_generator` and `gram_size`.
5. `confidence`, `max_errors`, and `collate` policy.
6. Labeled query set covering accented/unaccented Vietnamese, English, code-switching, and proper nouns.
7. Java/Spring DTOs for term options and phrase options.
8. UI flow preserving the original query and dispatching a new search upon selection.
9. Offline metrics, acceptance rate, zero-result reduction, and latency guardrails.
10. Policy protecting query text in logs and analytics.

Explain why suggestions cannot be chosen solely by frequency or by automatically replacing every rare word with a more common one.

## 17. References

- [Term suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#term-suggester) — term candidates, `suggest_mode`, edit distance, and options.
- [Phrase suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#phrase-suggester) — n-gram language model, `direct_generator`, `confidence`, and `collate`.
- [Suggesters](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters) — suggest API structure and suggester types.
- [Shingle token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-shingle-tokenfilter) — generating contiguous token n-grams.
- [Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query) — term search by edit distance.
- [Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#completion-suggester) — prefix autocomplete.

**Completion criteria:** Learners can run the Term suggester to propose per-token candidates; configure the Phrase suggester with a shingle field, `direct_generator`, and `collate`; explain `suggest_mode`, `max_edits`, `prefix_length`, `confidence`, and `max_errors`; distinguish suggesters from fuzzy/completion/`search_as_you_type`; design a UX that preserves the original query; and integrate requests/responses in Java/Spring Data Elasticsearch with locale, performance, and privacy controls.
