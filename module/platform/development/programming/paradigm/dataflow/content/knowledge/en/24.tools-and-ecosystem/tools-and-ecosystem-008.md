# Computational Graphs in Machine Learning and Automatic Differentiation

## 1. Why Does Machine Learning Use Computational Graphs?

A machine learning model executes chains of tensor operations: matrix multiplication, bias addition, activations, normalization, attention, loss calculation, and parameter updates. These operations depend on one another. Each operation's output becomes the input to subsequent operations, forming a network of data relationships.

A **computational graph** represents this network as nodes and edges. Nodes can represent data, parameters, or operations; edges represent data flowing between operations. A runtime can use the graph to execute in dependency order, retain intermediate values, optimize operations, and compute gradients.

**Automatic differentiation (autodiff)** computes derivatives of a program by applying differentiation rules to each primitive operation in the graph. In deep learning, reverse-mode autodiff is commonly used to compute gradients of a scalar loss with respect to millions of parameters.

These ideas connect directly to DATAFLOW_PROGRAMMING: dependencies form a graph, a node runs only when its required inputs are ready, and independent branches can be scheduled in parallel.

```mermaid
flowchart LR
    X["Input x"] --> M["Linear: W x + b"]
    W["Parameters W, b"] --> M
    M --> A["Activation"]
    A --> L["Loss"]
    Y["Target y"] --> L
    L --> B["Backward / autodiff"]
    B --> GW["Gradient dL/dW"]
    B --> GB["Gradient dL/db"]
```

This lesson belongs to the **Tools and Ecosystem** chapter of the **DATAFLOW_PROGRAMMING** module. The module covers the dataflow programming paradigm, pipeline design, stream composition, scheduling, backpressure, distributed processing, and implementations with `CompletableFuture` or Reactive Streams. This lesson extends graph thinking to the ML ecosystem: how frameworks record tensor operations, compute gradients, optimize, and execute graphs.

After this lesson, you will be able to:

- Read a computational graph and identify nodes, edges, inputs, parameters, and outputs.
- Understand forward evaluation and reverse-mode autodiff.
- Distinguish forward-mode from reverse-mode and know when to use each.
- Explain the chain rule, gradient accumulation, and vector-Jacobian products.
- Distinguish eager/dynamic graphs from static/compiled graphs.
- Recognize the roles of PyTorch, TensorFlow, JAX, ONNX, XLA, and MLIR.
- Inspect gradients and spot graph breaks, memory bottlenecks, and shape errors.
- Understand graph partitioning, gradient synchronization, and data-parallel training.

## 2. Components of a Computational Graph

A computational graph typically contains:

- **Nodes:** tensor variables, parameters, constants, or operations.
- **Edges:** data transfer relationships from one node to another.
- **Inputs:** model input data.
- **Parameters:** learnable values, typically updated by an optimizer.
- **Outputs:** predictions or intermediate results.
- **Loss:** a scalar value measuring discrepancy between predictions and targets.

For feed-forward models without cycles, the graph is typically a DAG (directed acyclic graph). Nodes execute in topological order: a node runs only when all required input dependencies are ready.

### 2.1. Example of a Small Calculation

Consider:

```text
u = w * x
z = u + b
a = relu(z)
loss = (a - y) ** 2
```

The graph has edges:

```mermaid
flowchart LR
    X["x"] --> U["multiply"]
    W["w"] --> U
    U --> Z["add"]
    B["b"] --> Z
    Z --> R["ReLU"]
    R --> L["square loss"]
    Y["y"] --> L
```

The forward pass computes `u`, `z`, `a`, and `loss` in order. The backward pass starts from `loss` and propagates gradients backward through the operations to `w`, `b`, and any inputs requiring derivatives.

### 2.2. A Graph Is Not Just a Layer Diagram

A neural network is often drawn as coarse layers, but the computational graph is finer-grained:

- One layer may contain multiple primitive operations.
- One tensor may be consumed by multiple nodes.
- Two branches may converge at addition or concatenation.
- Weight sharing causes multiple nodes to reference the same parameter.
- Residual connections create edges bypassing one or more layers.
- Control flow can be represented via conditional nodes, loops, or subgraphs.

