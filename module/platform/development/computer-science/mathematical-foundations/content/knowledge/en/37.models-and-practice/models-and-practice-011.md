# Cross-checking exact solutions, numerical methods, and simulations

In the **Modeling and Practice** chapter, this lesson compares three ways to study a problem: finding an exact solution from a mathematical model, computing an approximate solution using numerical algorithms, and running a simulation to observe the behavior of the model under various conditions. The three approaches are closely related but answer different questions. An exact solution gives the mathematical consequence of the model when it can be derived by reasoning or formulas; a numerical solution produces approximate values with analyzed errors; a simulation executes the model on a computer to explore trajectories, scenarios, or outcome distributions. A simulation can use a numerical solver internally, so the three approaches are not always mutually exclusive.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains learners to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Cross-checking the three approaches helps choose an appropriate method, understand the limits of computed results, and clearly explain what has been proven, what is approximated, and what is observed through the model.

After this lesson, learners can:

- Distinguish problem, model, exact solution, numerical solution, and simulation.
- Explain that an exact solution is always exact with respect to the model's assumptions, not automatically exact with respect to the real world.
- Identify when an analytical solution or exact representation can be used.
- Describe how numerical algorithms approximate solutions and how errors are evaluated.
- Explain that a simulation is a computational experiment on a model, which can be deterministic or stochastic.
- Compare the outputs, costs, reliability, and limitations of the three approaches.
- Distinguish arithmetic error, sampling uncertainty, and model error.
- Use a common example to cross-check an exact formula, Euler's method, and a multi-scenario simulation.
- Verify results using reference solutions, grid-step convergence, residuals, and sensitivity analysis.
- Clearly report assumptions, methods, parameters, errors, and scope of applicability.

## 1. Starting from the same problem

Before choosing a solving method, one should state the problem in terms of its components:

1. **Inputs:** data, parameters, initial conditions, and boundary conditions.
2. **Model:** equations, systems of equations, state-transition rules, or probability distributions.
3. **Desired output:** solution, trajectory, optimal value, probability, or statistics.
4. **Acceptance criteria:** exactness condition, allowable error, or required confidence level.

For example, the cooling model of an object at temperature `T(t)` in an environment at constant temperature `T_a` can be described by:

\[
\frac{dT}{dt}=-k(T-T_a),\qquad T(0)=T_0,
\]

where `k>0` is the cooling coefficient and `T_0` is the initial temperature. The question may be to find the temperature after a time interval `t`, or to determine when the object reaches a temperature threshold.

From this same model, we can:

- Solve the differential equation to find an exact formula.
- Use a numerical algorithm to compute temperature at discrete time points.
- Simulate multiple scenarios with different parameters or environmental conditions.

Having the same starting point makes comparison meaningful. If the three methods use different models or assumptions, differences in results may come from the model rather than only from the computation method.

## 2. Exact solutions

An **exact solution** is an object that satisfies the mathematical problem exactly according to the stated definitions and assumptions. It can be represented by a formula, a symbolic expression, a solution set, or a proven mathematical characterization.

For example:

\[
x^2-2=0
\]

has two exact solutions:

\[
x=\pm\sqrt2.
\]

The value `\sqrt2` is exact even though its decimal expansion is infinite. Writing `1.41421356` is only a numerical approximation of that solution.

### Analytical solutions and exact representations

In many courses, the phrase **analytical solution** usually refers to a solution obtained through mathematical manipulation, formulas, or analytical reasoning. That solution may take the form of:

- A closed-form formula, such as `x(t)=C e^{-kt}`.
- A symbolic solution, such as `x=\sqrt2`.
- An implicit solution defined by an equation.
- A definite integral or convergent series, even if it does not reduce to elementary functions.
- A proven theorem or characterization without needing to approximate individual values.

One should not equate "exact" with "having a short formula". An integral expression can be an exact representation, even though obtaining a decimal value still requires numerical computation.

### Advantages

- Clarifies relationships between variables and parameters.
- Can prove uniqueness, existence, or properties of the solution.
- Allows analysis of limits, trends, and asymptotic behavior.
- Can serve as a reference solution to evaluate numerical algorithms.
- Has no discretization error when the expression is derived exactly.

### Limitations

- Not every problem has a useful analytical solution.
- A formula may be too complex to evaluate stably numerically.
- An exact solution of a model may still fail to fully reflect the real system.
- When inputs are measured data with errors, an exact formula does not eliminate data uncertainty.

## 3. Numerical solutions

