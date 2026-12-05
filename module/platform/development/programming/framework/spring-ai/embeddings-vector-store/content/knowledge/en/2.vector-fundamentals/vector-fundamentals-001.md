# Vector Dimensions, Components, and Representation Space

In a Spring AI application that uses embeddings and a vector store, text is converted into a sequence of numbers so that a computer can compare content by semantic proximity. That sequence of numbers is an **embedding vector**. To understand why semantic search works, you first need to grasp three concepts: dimensionality indicates how many values a vector has, a component is each individual value at a specific position, and a vector space is the geometric system used to represent and compare vectors.

These concepts are directly connected to one another. Dimensionality determines the structure of a vector; that structure determines the space to which the vector belongs; and the geometry of the space allows the system to compute the similarity between a query and document chunks.

## 1. What is a vector in an embedding problem?

In mathematics, a vector can be understood as an object with magnitude and direction. In programming, we typically represent a vector as an ordered sequence of numbers:

\[
\mathbf{x} = (x_1, x_2, \ldots, x_d)
\]

Where:

- \(d\) is the dimensionality of the vector.
- \(x_i\) is the component at position \(i\).
- Each component is a numeric value, typically stored as a floating-point number.

For example, the following three-dimensional vector has three components:

\[
\mathbf{x} = (0.25,\ -0.70,\ 1.15)
\]

An embedding vector has the same structure, except its values are computed by an embedding model from the input content. For text, the model takes a sentence or a document chunk and produces a numeric vector representing the learned semantic features:

\[
f(\text{text}) = \mathbf{v}
\]

You can picture the workflow as follows:

~~~text
"Spring AI supports semantic search"
                 |
                 v
          EmbeddingModel
                 |
                 v
       [0.12, -0.08, 0.31, ...]
                 |
                 v
            VectorStore
~~~

A vector is not a reversible encoding from which you can recover the exact original sentence. It is a numeric representation built for computation. When the system needs to return content to the user, it typically retrieves the original document stored alongside or linked to the vector.

In a RAG system, each document chunk can be converted into its own vector. The user's query is also converted into a vector using a compatible model. The vector store compares the query vector against the document vectors to find the chunks that lie closest according to a chosen metric.

## 2. Vector components

### 2.1. Each component is a position in the sequence

Given the vector:

\[
\mathbf{v} = (0.18,\ 0.42,\ -0.11,\ 0.73)
\]

we have four components:

| Position | Notation | Value |
|---:|---|---:|
| 1 | \(v_1\) | 0.18 |
| 2 | \(v_2\) | 0.42 |
| 3 | \(v_3\) | -0.11 |
| 4 | \(v_4\) | 0.73 |

Order is part of the data. Two sequences with the same values arranged differently are still two different vectors:

\[
(0.18,\ 0.42,\ -0.11) \ne (-0.11,\ 0.18,\ 0.42)
\]

Therefore, you must never arbitrarily reorder, swap positions, or drop components of an embedding. Such operations alter the vector and can render comparison results meaningless.

### 2.2. Negative, positive values, and magnitude

A component can be positive, negative, or zero. The sign and magnitude of each component participate in the numerical structure that the model has learned. However, in general semantic embeddings, you should not interpret a single component on its own—such as claiming "the 12th component represents the database topic"—unless the model provides a grounded interpretability method.

Semantic information is typically distributed across many components. It is the relationship among all the values that determines the vector's position in the representation space. As a result, reading a few individual numbers usually does not tell a human the exact meaning of a sentence.

### 2.3. Components are not words or named features

A common misconception is that each component corresponds to a word, a character, or a fixed semantic label. This is not true for the dense embeddings commonly used in practice.

For example, if a model produces a 1,024-dimensional vector, that does not mean the vector contains the 1,024 most important words in the text. The model has learned how to map content into a high-dimensional numeric space; each coordinate is part of an overall representation.

We can distinguish between:

- **Token**: a unit of text processed by the model during encoding.
- **Vector component**: a numeric value in the embedding output.
- **Dimensionality**: the number of components in the vector.
- **Embedding vector**: the entire ordered sequence of numbers generated from the input.

These concepts are related during the model's data processing, but they are not interchangeable.

### 2.4. Dense vectors and sparse vectors

Vectors can be stored in either dense or sparse form:

- **Dense vectors** have most or all components non-zero. Semantic embeddings from neural models typically belong to this category.
- **Sparse vectors** have many zero components and only a few positions carrying non-zero values. Representations based on word frequencies or feature weights often take a sparse form.

The two representation styles can serve different retrieval strategies. Dense embeddings are typically useful when you want to find content that is semantically close, even when phrased differently. Sparse representations can be useful when matching exact keywords or specific terms is an important factor.

## 3. Vector dimensionality

### 3.1. Definition

Dimensionality, often denoted as \(d\), is simply the number of components in a vector. If:

\[
\mathbf{v} = (v_1, v_2, \ldots, v_{768})
\]

then the vector has 768 dimensions.

Some illustrative examples:

| Vector | Dimensions |
|---|---:|
| \((2.0,\ 3.0)\) | 2 |
| \((0.1,\ -0.2,\ 0.4)\) | 3 |
| \((v_1,\ldots,v_{384})\) | 384 |
| \((v_1,\ldots,v_{1536})\) | 1,536 |

Two and three dimensions are easy to draw on a plane or in familiar space. Real-world embeddings typically have hundreds or thousands of dimensions, so they cannot be directly visualized in ordinary space. Even so, vector operations apply by the same principles.

### 3.2. Who determines the dimensionality?

In a typical embedding pipeline, the output dimensionality is determined by the architecture and configuration of the embedding model. When calling the model with an input, the application receives a vector of the corresponding length.

Dimensionality is not determined by:

- The number of characters in the sentence.
- The number of words in the document.
- The number of text chunks created.
- The number of records currently in the vector store.

Two sentences of very different lengths can still be converted by the same model into vectors of the same dimensionality. This is a key property that allows vectors for many documents to be stored in the same vector store structure.

Some models or services allow choosing the embedding size within a supported range. When such configuration is available, the application must consistently use the chosen size both when indexing documents and when generating query vectors.

### 3.3. How does dimensionality affect the system?

Dimensionality affects storage capacity and computational cost. For a vector stored as 32-bit floating-point numbers, the raw data size of a \(d\)-dimensional vector is approximately:

\[
\text{Size} = d \times 4\ \text{bytes}
\]

For example:

| Dimensions | Raw data size for one float32 vector |
|---:|---:|
| 384 | 1,536 bytes, approximately 1.5 KiB |
| 768 | 3,072 bytes, approximately 3 KiB |
| 1,536 | 6,144 bytes, approximately 6 KiB |
| 3,072 | 12,288 bytes, approximately 12 KiB |

This is only the size of the vector values themselves. Actual total storage also depends on the stored data type, metadata, document content, index structures, and vector database overhead.

As dimensionality increases, operations such as dot product or Euclidean distance must process more components. Vector indexes may also require more memory. However, higher dimensionality does not automatically mean better retrieval quality. Results also depend on the data, the model, the chunking strategy, the metric, and search settings.

When choosing an embedding size, you should weigh the following together:

- Retrieval quality on a representative set of queries and documents for the application.
- Storage capacity and index size.
- Write latency and search latency.
- Cost of generating embeddings and operating the vector database.
- Compatibility with the deployed model and configuration.

If a model supports multiple output dimensions, you should benchmark on real data before choosing. You should not manually truncate vector elements to reduce size, as doing so can break the representation produced by the model.

## 4. Vector representation space

### 4.1. The set of vectors with the same dimensionality

The set of all vectors with \(d\) components forms a \(d\)-dimensional vector space, commonly denoted \(\mathbb{R}^d\) when the components are real numbers.

For example:

- Two-dimensional vectors belong to \(\mathbb{R}^2\).
- Three-dimensional vectors belong to \(\mathbb{R}^3\).
- 768-dimensional vectors belong to \(\mathbb{R}^{768}\).

Each vector corresponds to a point in that space. In two-dimensional space, a point is defined by coordinates \((x,y)\). In three-dimensional space, a point is defined by \((x,y,z)\). With high-dimensional embeddings, the principle remains the same, just with more coordinates.

You can think of an embedding model as a mapping function:

\[
f: \text{Content} \rightarrow \mathbb{R}^d
\]

Each input text is mapped to a point. Texts with close content or intent are generally trained by the model to lie close to one another according to an appropriate geometric metric.

### 4.2. Why is it called a semantic space?