Thus, the graph reflects actual computational dependencies, not just the sequence of layers in a model summary.

### 2.3. DAGs and Loops

The forward pass of a batch can often be represented as a DAG once loops are unrolled or encapsulated inside control-flow operations. RNNs, while loops, and dynamic control flow can be represented by frameworks using loop nodes, subgraphs, or a sequence of operations constructed at runtime.

Do not assume every ML program is a static, fixed-size DAG. Dynamic shapes, conditional branches, and loops can alter the graph across runs or require compilers to manage multiple graph variants.

## 3. Tensors, Shapes, and Operation Semantics

Computational graphs operate on tensors. Tensor shape, dtype, device, and memory layout affect both correctness and performance.

Example:

| Tensor | Shape | Meaning |
|---|---|---|
| x | [batch, features] | Input data batch |
| W | [features, hidden] | Weight matrix |
| b | [hidden] | Bias |
| h | [batch, hidden] | Hidden representation |
| y | [batch, classes] | Logits or predictions |

Matrix multiplication:

\[
H=XW+b
\]

is valid only when the trailing dimension of `X` matches the leading dimension of `W` and broadcasting of `b` aligns. A graph can have valid node ordering yet still fail due to incompatible shapes or dtypes.

### 3.1. Shape Inference

Frameworks and compilers can infer output shapes from input shapes and operator semantics. Shape inference helps:

- Catch dimension errors before launching kernels.
- Select suitable kernels.
- Allocate memory.
- Plan memory layouts.
- Optimize or specialize graphs for given shapes.

With dynamic shapes, compilers may preserve symbolic dimensions, insert guards, or compile multiple specializations. Certain optimizations are restricted if shapes change arbitrarily.

### 3.2. Dtype and Mixed Precision

FP32, FP16, BF16, and integer types have different ranges, precisions, and costs. Mixed precision can increase throughput and reduce memory, though gradients/losses may need numerical stabilization techniques such as loss scaling or keeping sensitive reductions in higher precision.

### 3.3. Layout and Device

Tensors can live on CPU, GPU, or other accelerators. Memory layout and format affect how kernels read and write data. A small operation can become slow if tensors must be copied across devices or transposed repeatedly.

## 4. Forward Evaluation: Running the Graph by Dependencies

The forward pass executes nodes in dependency order to compute outputs and loss. The runtime may:

- Execute sequentially in topological order.
- Execute independent nodes in parallel.
- Fuse multiple operators into a single kernel.
- Transfer data between CPU and accelerators.
- Save activations needed for the backward pass.

Example linear model:

\[
\hat{y}=XW+b
\]

With mean squared error:

\[
L(W,b)=\frac{1}{N}\sum_{i=1}^{N}(\hat{y}_i-y_i)^2
\]

The forward pass computes predictions and loss. To compute gradients afterward, the framework generally stores or retains the ability to recompute required intermediate values.

### 4.1. Dependencies Determine Ordering

Two independent nodes can execute in parallel when runtime resources allow. An addition node joining two branches must wait for both inputs. This mirrors dataflow graph scheduling: dependencies determine readiness.

### 4.2. Activations and Memory

Activations are intermediate tensors produced during the forward pass. Reverse-mode autodiff often needs a subset of activations to compute gradients. Deep models, large batches, or large tensors can make activation memory dominate GPU memory usage.

### 4.3. Recomputing Instead of Storing Everything

Some frameworks support activation checkpointing / rematerialization: retaining only selected activations and recomputing others during the backward pass. This saves memory at the expense of extra compute—a storage-vs-compute trade-off analogous to buffering vs. recomputation in a dataflow pipeline.

## 5. The Chain Rule Is the Foundation of Autodiff

Suppose:

\[
u=g(x),\qquad z=f(u)
\]

By the chain rule:

\[
\frac{dz}{dx}=\frac{dz}{du}\frac{du}{dx}
\]

Across a multi-node graph, derivatives propagate through each node by multiplying/composing local derivatives according to each operation's differentiation rule.

### 5.1. Numerical Example

Given:

\[
u=wx,\qquad z=u+b,\qquad L=z^2
\]

We have:

\[
\frac{\partial L}{\partial z}=2z
,\qquad
\frac{\partial z}{\partial u}=1
,\qquad
\frac{\partial u}{\partial w}=x
\]

Therefore:

\[
\frac{\partial L}{\partial w}=2z\cdot1\cdot x=2x(wx+b)
\]

and:

\[
\frac{\partial L}{\partial b}=2z=2(wx+b)
\]

Autodiff applies these local rules automatically over the executed graph.

### 5.2. Autodiff Differs from Finite Differences

Autodiff does not approximate derivatives by perturbing inputs slightly and taking differences. It applies exact local derivatives of primitive operations via the chain rule. Results remain subject to floating-point rounding and operator semantics, without finite-difference perturbation error.

Finite differences remain valuable for gradient checking on small tensors, not as the main training method for large models.

## 6. Forward-Mode and Reverse-Mode Autodiff

Autodiff has two primary directions for propagating derivatives:

- **Forward mode:** propagates tangents/derivatives along an input direction from the start of the graph to outputs.
- **Reverse mode:** propagates adjoints/gradients from outputs backward to target inputs.

### 6.1. Forward Mode

Forward mode tracks values and derivatives simultaneously along a chosen input direction. When inputs are few and outputs are many, forward mode can be efficient.

### 6.2. Reverse Mode

Reverse mode runs forward to compute intermediate values, then runs backward to propagate gradients from outputs to many inputs. With a scalar loss and millions of parameters, reverse mode fits well because a single backward pass computes gradients for all parameters.

### 6.3. Comparison

| Criterion | Forward Mode | Reverse Mode |
|---|---|---|
| Propagation direction | Input → output | Output → input |
| Seed value | Tangent along input direction | Adjoint at output |
| Well suited for | Few inputs, many outputs | Many inputs, few outputs |
| Deep learning training | Less common for full-parameter gradients | Standard for scalar loss |
| Memory | Typically little need to retain backward activations | Often stores/recomputes activations |
| Fundamental product | JVP | VJP |

Neither mode is universally best. Some systems combine both to compute Jacobians or higher-order derivatives of structured functions.

## 7. Reverse-Mode: Tapes, Adjoints, and Vector-Jacobian Products

In reverse mode, the framework records executed operations and metadata required to compute derivatives. This structure is often called a tape or autograd graph.

For a node:

\[
y=f(x)
\]

Given upstream gradient:

\[
\bar{y}=\frac{\partial L}{\partial y}
\]

the gradient propagated back to `x` is:

\[
\bar{x}=\bar{y}\frac{\partial y}{\partial x}
\]

For tensors, this general expression is computed as a vector-Jacobian product (VJP), avoiding materializing full Jacobian matrices unnecessarily.

### 7.1. Why Not Materialize the Full Jacobian?

If an output has M elements and an input has N elements, the Jacobian has M×N entries. For large tensors, materializing this matrix is prohibitive in memory and compute. For a scalar loss gradient, VJP directly multiplies the Jacobian transpose by the upstream vector far more efficiently.

### 7.2. Backpropagating Through Multi-Input Nodes

If a node takes multiple inputs, its backward rule supplies gradients to each input requiring gradients. For example:

\[
z=x+y
\]

gives:

\[
\frac{\partial z}{\partial x}=1,\qquad
\frac{\partial z}{\partial y}=1
\]

Gradients from `z` propagate back to both `x` and `y`.

### 7.3. Graph Lifetime

Some frameworks free the graph/tape immediately after backward execution to save memory. Computing gradients multiple times over the same graph may require retaining the graph or rerunning the forward computation. Keeping graphs alive longer increases memory usage and holds references to intermediate tensors.

## 8. Gradient Accumulation at Converging Branches

If a tensor feeds multiple branches, gradients from all branches must be summed at that shared tensor.

Example:

\[
a=f(x),\qquad b=g(x),\qquad L=h(a,b)
\]

Total gradient with respect to `x`:

\[
\frac{dL}{dx}=
\frac{\partial L}{\partial a}\frac{da}{dx}
+
\frac{\partial L}{\partial b}\frac{db}{dx}
\]