A **numerical solution** is a value or sequence of values computed by a numerical algorithm to approximate the solution of a problem. The algorithm usually performs a finite number of operations on a computer and uses finite number representations.

For example, instead of keeping the solution `\sqrt2`, we can compute:

\[
\tilde x=1.41421356.
\]

The notation `\tilde x` emphasizes that this is an approximate value. Its quality needs to be assessed via error, residuals, theoretical bounds, or convergence checks.

### Some types of numerical solutions

- **Direct methods:** use a finite number of operations to solve linear systems or factorize matrices.
- **Iterative methods:** generate a sequence of approximate solutions and stop according to a criterion, such as Newton or Jacobi.
- **Discretization:** replace a continuous domain with a finite grid, such as finite elements or finite differences.
- **Numerical integration:** replace an integral with a weighted sum, such as the trapezoidal rule or Simpson's rule.
- **Numerical optimization:** update parameters over steps to move closer to an optimal point.

### Advantages

- Applicable to many problems that lack convenient analytical formulas.
- Can handle large systems, complex domains, and multivariable models.
- Allows choosing accuracy and computational cost according to requirements.
- Can be combined with real data and computational libraries.

### Limitations

- Has rounding error due to finite representation.
- Has truncation or discretization error from replacing a continuous process with finite steps.
- Iterative algorithms may converge slowly, diverge, or stop at an undesired solution.
- An ill-conditioned problem can amplify small noise.
- A value printed with many digits does not mean all digits are accurate.

## 4. Simulation

A **simulation** is a computational experiment in which a computer executes a model to observe the behavior of a system over time, across space, or across multiple scenarios.

A simulation can be:

- Deterministic: the same inputs and initial state yield the same result.
- Stochastic: uses random variables to describe events, noise, or uncertainty.
- Continuous: describes continuously changing quantities, usually via differential equations and numerical solvers.
- Discrete-event: state changes only when an event occurs, such as an incoming request, a completed transaction, or a released resource.
- Agent-based: multiple agents with states and interaction rules.

Simulation often produces more outputs than a single solution: trajectories over time, outcome distributions, event frequencies, confidence intervals, or performance metrics.

### Simulation can use numerical solutions

If simulating a continuous system by integrating differential equations over each time step, the simulator is using a numerical method. Therefore:

- Numerical solution describes how to approximate a solution or quantity.
- Simulation describes a broader computational experiment on the model.

A simulation may include a numerical solver, a random number generator, event rules, interaction logic, data logging, and statistical analysis.

### Advantages

- Explores complex systems that are hard to analyze by formulas.
- Compares multiple scenarios without needing to test directly on the real system.
- Observes behavior over time and interactions between components.
- Evaluates risk or probability when uncertainty is present.
- Tests different control policies or configurations.

### Limitations

- Results are only reliable within the scope of the described model and assumptions.
- Stochastic simulations have sampling error.
- Continuous simulations can have arithmetic and discretization errors.
- A model may omit important mechanisms or use uncalibrated parameters.
- A small number of runs is not enough to draw conclusions about rare behaviors or distribution tails.

## 5. Comparison table of the three approaches

| Criterion | Exact solution | Numerical solution | Simulation |
|---|---|---|---|
| Goal | Determine the exact solution or property according to the model | Approximate a solution or quantity | Observe model behavior via computational experiments |
| Output | Formula, symbolic solution, provable characterization | Approximate value, vector, or numerical sequence | Trajectory, samples, statistics, or scenarios |
| Computational error | No approximation error if the expression is kept exact | Has rounding error and method error | May have both solver error and sampling error |
| Scope | Suitable when mathematical analysis is possible | Suitable for problems that can be approximated | Suitable for complex systems or exploring many situations |
| Provability | Can prove properties of the solution | Can have error bounds or certificates | Requires model verification, simulation code checks, and statistical analysis |
| Cost | May be low if the formula is simple, very high if derivations are hard | Depends on size, accuracy, and algorithm | May be high due to many time steps or many runs |
| Uncertainty | Does not inherently describe uncertainty if the model is deterministic | Can propagate uncertainty through calculations | Can directly model variation and distributions |
| Main limitation | Useful expressions do not always exist | Depends on error and stability | Depends on model fidelity and experiment design |

No single approach is always better. One must choose based on the question to answer, problem structure, data, and reliability requirements.

## 6. Common example: cooling model

Consider an object with initial temperature `T_0` placed in an environment with constant temperature `T_a`. By Newton's law of cooling:

\[
\frac{dT}{dt}=-k(T-T_a),\qquad T(0)=T_0,
\]

