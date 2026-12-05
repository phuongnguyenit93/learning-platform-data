# Role of probability, linear algebra, calculus, and optimization

Computer science often has to answer four groups of questions: what can happen when a system contains random factors, how data and states are represented, how quantities change, and which option should be chosen among many feasible options. Probability, linear algebra, calculus, and optimization provide important mathematical tools to answer those questions.

These four fields complement the foundations of logic, sets, relations, functions, proofs, and discrete mathematics. Logic helps define propositions and true/false conditions; sets and relations help model data domains and connections between objects; functions describe input-to-output mappings; proofs and induction help reason about correctness. Continuous and probabilistic tools expand modeling capabilities when problems involve numerical data, variation, noise, or decisions under uncertainty.

After this lesson, learners can:
- Identify the types of questions that each mathematical field solves.
- Explain foundational concepts such as random variables, vectors, matrices, derivatives, gradients, objective functions, and constraints.
- Relate these concepts to algorithms, machine learning, graphics, computer networks, and resource allocation.
- Choose an appropriate model, state assumptions, and evaluate the limits of results.

## 1. Role map of the four fields

| Field | Main objects | Central question | Examples in computer science |
|---|---|---|---|
| Probability | Events, random variables, distributions | What can happen and how likely is it? | Randomized algorithms, prediction, system reliability |
| Linear algebra | Vectors, matrices, linear transformations | How to represent and transform multidimensional data? | Machine learning, 3D graphics, image processing, graphs |
| Calculus | Limits, derivatives, integrals, multivariable functions | How does a quantity change when the input changes? | Training neural networks, simulation, signal processing |
| Optimization | Objective function, decision variables, constraints | Which feasible option is best according to the chosen criterion? | Scheduling, routing, query optimization, model training |

You can remember the differences by looking at the output each field provides: probability describes the degree of uncertainty; linear algebra provides a language for representation and transformation; calculus measures change; optimization finds a good choice according to an objective.

## 2. Probability: modeling uncertainty

In software, not every outcome is completely determined by the input. A request may arrive at any time, a network may drop packets, data may contain noise, and an algorithm may intentionally use random choices. Probability helps describe those possibilities quantitatively.

### 2.1. Sample space, events, and probability

A random experiment has a set of all possible outcomes called the **sample space** \(\Omega\). An **event** \(A\) is a subset of \(\Omega\). Probability \(P(A)\) indicates how likely the event is to occur, with:

\[
0 \leq P(A) \leq 1,\qquad P(\Omega)=1,\qquad P(\varnothing)=0.
\]

For example, when checking a network request, the outcome can be modeled as two states: success and failure. If the success probability is \(0.99\), the model tells the expected success rate over many trials under the chosen assumptions; it does not guarantee every individual request succeeds.

### 2.2. Conditional probability and Bayes' theorem

Conditional probability measures the likelihood of \(A\) given that \(B\) is known to have occurred:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)},\quad P(B)>0.
\]

Two events are independent when knowing one event occurs does not change the probability of the other; in that case \(P(A\cap B)=P(A)P(B)\).

Bayes' theorem reverses the direction of conditioning:

\[
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)},\quad P(B)>0.
\]

This is especially useful when a system observes a symptom and then needs to infer the likely cause that produced that symptom.

**Spam filter example.** Suppose 10% of emails in a dataset are spam. A keyword appears in 80% of spam emails and 20% of normal emails. When an email contains this keyword, the probability that the email is spam under the model is:

\[
P(\text{spam}\mid\text{keyword})
=\frac{0.8\times0.1}{0.8\times0.1+0.2\times0.9}
\approx 0.308.
\]

Although the keyword frequently appears in spam, the posterior probability in this example is only about 30.8%, because normal emails make up the majority of the initial data. This is why one cannot equate \(P(A\mid B)\) with \(P(B\mid A)\).

### 2.3. Random variables, expectation, and variance

A **random variable** assigns a numerical value to each outcome of an experiment. A probability distribution describes the values a variable can take and their corresponding probabilities.

Expectation is the probability-weighted average value:

\[
E[X]=\sum_x xP(X=x)
\]

for a discrete random variable. Variance measures the spread around the expectation:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