This is why the backward engine must accumulate gradients from all consumers before propagating further upstream to the producer.

### 8.1. Parameter Sharing

An embedding table or weight matrix can be used at multiple locations in a graph. The parameter's gradient is the sum of contributions from all uses. Sharing a parameter does not mean each site maintains a separate parameter copy updated independently by the optimizer.

### 8.2. Gradient Accumulation Across Mini-Batches

During training, some frameworks/runtimes—notably PyTorch—accumulate gradients into parameter buffers across backward calls until an optimizer step. Thus, gradients must be cleared before a new cycle to start from zero; otherwise, prior batches' gradients accumulate unintentionally. Other frameworks return gradients as explicit values for the caller to pass to an optimizer rather than mutating parameter buffers.

Intentional gradient accumulation across multiple micro-batches is also used to simulate larger batch sizes under memory limits. In that case, divide the loss appropriately to scale gradients for the effective total batch.

## 9. Eager, Dynamic Graphs, and Static/Compiled Graphs

Frameworks construct and execute graphs in different ways.

### 9.1. Eager Execution

Eager mode executes operations immediately as code invokes them. A graph/tape may be recorded alongside execution for autodiff. This facilitates debugging, native language control flow, and inspecting intermediate tensors.

### 9.2. Dynamic Graphs

A dynamic graph is built on the fly from the operations actually executed during a run. Conditionals (`if`) and loops can yield different graphs across inputs. This is the familiar model of PyTorch eager autograd.

### 9.3. Static Graphs

A static graph is traced or constructed ahead of time, then optimized and executed by the runtime. Compilers can analyze the entire graph, perform constant folding, operator fusion, and memory planning. In exchange, Python side effects and dynamic control flow must be captured cleanly.

### 9.4. Graph Compilation

Modern frameworks allow writing eager-style code while compiling parts or all of the graph. Runtimes can specialize by shape/dtype, compile kernels, and reuse executables. Initial runs may incur tracing/compilation latency; subsequent runs speed up when cached and input shapes match.

| Execution Mode | Strengths | Points to Watch |
|---|---|---|
| Eager/dynamic | Direct debugging, flexible control flow | Dispatch overhead, narrower whole-graph optimization |
| Static graph | Broader whole-graph analysis and optimization | Complex tracing/capture and debugging |
| Eager + compile | Combines eager ergonomics with compiler passes | Graph breaks, compile latency, specialization |

## 10. Major Frameworks and Ecosystems

| Ecosystem | Graph / Autodiff | Highlights |
|---|---|---|
| PyTorch | Dynamic autograd, `torch.compile`, and graph representations | Flexible Python UX, massive model ecosystem |
| TensorFlow | Eager, `GradientTape`, `tf.function` graphs | Graph execution, deployment, integrated tooling |
| JAX | Functional transforms such as `grad`, `jit`, `vmap` | Composable transformations and compiler-oriented workflow |
| ONNX | Graph interchange format | Exchanging models across compatible frameworks/runtimes |
| XLA | Compiler for linear algebra / tensor programs | Fusion, layout, and accelerator code generation |
| MLIR | Multi-level compiler infrastructure | Representing and transforming graphs/tensors across abstraction levels |

Ecosystems evolve across versions. When selecting tools, verify operator coverage, accelerator support, export paths, deployment targets, licenses, and debugging tooling for your exact version.

### 10.1. PyTorch

PyTorch records operations on tensors requiring gradients and builds an autograd graph dynamically. Calling `backward()` computes gradients. `torch.compile` can capture and compile graphs for acceleration; graph breaks can leave portions executing outside compiled regions.

### 10.2. TensorFlow

TensorFlow supports eager execution alongside `GradientTape` to record differentiated operations. `tf.function` traces Python functions into graphs for optimization and execution. The TensorFlow ecosystem also offers visualization, profiling, and serving tools.

### 10.3. JAX

JAX relies on functional transformations such as `grad`, `jit`, and `vmap`. Functions are typically written in a pure functional style without mutable side effects so tracing and compilation have predictable semantics. XLA frequently compiles computations for accelerators.

### 10.4. ONNX and Interchange