with `k>0`.

To illustrate, choose:

\[
T_0=80^\circ C,\qquad
T_a=20^\circ C,\qquad
k=0.2\ \text{minute}^{-1}.
\]

We want to estimate the temperature after 5 minutes.

### 6.1. Exact solution

Separate variables:

\[
\frac{dT}{T-T_a}=-k\,dt.
\]

Integrate:

\[
\ln|T-T_a|=-kt+C.
\]

Using the initial condition `T(0)=T_0`, we get:

\[
\boxed{T(t)=T_a+(T_0-T_a)e^{-kt}.}
\]

Substitute the parameters and `t=5`:

\[
T(5)=20+60e^{-1}
\approx42.0728^\circ C.
\]

This is the exact value according to the given cooling model; the decimal number `42.0728` is an approximate display of the exact expression.

### 6.2. Numerical solution using forward Euler

The forward Euler method approximates the derivative at the current time:

\[
T_{n+1}=T_n+h[-k(T_n-T_a)],
\]

or:

\[
\boxed{T_{n+1}=T_n-kh(T_n-T_a).}
\]

With time step `h=1` minute:

\[
T_{n+1}=T_n-0.2(T_n-20).
\]

Starting from `T_0=80`:

| Time (minutes) | Euler temperature (°C) |
|---:|---:|
| 0 | 80.0000 |
| 1 | 68.0000 |
| 2 | 58.4000 |
| 3 | 50.7200 |
| 4 | 44.5760 |
| 5 | 39.6608 |

At minute 5, Euler gives `39.6608°C`, lower than the analytical value by approximately:

\[
|42.0728-39.6608|\approx2.4120^\circ C.
\]

This is the method error with the chosen time step. If we decrease `h` while keeping the simulation interval fixed, the Euler result approaches the exact solution under suitable convergence conditions. Decreasing the step increases the number of computation steps, so accuracy and cost must be balanced.

### 6.3. Multi-scenario simulation

In practice, the cooling coefficient may vary with airflow, object shape, sensor placement, or environmental conditions. We can simulate multiple scenarios by letting `k` vary over a range, such as drawing values from a distribution calibrated from data.

Each run:

1. Sample a value of `k` according to the uncertainty model.
2. Keep or vary the ambient temperature according to the scenario.
3. Compute the temperature trajectory using the analytical formula if the model still has a closed form, or use a numerical solver if the model is extended.
4. Record the temperature after 5 minutes.
5. Repeat many times and summarize the mean, standard deviation, quantiles, or probability that temperature falls below a threshold.

The output is now no longer a single temperature. We have a distribution of possible temperatures under the assumptions on parameter variation. That distribution reflects both the uncertainty model and the sampling method; it is not a single "exact solution" of the original deterministic model.

If the simulation keeps `k=0.2`, `T_a=20°C` fixed and uses the same Euler method with `h=1`, it will produce the exact Euler trajectory in the table above. That shows simulation can contain a numerical solution internally; the difference lies in the question and scope of the experiment the simulation performs.

## 7. When should you choose an exact solution?

Prefer seeking an exact solution when:

- The problem structure allows solving via algebra or calculus.
- Existence, uniqueness, symmetry, or limiting behavior must be proven.
- A reference solution is needed to evaluate numerical algorithms.
- One wants to understand the influence of parameters through a general expression.
- The exact formula can be evaluated stably and efficiently.

For example, the quadratic formula is useful for analyzing existence conditions and how roots depend on coefficients. For a small linear system with special structure, a symbolic solution can help verify program results.

However, if the formula is too complex, computing numerically directly from the formula may be unstable. In that case, one must evaluate the implementation, not just look at symbolic exactness.

## 8. When should you choose a numerical solution?

A numerical solution is appropriate when:

- No useful analytical formula exists.
- The problem is large or has many variables.
- Numerical results are needed for specific inputs.
- There is an algorithm with assessable convergence, stability, and error.
- Repeated computation is needed across many datasets.

Examples:

- Solving large linear systems in engineering simulations.
- Finding roots of nonlinear equations.
- Optimizing model parameters.
- Integrating a function known only through data.
- Solving differential equations numerically.

When choosing a method, one must consider complexity, memory, problem conditioning, target error, and data structures.

## 9. When should you use simulation?

Simulation is useful when the question concerns the behavior of the whole system, especially when:

- Many components interact.
- There are discrete events or states changing according to rules.
- There are random variables or input uncertainty.
- Policies, configurations, or scenarios need to be compared.
- Testing on the real system cannot be done safely, cheaply, or quickly.
- Outcome distributions need to be analyzed rather than just a single solution.