An embedding model is trained on data to produce representations that are useful for the relationships it has learned. In the output space, texts that are similar in topic, intent, or context can lie closer together than less related texts.

Examples of input content:

- "How to configure a PostgreSQL connection".
- "Setting up a connection to a PostgreSQL database".
- "Bread baking recipe".

The first two inputs are close in topic and intent despite using different wording. A good embedding model for this task will typically produce vectors for the first two inputs that are closer to each other than to the vector of the third input.

This is an intuitive understanding. Position in space is not an absolute classification label. Nearby sentences can still differ in important details; sentences using the same keywords can also carry different meanings depending on context. The quality of geometric relationships depends on the training data and how well the model fits the task.

### 4.3. Coordinates do not have easily readable independent meanings

In familiar geometric examples, the horizontal axis might represent time and the vertical axis might represent temperature. With semantic embeddings, each axis typically does not have such an easily understood name. The model learns a coordinate system for representation; meaning resides in the pattern of relationships across many components.

Therefore, you should not conclude that:

- The first axis always represents the topic.
- Positive values always indicate positive sentiment.
- Two vectors sharing one equal component mean the two texts have the same meaning.
- Some components can be replaced with arbitrary values without affecting the results.

What matters in retrieval is the relationship between vectors under the chosen metric, rather than interpreting individual coordinates in isolation.

### 4.4. The space depends on the model

Each embedding model learns its own mapping and coordinate system. Two models might both produce 768-dimensional vectors, yet their coordinates do not necessarily correspond to each other.

Consequently, having the same dimensionality is not enough to conclude that two vectors can be compared directly. To ensure consistency, document vectors and query vectors must be generated in the same compatible embedding space—typically using the same model and the same version configuration.

If you change the embedding model or change a configuration that alters the representation, you need to re-evaluate and usually re-embed the indexed data. Mixing vectors from different models in the same index without a proper alignment method can make the resulting similarity scores meaningless.

## 5. Fundamental geometric measurements

A vector store needs a quantitative way to determine how close two vectors are. Common metrics are based on the length, angle, or distance between vectors.

### 5.1. Vector length (norm)

Given a vector:

\[
\mathbf{x} = (x_1, x_2, \ldots, x_d)
\]

the Euclidean length, or \(L_2\) norm, is computed as:

\[
\|\mathbf{x}\|_2 =
\sqrt{x_1^2 + x_2^2 + \cdots + x_d^2}
\]

Length indicates how far the vector is from the origin. Two vectors pointing in the same direction can still have different lengths.

### 5.2. Dot product

Given two vectors of the same dimensionality:

\[
\mathbf{x}\cdot\mathbf{y} =
\sum_{i=1}^{d} x_i y_i
\]

The dot product combines the values of components at matching positions. It relates to both the lengths and the angle between the two vectors:

\[
\mathbf{x}\cdot\mathbf{y}
= \|\mathbf{x}\|_2\|\mathbf{y}\|_2\cos(\theta)
\]

Where \(\theta\) is the angle between the two vectors.

### 5.3. Cosine similarity

Cosine similarity measures the cosine of the angle between two vectors:

\[
\operatorname{cosine}(\mathbf{x},\mathbf{y}) =
\frac{\mathbf{x}\cdot\mathbf{y}}
{\|\mathbf{x}\|_2\|\mathbf{y}\|_2}
\]

When both vectors are non-zero:

- A value close to 1 indicates that the two vectors point in nearly the same direction.
- A value close to 0 indicates that the two vectors are nearly orthogonal.
- A value close to -1 indicates that the two vectors point in opposite directions.

Cosine similarity focuses on direction and removes the direct effect of vector magnitude via normalization in the denominator. This formula cannot be computed if either vector is the zero vector because the denominator would be zero.

### 5.4. Euclidean distance

The Euclidean distance between two vectors is:

\[
d(\mathbf{x},\mathbf{y}) =
\sqrt{\sum_{i=1}^{d}(x_i-y_i)^2}
\]

The smaller the distance, the closer the two points are in Euclidean geometry. Unlike cosine similarity, Euclidean distance is affected by the magnitude of the vectors.

### 5.5. Visual example in two dimensions

Suppose we have three illustrative vectors:

\[
\mathbf{a}=(1,0),\quad
\mathbf{b}=(0.9,0.1),\quad
\mathbf{c}=(-1,0)
\]