ONNX describes models as graphs and operator sets for exchange across compatible tools/frameworks/runtimes. Successful export does not guarantee every operator, dynamic shape, or custom op behaves identically in every runtime. Verify opset, dtype, layout, and numerical parity after export.

## 11. PyTorch Example: Forward and Backward

The example below computes the loss of a tiny linear model and uses autograd to obtain gradients for `w` and `b`:

```python
import torch

x = torch.tensor([1.0, 2.0, 3.0])
target = torch.tensor([2.0, 4.0, 6.0])

w = torch.tensor(0.5, requires_grad=True)
b = torch.tensor(0.0, requires_grad=True)

prediction = w * x + b
loss = ((prediction - target) ** 2).mean()

loss.backward()

print("loss:", loss.item())
print("dw:", w.grad.item())
print("db:", b.grad.item())
```

While computing `loss`, PyTorch records operations involving tensors with `requires_grad=True`. Calling `backward()` propagates gradients from `loss` back to `w` and `b`.

### 11.1. Gradients Accumulate

In PyTorch, `.grad` on leaf tensors accumulates across backward calls. Training loops normally clear gradients before each optimizer step:

```python
optimizer.zero_grad(set_to_none=True)
loss = model(inputs, targets)
loss.backward()
optimizer.step()
```

To accumulate gradients across micro-batches, call `zero_grad` only at the start of each accumulation cycle and scale loss by the effective total batch.

### 11.2. Detach and no_grad

`detach()` creates a tensor disconnected from the prior gradient graph. `torch.no_grad()` disables graph recording inside a block; `inference_mode` provides further inference optimizations with extra constraints. Misusing these in training can block gradients from reaching intended parameters.

## 12. TensorFlow Example: GradientTape and tf.function

`GradientTape` records operations executed within its context to compute gradients:

```python
import tensorflow as tf

w = tf.Variable(0.5)
b = tf.Variable(0.0)
x = tf.constant([1.0, 2.0, 3.0])
target = tf.constant([2.0, 4.0, 6.0])

with tf.GradientTape() as tape:
    prediction = w * x + b
    loss = tf.reduce_mean(tf.square(prediction - target))

dw, db = tape.gradient(loss, [w, b])
print(loss.numpy(), dw.numpy(), db.numpy())
```

By default, `GradientTape` watches trainable variables accessed inside the context. For regular tensors, `tape.watch(tensor)` may be required. A non-persistent tape allows computing gradients once; a persistent tape permits multiple gradient calls at higher resource cost and should be released explicitly.

### 12.1. Tracing with tf.function

```python
@tf.function
def train_step(x, target):
    with tf.GradientTape() as tape:
        prediction = model(x, training=True)
        loss = loss_fn(target, prediction)
    gradients = tape.gradient(loss, model.trainable_variables)
    optimizer.apply_gradients(
        zip(gradients, model.trainable_variables)
    )
    return loss
```

`tf.function` traces functions into graphs as needed. Changing shapes, dtypes, or Python arguments can trigger retracing. Use input signatures when shape contracts permit and avoid Python side effects sensitive to trace counts.

## 13. JAX Example: grad, jit, and vmap

JAX transforms pure functions to compute derivatives. `jax.grad` typically applies to functions returning a scalar output:

```python
import jax
import jax.numpy as jnp

def loss_fn(params, x, target):
    w, b = params
    prediction = w * x + b
    return jnp.mean((prediction - target) ** 2)

params = (jnp.array(0.5), jnp.array(0.0))
x = jnp.array([1.0, 2.0, 3.0])
target = jnp.array([2.0, 4.0, 6.0])

loss_and_grad = jax.value_and_grad(loss_fn)
loss, gradients = loss_and_grad(params, x, target)
print(loss, gradients)
```

### 13.1. JIT Compilation

```python
compiled_loss_and_grad = jax.jit(jax.value_and_grad(loss_fn))
loss, gradients = compiled_loss_and_grad(params, x, target)
```

`jit` traces and compiles computations into reusable executables. Changes to input shapes, dtypes, or static arguments trigger new compilations. Monitor compilation counts/times and avoid accidentally generating excessive graph variants.

### 13.2. Vectorization