Examples in computer science:

- Queueing simulation of requests to estimate waiting time and packet loss rate.
- Network simulation to study congestion as traffic increases.
- Distributed system simulation to study latency and node failures.
- Monte Carlo simulation to estimate probabilities or expectations that are hard to compute directly.
- Agent-based simulation to study the behavior of many interacting components.

Simulation does not replace defining the problem. One must clearly specify states, state-transition rules, parameters, probability distributions, and quantities to measure.

## 10. Model verification and validation

Two questions need to be separated:

**Verification**: does the program correctly implement the specified model and algorithm?

**Validation**: does the model describe the real system or phenomenon adequately for the intended purpose?

For example, a queueing simulation program may accurately implement the declared FIFO rule, service times, and arrival distribution. That is a verification issue. But if the chosen arrival distribution does not resemble real traffic, the simulation may still fail to predict the real system accurately. That is a model validation issue.

Common verification methods:

- Unit testing and checking each state-transition rule.
- Comparing against exact solutions on simple cases.
- Comparing against known results or reference data.
- Checking conservation of quantities, constraints, and invariants.
- Varying grid step sizes to check whether numerical solutions converge.
- Repeating simulations with the same random seed to verify reproducibility.

Common validation methods:

- Comparing outputs with independent measured data.
- Testing the model under multiple operating conditions.
- Analyzing discrepancies and residuals.
- Consulting domain expertise on system mechanisms.
- Evaluating whether the achieved accuracy is suitable for the intended use.

## 11. Errors and uncertainty in the three approaches

Not all discrepancies are the same kind of error.

### With exact solutions

An exact expression has no analytical error, yet can still have:

- Error because the model does not reflect reality.
- Input data error.
- Error when converting the expression to decimal numbers for display or further use.

### With numerical solutions

Sources of error may include:

- Rounding error.
- Truncation error.
- Discretization error.
- Iteration error from stopping before full convergence.
- Error due to ill-conditioning of the problem.

### With simulations

In addition to arithmetic and discretization errors, a simulation may have:

- Sampling error due to running only a finite number of times.
- Parameter uncertainty due to incomplete calibration data.
- Structural error due to the model omitting mechanisms.
- Bias due to scenario design or the random number generator.

Running a simulation many times does not automatically eliminate model error. Increasing the number of runs can reduce sampling error, but cannot fix wrong assumptions.

## 12. Convergence, stability, and sensitivity

When evaluating a numerical solution or simulation, one must distinguish:

- **Convergence:** the result approaches the solution or target quantity as the number of steps increases or resolution improves under suitable conditions.
- **Numerical stability:** errors introduced during computation are not excessively amplified.
- **Sensitivity:** how much the output changes when input data or parameters change.

For example, a differential equation solver may converge as the time step decreases, yet if the problem is very sensitive to initial conditions, two close inputs can still produce different trajectories. This is model sensitivity, not necessarily an algorithm bug.

For stochastic simulations, one must distinguish convergence of statistical estimates as the number of runs increases from convergence of the numerical solver with respect to the time step. The two processes have different sources of error.

## 13. Reliability of stochastic simulations

Suppose a simulation generates independent outcomes `X_1,\ldots,X_N` for a quantity to estimate. The sample mean:

\[
\bar X_N=\frac1N\sum_{i=1}^{N}X_i
\]

is the Monte Carlo estimate of the expectation `E[X]` when suitable sampling conditions are satisfied.

If the variance is finite, the standard error of the sample mean is:

\[
\operatorname{SE}(\bar X_N)=\frac{s}{\sqrt N},
\]

where `s` is the sample standard deviation. Increasing the number of runs 4-fold typically reduces the standard error by about half, if the samples are independent and identically distributed.

This estimate does not guarantee that every simulation outcome is close to the true value. For rare events, a typical number of runs may not be enough to observe the event; specialized sampling or analytical methods are needed.

## 14. Choosing an approach by goal

| Question | Usually suitable approach | Reason |
|---|---|---|
| Want to prove a property holds for all inputs under stated conditions | Exact solution or mathematical proof | General reasoning is needed |
| Want a formula showing dependence on parameters | Exact solution | The expression shows direct relationships |
| Want to compute the solution of a large system without a convenient formula | Numerical solution | Computable at finite cost with controlled error |
| Want to approximate an integral or differential equation solution | Numerical solution | Discretization methods and error bounds exist |
| Want to compare many operational scenarios | Simulation | Parameters and conditions can be varied |
| Want to estimate the probability of an event in a complex system | Stochastic simulation | Generates samples to estimate distributions or probabilities |
| Want to test a numerical solver | Exact solution on benchmark cases | Provides a reference solution |
| Want to evaluate whether a model fits reality | Validation with data and experiments | Comparison with the real system is required |