Vectors \(\mathbf{a}\) and \(\mathbf{b}\) point in nearly the same direction, so their cosine similarity is close to 1. Vectors \(\mathbf{a}\) and \(\mathbf{c}\) point in opposite directions, so their cosine similarity is -1.

The vectors in this example are used solely to illustrate the mathematical operations. You should not assign specific linguistic meanings to the two axes or treat them as actual embeddings from a model.

### 5.6. Vector normalization

\(L_2\) normalization transforms a non-zero vector into a vector of length 1:

\[
\hat{\mathbf{x}} =
\frac{\mathbf{x}}{\|\mathbf{x}\|_2}
\]

For normalized vectors, the dot product equals cosine similarity:

\[
\hat{\mathbf{x}}\cdot\hat{\mathbf{y}}
= \operatorname{cosine}(\mathbf{x},\mathbf{y})
\]

This explains why the dot product can be used as a way to compute cosine similarity in certain configurations.

Normalization may be performed by the model, the application, or the storage system depending on configuration. You should know the behavior of the components you are using and select a compatible metric. Do not assume all embeddings are already normalized.

## 6. How vectors are created and used in Spring AI

In Spring AI, **EmbeddingModel** is the component that converts content into a vector representation. **VectorStore** is the abstraction for storing and retrieving data based on vectors, usually accompanied by document content and metadata.

A direct way to inspect a vector is to call the embedding model and examine the number of returned elements:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

public class EmbeddingInspection {

    private final EmbeddingModel embeddingModel;

    public EmbeddingInspection(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public void inspect(String text) {
        float[] vector = embeddingModel.embed(text);

        System.out.println("Dimensions: " + vector.length);

        int valuesToPrint = Math.min(vector.length, 5);
        for (int i = 0; i < valuesToPrint; i++) {
            System.out.printf("v[%d] = %.6f%n", i, vector[i]);
        }
    }
}
~~~

In this example:

- **embeddingModel.embed(text)** generates a vector from the input content.
- **vector.length** indicates the dimensionality of the vector.
- **vector[i]** accesses the component at position **i**; Java array indices start at 0.
- Printing a few components helps observe the data structure, but is not sufficient to interpret the semantic meaning of the embedding.

In a VectorStore workflow, the application typically creates document objects containing content and metadata and then adds them to the vector store. The vector store is configured with an appropriate embedding model to generate vectors for the documents. When searching, the application sends a query string; the vector store or integration layer generates the query embedding and performs similarity search according to the backend's configuration.

The overall flow can be described as follows:

~~~text
                    Writing data
Document -> Chunking -> Document + metadata
                              |
                              v
                       EmbeddingModel
                              |
                              v
                      Document vectors
                              |
                              v
                         VectorStore
                              ^
                              |
                        Vector index