`vmap` transforms a single-example function into a batched computation without writing Python loops over examples:

```python
def predict_one(params, x):
    w, b = params
    return w * x + b

predict_batch = jax.vmap(predict_one, in_axes=(None, 0))
predictions = predict_batch(params, x)
```

`grad`, `jit`, and `vmap` compose cleanly, though transformation ordering and shape semantics must be understood. Not all Python side effects are compatible with tracing.

## 14. Computational Graph Optimization

Compilers and runtimes transform graphs to cut compute, memory, or data movement.

| Technique | Effect |
|---|---|
| Constant folding | Precomputes expressions depending solely on constants |
| Dead code elimination | Removes nodes not affecting outputs |
| Common subexpression elimination | Reuses results of repeated computations |
| Operator/kernel fusion | Merges operations to reduce launches and memory traffic |
| Layout optimization | Chooses memory layouts tailored to accelerators/kernels |
| Precision lowering | Uses lower dtypes where safe |
| Memory planning | Reuses buffers with non-overlapping lifetimes |
| Rematerialization | Recomputes activations to save memory |
| Algebraic simplification | Simplifies expressions under safe algebraic rules |

### 14.1. Operator Fusion

Given:

```text
y = relu(x * scale + bias)
```

the runtime can fuse multiply, add, and ReLU into one kernel. This reduces kernel launches and intermediate tensor reads/writes. For GPU workloads, reducing memory traffic often matters more than reducing arithmetic counts.

### 14.2. Fusion Is Not Always Faster

Overly large kernels can increase register pressure, reduce occupancy, or lengthen compilation. Some operations may need to materialize intermediates for reuse across branches. Compilers must balance fusion against memory, parallelism, and data reuse.

### 14.3. Floating-Point Semantics

Reordering additions/multiplications can slightly alter floating-point outputs because finite-precision arithmetic is not strictly associative. Mixed precision and fusion also shift numerical error. Validate against numerical tolerances rather than demanding bit-for-bit identity.

## 15. Limits of Autodiff and Common Pitfalls

Autodiff differentiates executed operations using framework-defined rules. Not every operation is differentiable or yields useful gradients.

### 15.1. Discrete Operations

Comparisons, `argmax`, integer indexing, or discrete sampling generally lack useful direct gradients. Models may use surrogate gradients, the reparameterization trick, or alternative estimators to train across discrete variables.

### 15.2. Nondifferentiable Points

ReLU is not classically differentiable at 0. Frameworks typically choose a subgradient convention at such points. For piecewise operations, know the implementation's gradient convention.

### 15.3. Detach / Stop-Gradient

`detach` or `stop_gradient` severs gradient flow through a node. This can be intentional in target networks, reinforcement learning, or isolating loss terms—or a bug if it accidentally prevents parameter updates.

### 15.4. In-Place Mutation and Aliasing

Mutating tensors in place can conflict with values saved for the backward pass. Frameworks may detect version mismatches or forbid in-place mutations on tensors participating in the graph. Use out-of-place operations when semantics and autograd require.

### 15.5. Vanishing and Exploding Gradients

Gradients can shrink or grow exponentially across deep chains of Jacobian products. Monitor gradient norms, activation ranges, and loss. Techniques such as proper initialization, normalization, residual connections, gradient clipping, and architectural choices help stabilize training.

### 15.6. NaN and Inf

NaNs/Infs can arise from overflow, out-of-domain logs/sqrts, division by zero, excessive learning rates, or unstable mixed precision. Inspect losses, activations, and gradients per stage to pinpoint the first node producing non-finite values.

## 16. Distributed Training and Graph Partitioning

When models or batches grow large, graphs execute across multiple devices or workers. The runtime partitions computation and exchanges tensors/gradients over the network.

### 16.1. Data Parallelism

Each worker holds a copy of the model and processes a data shard. After backward passes, gradients are synchronized—commonly via all-reduce or an equivalent collective—so workers apply consistent parameter updates.

```mermaid
flowchart TD
    D["Global batch"] --> S["Shard batches"]
    S --> W1["Worker 1: forward/backward"]
    S --> W2["Worker 2: forward/backward"]
    S --> W3["Worker 3: forward/backward"]
    W1 --> A["All-reduce gradients"]
    W2 --> A
    W3 --> A
    A --> U["Optimizer update"]
```