In many projects, an effective approach is to combine them: use exact analysis to understand structure, use numerical algorithms to compute solutions, and then simulate to explore variation or multiple scenarios.

## 15. Workflow combining the three approaches

A practical workflow can be implemented as follows:

1. **Problem specification:** state goals, inputs, outputs, conditions, and acceptance criteria.
2. **Modeling:** identify state variables, parameters, equations, rules, and assumptions.
3. **Find exact-solution cases:** use simple cases to understand behavior and create reference solutions if possible.
4. **Choose a numerical method:** specify the algorithm, desired accuracy, grid step, and stopping criteria.
5. **Verify the algorithm:** compare with reference solutions, check residuals, convergence, and constraint preservation.
6. **Design the simulation:** specify scenarios, random variables, number of runs, and statistical metrics.
7. **Analyze results:** separate solver error, sampling error, and parameter uncertainty.
8. **Validate the model:** compare against real data or independent reference results.
9. **Report:** clearly document the model, assumptions, methods, parameters, random seeds, errors, and limitations.
10. **Reproducibility:** save code, data, configurations, and runtime environment so others can repeat the work.

## 16. Application examples in computer science

### System latency analysis

A simple queueing model can yield theoretical formulas for waiting time if arrival and service distribution assumptions are satisfied. When the system has multiple priority classes, retries, caches, and resource limits, discrete-event simulation can describe it in greater detail. Numerical solutions can be used to solve equations or optimize parameters within the model.

### Machine learning

Some models have analytically determined loss functions and gradients. When the model is large, numerical optimization algorithms update parameters step by step. Simulating data or input noise helps study model robustness across multiple scenarios.

### Graphics and physics simulation

Simple equations of motion can have exact solutions. Physics engines usually use numerical integration to update positions and velocities over time. Full-scene simulation combines multiple bodies, collisions, friction, and interactive control.

### Networks and distributed systems

Mathematical analysis can prove bounds or properties in idealized models. Network simulation helps study congestion, packet loss, latency, and node failures under various scenarios. Results need to be cross-checked against measured data to assess suitability.

## 17. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Treating a model's exact solution as an exact description of the real world | The model may omit mechanisms or use inaccurate data | Separate model error from computational error |
| Treating displayed decimal digits as an exact solution | Computers use finite representation | Clearly note approximate values and errors |
| Calling every computational program a simulation | A program may only compute one solution or one formula | Identify the goal and structure of the computational experiment |
| Treating simulation and numerical solution as unrelated | Continuous simulations often use numerical solvers | Specify which component of the simulation is the solver |
| Increasing the number of runs and concluding the model is right | More samples only reduce part of the sampling error | Verify code and validate the model separately |
| Comparing results from different models as if only the algorithm differed | Differences may come from assumptions or parameters | Fix the model when cross-checking methods |
| Failing to check the time step | Too large a step can distort trajectories or cause instability | Perform step-size convergence checks |
| Reporting only the simulation mean | The mean can hide dispersion and rare events | Also report standard deviation, quantiles, or relevant probabilities |
| Using numerical solutions without checking residuals or constraints | Values may not yet satisfy the problem | Check conditions and error criteria |
| Failing to save seeds and simulation configuration | Stochastic results are hard to reproduce | Record seed, parameters, data, and tool versions |

## 18. Key takeaways

- An exact solution is a solution or characterization that is exact according to the stated model and assumptions.
- A numerical solution is an approximate value computed by an algorithm, requiring error and stability assessment.
- A simulation is a computational experiment on a model, which can be deterministic or stochastic, continuous or discrete.
- Continuous simulations often use numerical methods internally; thus simulation and numerical solutions can be combined.
- An exact solution of a model does not automatically validate that the model fits reality.
- Arithmetic error, discretization error, sampling error, and model error must be analyzed separately.
- Verification asks whether the program implements the model correctly; validation asks whether the model fits the real system.
- Stochastic simulation results should be reported along with the number of runs, seed, and appropriate uncertainty statistics.
- Cross-checking with exact solutions, checking convergence, and checking constraints help evaluate numerical algorithms.
- Choose an approach according to the question, data, cost, and required level of confidence.