For example, if a task finishes in 1 or 3 seconds with equal probability, the expected time is 2 seconds. However, an individual task can still take 1 or 3 seconds. Therefore, when evaluating a system, reporting only the mean is sometimes insufficient; one also needs to look at variance, quantiles, or the probability of exceeding a latency threshold.

### 2.4. Applications in computer science

- **Randomized algorithms:** analyzing the probability an algorithm produces a correct result or its expected runtime. For example, an algorithm may pick a random pivot to reduce the chance of frequently hitting bad partition cases.
- **Machine learning and inference:** probabilistic models represent confidence levels of predictions, classifications, or hypotheses.
- **Networks and distributed systems:** probabilities of packet loss, node failure, waiting time, or simultaneous failures support designing redundancy mechanisms.
- **Testing and operations:** random sampling, load simulation, and risk analysis help evaluate systems when it is impossible to test every scenario.

Probabilistic results always depend on the model and assumptions. If input data is not representative, events are mistakenly treated as independent, or distributions shift over time, conclusions may no longer hold.

## 3. Linear algebra: representing and transforming data

Computers often process data with many attributes: an image consists of many pixels, a user has many features, and a simulation state may consist of thousands of quantities. Linear algebra provides ways to represent such data using vectors and matrices, along with operations to combine or transform them.

### 3.1. Vectors and basic operations

A **vector** is an ordered sequence of values. A user feature vector can be written:

\[
\mathbf{x}=
\begin{bmatrix}
\text{age}\\
\text{visit count}\\
\text{usage time}
\end{bmatrix}.
\]

Vectors can be added to vectors of the same dimension and multiplied by a scalar. The dot product of two vectors:

\[
\mathbf{a}\cdot\mathbf{b}=\sum_{i=1}^{n}a_ib_i
\]

produces a single number, often used to measure the degree of alignment between features or compute a score for an object.

The Euclidean length of a vector is:

\[
\|\mathbf{x}\|_2=\sqrt{\sum_{i=1}^{n}x_i^2}.
\]

The distance between two vectors can be computed by \(\|\mathbf{x}-\mathbf{y}\|_2\). These measurements commonly appear in nearest-neighbor search, clustering, and comparing embeddings.

### 3.2. Matrices and linear transformations

A **matrix** is a rectangular array of numbers with rows and columns. A matrix can represent a dataset, a system of equations, or a transformation of a vector. If \(A\) is an \(m\times n\) matrix and \(\mathbf{x}\) is a vector with \(n\) entries, the multiplication:

\[
\mathbf{y}=A\mathbf{x}
\]

produces a vector \(\mathbf{y}\) with \(m\) entries.

For example, a scoring system with three features and two output criteria can use a weight matrix:

\[
A=
\begin{bmatrix}
0.5&0.2&0.3\\
0.1&0.7&0.2
\end{bmatrix},\qquad
\mathbf{x}=
\begin{bmatrix}
2\\
4\\
5
\end{bmatrix}.
\]

Then:

\[
A\mathbf{x}=
\begin{bmatrix}
3.3\\
4.0
\end{bmatrix}.
\]

Matrix multiplication combines features according to weights to produce two scores. In practical applications, one must clearly specify the meaning, unit, and order of each dimension; a syntactically valid calculation can still be wrong in the model if columns are swapped or scales are mismatched.

### 3.3. Rank, basis, and eigenvalues

- **Linear combination** creates a new vector by multiplying vectors by coefficients and summing them.
- **Basis** is a linearly independent set of vectors that can represent every vector in the space under consideration.
- **Matrix rank** indicates the number of independent dimensions spanned by the rows or columns of the matrix.
- **Eigenvalues and eigenvectors** describe directions along which a linear transformation only scales or reverses orientation without changing direction.

These concepts help detect whether data contains redundant information, whether a system of equations has solutions, and which directions a transformation acts upon. Singular value decomposition (SVD) is also used to approximate matrices, reduce data dimensionality, and compress data.

### 3.4. Applications in computer science

- **Machine learning:** data samples are often represented as vectors; weights of linear models and many neural network layers are organized as vectors or matrices.
- **Computer graphics:** matrices represent translation, rotation, scaling, and projection in appropriate coordinate systems.
- **Image and signal processing:** images can be viewed as matrices of pixel values; filters and linear transformations process data structurally.
- **Graphs and recommender systems:** adjacency matrices represent connections between vertices; matrix factorization methods support finding latent structure and relationships.