### 16.2. Model and Tensor Parallelism

Model parallelism splits layers or parameters across multiple devices. Tensor parallelism splits individual large operations, such as matrix multiplications, across devices. These strategies insert communication nodes into the graph and must balance compute against network transfers.

### 16.3. Pipeline Parallelism

Pipeline parallelism divides a model into stages across workers/devices. Micro-batches flow through stages sequentially in a pipeline. Imbalanced stages leave workers idle and require sending activations over the network.

### 16.4. Communication Is Part of the Graph

All-reduce, all-gather, reduce-scatter, and send/receive appear as operations inside distributed execution graphs. A compute-fast graph can still run slowly if communication, synchronization, or stragglers dominate runtime.

### 16.5. Determinism and Reproducibility

Reduction order, asynchronous updates, random seeds, and nondeterministic kernels can vary results across runs. When reproducibility matters, record framework versions, compilers, hardware, seeds, data ordering, and precision modes.

## 17. Observing, Debugging, Profiling, and Interchanging Graphs

Pick tools matched to the question:

| Tool / Capability | Purpose |
|---|---|
| PyTorch autograd inspection / torchviz | Inspecting graphs and gradient relationships at appropriate scale |
| PyTorch Profiler | Measuring operators, kernels, CPU/GPU time, and memory |
| TensorBoard graph/profiler | Viewing graphs, traces, and performance in the TensorFlow ecosystem |
| JAX `make_jaxpr` | Inspecting traced operation representations |
| JAX profiler | Analyzing compilation and runtime execution |
| ONNX checker/visualizer | Validating and viewing exported graphs |
| Compiler IR tools | Inspecting graphs before and after optimization passes |

### 17.1. Debugging Shapes and Dtypes

Check shapes, dtypes, devices, and broadcasting at critical junctions. A shape bug may appear only on a trailing partial batch or unusual sequence length. Test boundary shapes and dynamic dimensions.

### 17.2. Debugging Gradients

- Verify parameters have `requires_grad`/trainable enabled.
- Confirm the loss actually depends on the parameters.
- Check for unintended `detach`/stop-gradient calls.
- Check for `None`, zero, `NaN`, or `Inf` gradients.
- Compare against finite differences on small tensors.
- Verify gradient scaling and loss reduction modes.

### 17.3. Profile Before Optimizing

Measure forward, backward, optimizer, data loading, and communication times separately. Inspect GPU utilization, kernel launches, memory bandwidth, peak memory, compile time, and synchronization. Never optimize solely from node counts or diagram aesthetics.

### 17.4. Export and Interoperability

ONNX helps move models across runtimes, yet you must verify operator support, opset, dynamic axes, custom operators, preprocessing, and numerical parity. Syntactically valid export does not prove equivalent production outputs.

## 18. Workflow for Working with Computational Graphs

A practical workflow:

1. Write the model and define inputs, parameters, outputs, and loss.
2. Verify shapes, dtypes, devices, and operator semantics.
3. Run a small batch in eager mode to validate outputs.
4. Check gradients and confirm target parameters receive expected gradients.
5. Profile forward/backward passes to find compute, memory, or input-pipeline bottlenecks.
6. Apply compilation/fusion/mixed precision one change at a time.
7. Compare outputs and gradients within defined numerical tolerances.
8. Test diverse shapes, batch sizes, and control-flow branches.
9. If distributed, measure communication and verify cross-worker consistency.
10. Export/deploy and run parity tests on the target runtime.

### 18.1. Acceptance Criteria

- Loss and gradients are finite.
- Gradients are not unintentionally severed.
- Shapes, dtypes, and devices are valid.
- Optimized outputs remain within numerical tolerance.
- Peak memory stays within budget.
- Throughput/latency improves on representative workloads.
- Distributed results and checkpoints meet requirements.
- Exported graphs are supported by the target runtime.

## 19. Self-Practice Exercises

**Exercise 1 — Reading a Graph.** Given `u = w*x`, `z = u+b`, `loss = (z-y)^2`, list the nodes, edges, inputs, and parameters. Which nodes must run before `loss`?