                    Querying data
Question -> EmbeddingModel -> Query vector
                              |
                              v
                         VectorStore
                              |
                              v
                       Nearest chunks
                              |
                              v
                     Content + metadata
~~~

The point that must remain consistent is that the query vector must belong to the same representation space as the document vectors. Simply using the same vector store does not automatically guarantee this; the embedding model configuration attached to both the write and query processes is the deciding factor.

## 7. Common mistakes when working with dimensions and components

### 7.1. Document vectors and query vectors have different dimensions

Vector databases typically require all vectors in a column or collection to match the schema's dimensionality. If the embedding model generates 768-dimensional vectors while the store is configured for 1,536 dimensions, write or query operations may fail.

The solution is to check the actual dimensionality produced by the model and configure the vector store accordingly. When changing the model or embedding size, re-check the schema and indexing plan.

### 7.2. Same dimensionality but different models

Two vectors with 768 components can still belong to two different spaces. If one side is generated by model A and the other by model B, direct comparison generally has no reliable semantic basis.

You must clearly manage the model, version, and embedding configuration used when generating data. When switching models, regenerate document vectors with the new model and re-evaluate retrieval quality.

### 7.3. Reordering or truncating vectors

Swapping component order, deleting elements, or appending arbitrary values all alter the representation. You should not do this to work around dimension mismatch errors. Adjust the model and vector store configuration to a supported size instead.

### 7.4. Assuming all vectors are normalized

If the backend uses dot product while the application interprets scores as cosine similarity when the vectors are not normalized, rankings may differ from expectations. Identify the index's metric and how normalization is handled at each step.

### 7.5. Comparing vectors using exact equality

Two embeddings of two similar sentences do not need to have identical components. Semantic search relies on metrics and appropriate thresholds, not on exact equality between two numeric arrays.

In addition, floating-point numbers have representation rounding errors. When verifying numeric data, use comparisons with an appropriate tolerance instead of relying on exact equality in computational checks.

### 7.6. Confusing metadata with vector components

Metadata such as document ID, content type, access permissions, or creation date are typically stored alongside the document for filtering results. Metadata does not automatically become part of the embedding components.

For example, a document might have:

~~~text
Content: "PostgreSQL Configuration Guide"
Vector:  [0.12, -0.08, 0.31, ...]
Metadata:
  category = "database"
  language = "en"
  access   = "internal"
~~~

Vectors support semantic comparison; metadata supports filtering by structured attributes. In real-world retrieval, these two mechanisms can be combined: find vectors close to the question while considering only documents with a matching category or access permission.

## 8. End-to-end example: from text to positions in vector space

Suppose a technical documentation search system has three chunks:

1. "How to configure a PostgreSQL connection in Spring Boot".
2. "Setting up a PostgreSQL datasource for a Java application".
3. "Guide to building interfaces with CSS".

EmbeddingModel converts each chunk into a vector with the same dimensionality, say \(d\). For illustration, suppose the model produces the following three-dimensional vectors:

\[
\mathbf{v}_1=(0.80,\ 0.15,\ 0.10)
\]

\[
\mathbf{v}_2=(0.77,\ 0.18,\ 0.12)
\]

\[
\mathbf{v}_3=(-0.10,\ 0.75,\ 0.60)
\]

The values above are hypothetical data for illustration, not actual embeddings from a Spring AI model.

When a user asks "How do I configure a PostgreSQL datasource?", the question is also converted into a three-dimensional vector \(\mathbf{q}\) in this example. The vector store computes the similarity between \(\mathbf{q}\) and each document vector. If \(\mathbf{q}\) is closer to \(\mathbf{v}_1\) and \(\mathbf{v}_2\) than to \(\mathbf{v}_3\), the first two chunks are likely to be ranked higher.

From this example we can see:

- The dimensionality of all vectors must be compatible so comparisons can be performed.
- Each component is a coordinate in the overall representation.
- Each text becomes a point in the same embedding space.
- The metric determines how proximity between points is measured.
- Nearby vectors can suggest related content, though the application still needs to evaluate results against real retrieval quality.

## 9. How to verify when integrating embeddings with a vector store

When building or operating a Spring AI application, you can verify the following items in order:

1. Call EmbeddingModel with a representative input and confirm the returned vector is non-empty.
2. Record **vector.length** to see the actual dimensionality.
3. Confirm that the vector store's schema or configuration accepts that exact dimensionality.
4. Ensure that documents and queries are embedded using the same model with a compatible configuration.
5. Identify whether the search metric in use is cosine, dot product, Euclidean, or another metric.
6. Check the vector normalization requirements of the backend and the model configuration.
7. When changing the model or embedding dimensions, plan to regenerate document vectors and re-evaluate search results.
8. Monitor index size, write time, query latency, and the quality of retrieved chunks.

You should use a test query set representative of real-world needs. For each query, check whether relevant documents appear in the top results. Dimensionality and metrics are important technical factors, but only results on real data reveal whether a configuration suits the application.

## 10. Key takeaways

- An embedding vector is an ordered sequence of numbers generated by a model from content.
- Dimensionality is the number of components in a vector; dimensionality is typically determined by the embedding model and its configuration.
- Each component is a coordinate in the overall representation and does not inherently correspond to a word or a named concept.
- Vectors with the same dimensionality belong to the same type of mathematical space, but can only be reliably compared semantically when generated in a compatible embedding space.
- Cosine similarity, dot product, and Euclidean distance are common ways to measure geometric relationships; choose a metric that matches how the vectors were generated and normalized.
- In Spring AI, EmbeddingModel creates vector representations and VectorStore supports storing, filtering, and searching documents based on those representations.
- When changing the model or dimensionality configuration, check vector store compatibility and consider regenerating embeddings for stored data.