When working with linear algebra, check dimensions before multiplying matrices, clarify whether vectors are row or column vectors, and check whether data needs normalization. Feature normalization can make distance measurements and learning algorithms more stable when attributes have very different scales.

## 4. Calculus: understanding change and accumulation

Calculus studies limits, variation, and accumulation of quantities. In computer science, many models have numerical parameters that need adjustment, or simulate a process changing over time. Derivatives and integrals are two core tools.

### 4.1. Limits and derivatives

Limits describe the value a function approaches as the input approaches a point. The derivative of a single-variable function at \(x\), if it exists, measures the instantaneous rate of change of the function with respect to the input:

\[
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}{h}.
\]

For example, for \(f(x)=x^2\), we have \(f'(x)=2x\). At \(x=3\), the instantaneous slope equals 6. This indicates that when \(x\) changes by a small amount around 3, the function value changes by approximately 6 times the change in \(x\).

Derivatives are used to analyze sensitivity, find extrema, and build parameter update algorithms. Derivatives may fail to exist at some points, such as at a sharp corner of a function; therefore, not every function can directly apply all derivative-based methods.

### 4.2. Partial derivatives and gradients

For a multivariable function \(L(\theta_1,\theta_2,\ldots,\theta_n)\), the partial derivative with respect to one variable measures how much the function changes when that variable changes while other variables are held fixed. The **gradient** collects the partial derivatives:

\[
\nabla L(\boldsymbol{\theta})=
\begin{bmatrix}
\frac{\partial L}{\partial\theta_1}\\
\frac{\partial L}{\partial\theta_2}\\
\vdots\\
\frac{\partial L}{\partial\theta_n}
\end{bmatrix}.
\]

The gradient points in the direction of steepest increase of the function at the point under consideration. Therefore, to decrease a loss function, a common method updates parameters in the direction opposite the gradient:

\[
\boldsymbol{\theta}_{t+1}
=\boldsymbol{\theta}_t-\eta\nabla L(\boldsymbol{\theta}_t),
\]

where \(\eta\) is the learning rate. If the learning rate is too large, the process may oscillate or overshoot a good region; if too small, learning may proceed very slowly.

The chain rule allows computing the derivative of a composite function. This is the basis of backpropagation in neural networks: derivatives of the loss function are propagated through computations in reverse order to determine the influence of each parameter.

### 4.3. Integrals and accumulated quantities

A definite integral can be interpreted as a continuous accumulated sum, such as the signed area under a graph:

\[
\int_a^b f(x)\,dx.
\]

If \(f(t)\) is the data processing rate over time, the integral from \(a\) to \(b\) represents the total amount of data processed during that interval, under a continuous model. In probability, the integral of a density function over an interval gives the probability that a continuous random variable takes a value in that interval.

### 4.4. Applications in computer science

- **Model training:** derivatives and gradients indicate how to adjust weights to reduce a loss function.
- **Sensitivity analysis:** derivatives show how outputs change when a parameter or input changes.
- **Simulation:** differential equations describe motion, growth, queues, or dynamical systems.
- **Signals and continuous probability:** integrals help compute signal energy, total accumulated quantities, or probabilities over a domain.

One must distinguish continuous models from discrete data. A program processing individual events or time steps may require finite differences and finite sums; calculus remains useful for constructing approximations, but errors when moving from continuous models to numerical computation must be considered.

## 5. Optimization: choosing the best option for an objective

Many software problems have multiple valid options with differing quality. A query can run under multiple plans, tasks can be distributed across multiple servers, and a machine learning model can have many parameter sets. Optimization formulates the choice problem using decision variables, an objective function, and constraints.

### 5.1. Components of an optimization problem

An optimization problem typically has three components:

1. **Decision variables:** values the system is allowed to choose, such as the number of tasks assigned to each server.
2. **Objective function:** the metric to minimize or maximize, such as total latency, cost, or resource usage.
3. **Constraints:** conditions an option must satisfy, such as CPU limits, memory, budget, or deadlines.

General minimization form:

\[
\min_{\mathbf{x}} f(\mathbf{x})
\quad\text{subject to}\quad
g_i(\mathbf{x})\leq 0,\; h_j(\mathbf{x})=0.
\]

The set of values satisfying all constraints is called the **feasible region**. An optimal solution is a feasible solution with the best objective function value within that region.

### 5.2. Local optima, global optima, and convexity

A **local optimum** is better than or equal to solutions in a nearby neighborhood. A **global optimum** is better than or equal to all feasible solutions. For non-convex problems, an algorithm may find a local solution without guaranteeing it is the global solution.

Convex problems have favorable structure: if the objective function and feasible region meet appropriate convexity conditions, every local minimum of a convex problem is also a global minimum. However, many real-world problems have discrete variables, non-convex functions, or very large search spaces, making finding an optimal solution difficult.

### 5.3. Common methods

- **Linear programming:** optimizing a linear objective function subject to linear constraints.
- **Integer programming:** some or all decision variables must take integer values, suitable for on/off decisions or task counts.
- **Gradient methods:** updating solutions based on derivatives, commonly used when the objective function is differentiable.
- **Heuristic and metaheuristic search:** finding good solutions in large spaces when finding an exact optimum is too expensive. These methods usually do not guarantee global optimality.
- **Multi-objective optimization:** balancing competing criteria such as speed, cost, accuracy, and energy consumption.

### 5.4. Task allocation example

Suppose a system needs to allocate work to two servers. Let \(x_1\) and \(x_2\) be the number of work units assigned to each server. Each server has a capacity limit \(x_1\leq 8\), \(x_2\leq 6\), and the system needs to process at least 10 work units:

\[
x_1+x_2\geq10,\qquad x_1,x_2\geq0.
\]

If the cost per unit on the two servers is 3 and 2 respectively, the objective is:

\[
\min 3x_1+2x_2.
\]

Because the second server has lower cost and can process at most 6 units, the lowest-cost option in this simple model is \(x_2=6\), \(x_1=4\), with a total cost of 24. The result is only meaningful when the assumptions of the example hold: cost is linear in the number of units, the two servers process independently, and there is no startup cost or data transfer latency. When adding those factors, the objective function or constraints must be adjusted.

### 5.5. Applications in computer science

- **Scheduling and resource allocation:** choosing servers, timing, and execution order to reduce wait time or cost.
- **Query and compiler optimization:** choosing execution plans or program transformations to reduce resource consumption.
- **Routing and networking:** choosing paths based on latency, capacity, or cost.
- **Machine learning:** choosing parameters that reduce a loss function, sometimes with regularization to limit model overfitting.
- **System design:** balancing objectives such as throughput, reliability, energy, and operational cost.

Optimization does not itself decide which objective is the right one. System builders must choose the objective function, specify constraints, and understand the consequences of prioritizing one criterion. Optimizing the wrong metric can produce a very good result numerically yet a poor one for users or the whole system.

## 6. Four fields combined in a single problem

In practice, one problem often requires multiple mathematical tools at once. For example, when building a demand forecasting system:

1. **Linear algebra** represents each observation as a feature vector, the dataset as a matrix, and the model as transformations.
2. **Probability** describes the data distribution, prediction uncertainty, and the likelihood of a scenario occurring.
3. **Calculus** computes gradients of the loss function with respect to parameters to know in which direction to change them.
4. **Optimization** uses gradients or other methods to find a parameter set with low loss, while potentially applying constraints or regularization.

Another example is load allocation for a server cluster. Probability helps model incoming traffic and machine failures; linear algebra can represent connections and per-machine load; calculus supports modeling how load changes over time; optimization chooses how to distribute requests to reduce latency and obey resource limits.

This combination also shows how these fields relate to discrete mathematics foundations. Sets define value domains, functions describe mappings, relations represent connections, logic expresses conditions, and proofs help verify algorithm correctness. When a model contains both discrete decisions and continuous quantities, multiple representations should be combined rather than forcing the entire problem into a single tool.

## 7. How to choose mathematical tools for a problem

When approaching a new problem, start from the question to answer:

| Problem cue | Tool to consider | Questions to clarify |
|---|---|---|
| Multiple possible outcomes or noisy data | Probability | What are the sample space and distribution assumptions? |
| Data with many attributes or multidimensional transformations | Linear algebra | What do vectors, matrices, and their dimensions represent? |
| Output changes with continuous parameters | Calculus | Is the function differentiable, and what does the derivative indicate? |
| Multiple options and evaluation criteria | Optimization | What are the decision variables, objective function, and constraints? |

A practical workflow can include:

1. **Formulate the problem:** describe inputs, outputs, and decisions to be made in clear language.
2. **Identify quantities:** distinguish discrete variables, continuous variables, observed data, and unknown quantities.
3. **State assumptions:** explicitly record independence conditions, distributions, scales, resource limits, or relationships between variables.
4. **Choose a model:** use probability, vectors and matrices, derivatives, or an optimization problem according to the actual structure.
5. **Solve and verify:** check units, dimensions, boundary conditions, domains, and solution feasibility.
6. **Evaluate in practice:** compare predictions with data, measure error, inspect outliers, and update the model when assumptions no longer hold.

## 8. Misconceptions to avoid

- **Confusing conditional probabilities:** \(P(A\mid B)\) and \(P(B\mid A)\) are usually different. Always clearly identify the known condition.
- **Treating expectation as a guaranteed outcome:** expectation is an average under the model; a single run can differ substantially from that value.
- **Ignoring the meaning of vector dimensions:** two vectors with the same number of entries but different feature orderings cannot be arbitrarily substituted for each other.
- **Confusing a zero derivative with a global optimum:** a point with zero gradient can be a local minimum, a local maximum, or a saddle point.
- **Forgetting constraints:** an optimal solution of the objective function that violates resource limits is not a usable option.
- **Optimizing a single metric alone:** reducing average latency may increase cost or make a group of requests slower; choose metrics that reflect actual goals.
- **Failing to check assumptions:** a mathematical model is only reliable within the scope of the assumptions and data supporting it.

## 9. Self-check exercises

**Exercise 1 — Probability.** A service has a probability of 0.02 that a request fails. Assuming requests are independent and have the same failure probability, what is the probability that two consecutive requests both succeed?

*Hint:* the probability that one request succeeds is \(0.98\); use the multiplication rule for two independent events. The result is \(0.98^2=0.9604\).

**Exercise 2 — Linear algebra.** The feature vector is \(\mathbf{x}=[2,3]^T\), and the weight vector is \(\mathbf{w}=[4,1]^T\). What is the score \(\mathbf{w}^T\mathbf{x}\)?

*Hint:* compute the dot product \(4\times2+1\times3=11\).

**Exercise 3 — Calculus.** For the single-variable loss function \(L(\theta)=(\theta-5)^2\), what is the derivative, and at \(\theta=2\), does the gradient point in the increasing or decreasing direction?

*Hint:* \(L'(\theta)=2(\theta-5)\), so at 2 the derivative equals \(-6\). To decrease the function at this point, update in the direction opposite the sign of the gradient, i.e., increase \(\theta\) with a sufficiently small step.

**Exercise 4 — Optimization.** A job needs at least 12 units of capacity. Machine A provides at most 7 units at cost 4 per unit; machine B provides at most 8 units at cost 3 per unit. If costs are linear and there are no other costs, determine how many units should be assigned to each machine to minimize cost.

*Hint:* set \(x_A+x_B\geq12\), \(0\leq x_A\leq7\), \(0\leq x_B\leq8\), minimize \(4x_A+3x_B\). Prioritize using full capacity of the cheaper machine B: \(x_B=8\), \(x_A=4\), total cost equals 40.

**Exercise 5 — Synthesis.** When training a classification model from data with multiple features, explain the role of vectors/matrices, probability, gradients, and optimization.

*Hint:* vectors/matrices represent samples and parameters; probability describes outputs or uncertainty; gradients measure the direction of change of the loss function; optimization uses that information to adjust parameters.

## 10. Learning conclusions

Probability helps reason under uncertainty; linear algebra helps represent and transform multidimensional data; calculus helps understand change and accumulation; optimization helps select options according to objectives and constraints. Their value in computer science comes from turning a real-world situation into a model that can be analyzed, computed, and verified.

When applying them, always be able to explain what each variable represents, which assumptions are being used, what the result means, and where the limits of the model lie. That is how mathematical notation connects with algorithmic thinking and reliable system design.