**Exercise 2 — Chain Rule.** Compute `d(loss)/dw` and `d(loss)/db` for the graph in Exercise 1.

**Exercise 3 — Choosing Autodiff Mode.** A function has 3 scalar inputs and 10,000 outputs; you need the Jacobian-vector product along one input direction. Which mode fits better and why?

**Exercise 4 — Scalar Loss and Many Parameters.** A model has 50 million parameters and a single scalar loss. Why is reverse-mode usually the right choice for computing gradients?

**Exercise 5 — Gradient Accumulation.** In PyTorch, what happens if `backward` is called twice without `zero_grad`? When is gradient accumulation intentional?

**Exercise 6 — Dynamic vs. Static Graphs.** Name one advantage of eager/dynamic graphs and one advantage of static/compiled graphs. How do graph breaks or retracing impact performance?

**Exercise 7 — Stop-Gradient.** If a tensor between an encoder and the loss is accidentally detached, what symptoms appear in the encoder's gradients?

**Exercise 8 — Distributed Training.** Data-parallel workers compute gradients on different shards. Why must gradients be synchronized before the optimizer update in synchronous data parallel training?

**Exercise 9 — Export.** A model exports to ONNX cleanly, yet outputs differ from the original framework. List at least four causes to investigate.

**Exercise 10 — Profiling.** GPU utilization is low, CPU usage is high, and the profiler shows many tiny tensor operations. Which graph optimization directions are worth testing?

### Suggested Answers

- **Exercise 1:** Nodes are `x`, `w`, multiply, `b`, add, `y`, and square loss. Edges run from `x`/`w` to multiply, multiply/`b` to add, and add/`y` to loss. Multiply and add must complete before loss.
- **Exercise 2:** `z = wx+b`; therefore `d(loss)/dw = 2(z-y)x` and `d(loss)/db = 2(z-y)`.
- **Exercise 3:** Forward mode is usually better because computing a JVP needs only one input direction and there are far fewer inputs than outputs.
- **Exercise 4:** Reverse mode computes gradients of one scalar output with respect to all inputs/parameters in a single backward traversal, far more efficiently than running separate forward derivatives per parameter.
- **Exercise 5:** `.grad` accumulates across backward calls. This is intentional for micro-batch gradient accumulation; otherwise, call `zero_grad` before each new step.
- **Exercise 6:** Eager/dynamic graphs simplify debugging and flexible control flow; static/compiled graphs enable broader graph analysis, fusion, and optimization. Graph breaks exclude regions from compilation; retracing adds compile overhead and spawns extra graph variants.
- **Exercise 7:** Gradients do not flow across the detached tensor; encoder parameters receive `None`/zero gradients or fail to update from that loss.
- **Exercise 8:** Synchronization ensures all workers update with the aggregated global-batch gradient; updating independently causes model replicas to diverge.
- **Exercise 9:** Check opset/operator semantics, preprocessing, dtype/precision, dynamic shapes, memory layouts, custom ops, broadcasting, and kernel numerical differences.
- **Exercise 10:** Try operator fusion / `torch.compile` or graph compilation, batching small operations, reducing Python dispatch overhead, optimizing the data pipeline, and profiling kernel launches/memory transfers before changing code.

## 20. Summary

Computational graphs represent dependencies among tensors, parameters, and operations. The forward pass computes outputs in dependency order; autodiff applies the chain rule to propagate derivatives. Reverse mode suits deep learning especially well because one scalar loss requires gradients with respect to vast numbers of parameters. At converging branches, gradients accumulate; activations and graph lifetimes create trade-offs between memory and recomputation.

In **DATAFLOW_PROGRAMMING**, graph thinking clarifies how ML frameworks schedule, optimize, and distribute computations. PyTorch, TensorFlow, and JAX build and transform graphs differently; ONNX aids model interchange, while XLA and MLIR participate in the compiler ecosystem. Always check shapes, dtypes, gradients, graph breaks, memory, and communication with a profiler before optimizing. A graph is truly sound only when it is both mathematically correct and meets performance, stability, and deployment requirements.
