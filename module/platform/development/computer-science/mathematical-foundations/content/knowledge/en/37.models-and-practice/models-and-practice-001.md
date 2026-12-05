# From real-world problems to variables, domains, and assumptions

A mathematical model is a selective description of a real-world situation using objects, variables, relations, and rules. The goal of a model is not to copy the entire world, but to retain the essential elements needed to answer a specific question. A good model starts by correctly identifying the question, boundary, and unit of analysis; then distinguishing unknown variables to be found from known data, determining the domain of each variable, and explicitly stating the assumptions being used.

This process is especially important in computer science. A scheduling problem requires binary variables to represent job assignments; a storage problem requires integer variables to count elements or blocks; a machine learning model may use continuous variables for parameters; a network model uses a vertex set, an edge set, and flow variables. Choosing the wrong variable type or omitting an assumption can make an algebraically correct solution meaningless in practice.

## 1. What is modeling?

### 1.1. From situation to representation

A real-world situation often contains a lot of information: people, equipment, time, cost, rules, exceptions, and uncertain data. Modeling is the process of selecting the relevant factors and representing them with a structure clear enough to reason about.

A model typically consists of:

- **Objects:** the things under consideration, such as users, servers, jobs, products, or network nodes.
- **Variables:** quantities that can vary or need to be determined.
- **Parameters:** data treated as known in the current analysis.
- **Domains:** the values that a variable is permitted to take.
- **Relations and constraints:** conditions linking the variables together.
- **Assumptions:** things accepted as true so the model can be handled.
- **Outputs:** results to be computed, predicted, explained, or chosen.

Not every model needs an objective function. A descriptive model may only need relations and constraints; an optimization model is what needs a criterion to compare alternatives.

### 1.2. A model is an abstraction

Abstraction means keeping the features that matter for the question under consideration and temporarily ignoring details with little impact.

For example, when estimating the running time of a sorting algorithm, we can focus on the number of elements n and the number of comparisons. Screen color, user names, or the physical location of the computer usually do not need to appear in a complexity model.

Conversely, when planning software deployment on servers across multiple regions, geographic location and network latency can become important factors.

A detail is not inherently important or unimportant. Its role depends on the question the model needs to answer.

### 1.3. Transformation chain

The modeling process can be visualized as follows:

~~~text
Tình huống thực tế
       |
       v
Câu hỏi cần trả lời và ranh giới
       |
       v
Đối tượng, dữ liệu và biến
       |
       v
Miền giá trị và giả thiết
       |
       v
Quan hệ, ràng buộc và tiêu chí
       |
       v
Mô hình toán học
       |
       v
Phân tích hoặc tính toán
       |
       v
Diễn giải và kiểm chứng trong thực tế
~~~

Computational results are only meaningful when the initial steps accurately reflect the problem.

## 2. Identifying the question and model boundary

### 2.1. Start with a concrete question

Before defining variables, write it down as a testable question.

For example:

- Do we need to predict how many requests a server handles in one second?
- Do we need to choose the quantity of each product so as not to exceed resources?
- Do we need to determine the start time of each job?
- Do we need to find a path with the minimum total cost between two nodes?
- Do we need to estimate the probability that a transaction fails?

These questions lead to different models even though they talk about the same system.

### 2.2. Define the boundary

The model boundary indicates what lies inside and outside the scope of analysis.

For example, a model for the processing time of a request may:

- Count only CPU time.
- Include I/O wait time.
- Include network latency and queuing time.

These three choices can produce very different results. The boundary must be stated clearly so readers understand what quantity the result is describing.

### 2.3. Define time and space

Many quantities depend on time. It is necessary to specify:

- Does the model describe a single point in time, a work shift, or multiple months?
- Is the data instantaneous, averaged, or aggregated?
- Are decisions made once or updated step by step?
- Is space partitioned by room, region, server, or network node?

For example, the total inventory in a warehouse at the end of the day differs from the average inventory during the day. These two quantities must not be used interchangeably.

### 2.4. Define the unit of analysis

The unit of analysis is the entity that each variable or each observation represents:

- A user.
- A transaction.
- A packet.
- A job.
- A product.
- A time interval.

If variable x counts the number of transactions while the input data is measured in number of users, a clear conversion relation is needed before combining them.

### 2.5. Distinguish description and decision

A descriptive model answers what is happening or could happen. A decision model answers which alternative should be chosen.

For example:

- Descriptive: what distribution does the number of requests arriving at the server per minute follow?
- Predictive: how much server load might there be in the next 10 minutes?
- Decision: how many servers should be allocated to meet the service level?

Do not introduce an optimization objective function into a purely descriptive problem if there is no selection criterion yet.

## 3. Distinguishing variables, parameters, data, and constants

### 3.1. Decision variables

A decision variable represents a quantity that the solver or algorithm has the authority to choose.

For example:

- \(x\): number of products to manufacture.
- \(x_{ij}\): whether job i is assigned to machine j.
- \(t_i\): start time of job i.
- \(f_e\): amount of flow passing through edge e.

The values of decision variables are part of the solution.

### 3.2. Parameters

A parameter is data treated as known in the current model.

For example:

- \(c_i\): cost per unit.
- \(a_{ij}\): amount of resource j needed per unit of activity i.
- \(d_i\): deadline of job i.
- \(C_j\): capacity of machine j.

Parameters may change across scenarios or model runs, but are fixed when solving a specific instance.

### 3.3. Observed data

Observed data are values collected from a system, experiment, or survey. Data can be used to:

- Estimate parameters.
- Check assumptions.
- Calibrate the model.
- Evaluate predictions.

Not all observed data are completely accurate. Their source, timing, measurement method, and error should be examined.

### 3.4. State variables

A state variable describes the condition of the system at a point in time.

For example:

- \(q_t\): number of waiting requests at time t.
- \(I_t\): inventory at the end of period t.
- \(B_t\): battery level of the device at time t.

State variables are often linked via a state transition rule:

\[
q_{t+1}=q_t+\text{incoming requests}-\text{processed requests}.
\]

State variables differ from decision variables: the state describes where the system is; a decision is an action that can be chosen to influence the next state.

### 3.5. Output variables

An output variable is a quantity computed from the model's variables, parameters, and relations.

For example, if \(x\) is the number of products and \(p\) is the profit per product, total profit is:

\[
P=px.
\]

P is a computed output, not necessarily an independent decision variable.

### 3.6. Comparison table

| Type | Role | Example |
|---|---|---|
| Decision variable | Quantity to choose | Number of products manufactured |
| Parameter | Fixed data during a solve run | Profit per product |
| Observed data | Collected values | Actual number of orders |
| State variable | Condition of the system | End-of-day inventory |
| Output variable | Computed result | Total cost |

One quantity can play different roles in different models. For example, customer demand is a parameter if known in advance, but can be a random variable in a probabilistic model or a decision variable in a demand-control model.

## 4. Choosing domains and variable types

### 4.1. Domain

A domain is the set of values a variable is permitted to take. For variable x, we write:

\[
x\in D_x.
\]

For example:

\[
x\in\mathbb R,\qquad
x\in\mathbb Z,\qquad
x\in\{0,1\}.
\]

The domain is part of a variable's definition, not a detail that can be ignored.

### 4.2. Continuous variables

A continuous variable typically takes real values in an interval:

\[
x\in[0,100].
\]

For example:

- Processing time in seconds.
- Temperature.
- Mass of raw materials.
- CPU utilization ratio.
- Volume of liquid.

Continuous variables are suitable when a quantity can vary smoothly at the resolution of the model.

### 4.3. Integer variables

An integer variable takes values in the set of integers:

\[
x\in\mathbb Z.
\]

If x counts the number of people, servers, packages, or jobs, it usually must be an integer.

If the quantity is non-negative:

\[
x\in\mathbb Z_{\geq0}.
\]

Do not use a continuous variable for a discrete quantity and then round the result without rechecking the constraints.

### 4.4. Binary variables

A binary variable takes one of two values:

\[
x\in\{0,1\}.
\]

We usually interpret:

- \(x=1\): an option is turned on, an event occurs, or a job is assigned.
- \(x=0\): the option is not turned on or the event does not occur.

For example:

\[
x_{ij}=
\begin{cases}
1,&\text{if job i is assigned to machine j},\\
0,&\text{otherwise}.
\end{cases}
\]

Binary variables are very useful in scheduling, assignment, feature selection, and logic modeling.

### 4.5. Categorical variables

A categorical variable takes one of a finite set of labels, such as order status belonging to:

\[
D=\{\text{new},\text{processing},\text{completed},\text{canceled}\}.
\]

These labels cannot automatically be treated as numbers with arithmetic order or distance. If they need to be put into an algebraic model, appropriate encoding must be used, such as one-hot encoding or binary indicator variables.

### 4.6. Vector and matrix variables

When there are many quantities of the same type, we can group them into a vector or matrix:

\[
x=(x_1,\ldots,x_n)^T.
\]

For example, \(x_i\) is the quantity allocated to region i. For decisions over person-task pairs, using a matrix \(x_{ij}\) makes the model more concise.

### 4.7. Discrete domains and continuous domains

A discrete domain consists of separated values, such as integers or a finite set of labels. A continuous domain contains values in a real interval or region.

The choice of domain directly affects:

- Solution structure.
- Applicability of calculus.
- Solving algorithms.
- Computational complexity.
- Meaningfulness of the result.

A linear problem with real variables can be solved by LP; adding integer or binary conditions can turn it into ILP/MILP and make it significantly harder.

### 4.8. Lower bounds, upper bounds, and empty domains

A variable may have bounds:

\[
l\leq x\leq u.
\]

Before solving, check that \(l\leq u\). If \(l>u\), the domain is empty and there is no valid value.

For example, the number of servers must be at least 2 and at most 8:

\[
x\in\{2,3,4,5,6,7,8\}.
\]

If x is continuous, the domain is the interval \([2,8]\); these two models have different meanings.

## 5. Assumptions in modeling

### 5.1. What is an assumption?

An assumption is something accepted as true within the scope of the model without being fully described or verified inside that model.

For example:

- Demand is known in advance.
- Server capacity is constant during a shift.
- All products of the same type have the same cost.
- Average processing speed can be used to estimate total time.
- Jobs can be split.

Assumptions help simplify the model, but also create limits on how results can be interpreted.

### 5.2. Deterministic assumptions

A deterministic model treats input parameters as known and fixed.

For example:

\[
\text{processing time}=5\text{ minutes per request}.
\]

If actual processing time fluctuates strongly, a deterministic model may not be sufficient to describe risk.

### 5.3. Linearity assumptions

A linearity assumption usually states that:

- Total usage equals the sum of contributions from each activity.
- Cost per unit is constant.
- Doubling the scale doubles the amount of resources.
- There are no nonlinear interactions between decisions.

For example:

\[
C(x,y)=5x+8y
\]

assumes the costs of x and y add linearly. If there are volume discounts, fixed setup fees, or economies of scale, this model needs to be extended.

### 5.4. Independence assumptions

An independence assumption may be used in probabilistic or statistical models. For example, a simple model might assume failures of two components occur independently.

If both failures depend on the same power source or the same external service, the independence assumption may be false and underestimate the actual risk.

### 5.5. Homogeneity assumptions

A homogeneity assumption treats objects of the same type as having identical characteristics.

For example, a model may treat all servers in a cluster as having the same processing speed. If the hardware differs, it is necessary to group them or use separate parameters for each machine.

### 5.6. Divisibility assumptions

A divisibility assumption allows a continuous variable to take fractional values.

For example:

- 2.5 kg of raw material may be reasonable.
- 2.5 physical servers makes no sense in a deployment decision.
- 2.5 labor hours may be reasonable if total time is allocated by the hour.
- 2.5 people in a shift may not be reasonable if counting headcount present.

If a quantity cannot be divided, an integer or binary variable must be used.

### 5.7. Time assumptions

A static model ignores evolution over time or aggregates an entire period into one total value. A dynamic model represents states and decisions at each time step.

Inventory example:

\[
I_{t+1}=I_t+P_t-D_t,
\]

where \(I_t\) is initial inventory, \(P_t\) is incoming or produced quantity, and \(D_t\) is demand.

This equation also requires assumptions about spoiled goods, returns, lead time, and warehouse capacity limits if those factors are relevant.

### 5.8. No-exception assumptions

An initial model might assume all requests are valid, with no order cancellations or input errors. In deployment, exceptions can account for a significant share.

Cases excluded from scope should be stated explicitly, rather than silently treated as nonexistent.

## 6. Distinguishing assumptions, definitions, and constraints

### 6.1. Definitions

A definition specifies what a symbol or concept means.

For example:

\[
x=\text{number of powered-on servers}.
\]

This is a variable definition, not an assumption.

### 6.2. Domains

A domain specifies the values permitted to be taken:

\[
x\in\mathbb Z_{\geq0}.
\]

If x counts servers, the non-negative integer domain reflects the nature of the quantity.

### 6.3. Constraints

A constraint is a condition that a solution of the model must satisfy:

\[
4x+2y\leq100.
\]

It represents limits on resources, time, capacity, or mandatory relations.

### 6.4. Assumptions

An assumption explains why the model uses a specific form of relation or omits a factor.

For example: coefficients 4 and 2 are treated as constant throughout the planning period. This is an assumption; the resource inequality is a constraint.

### 6.5. Comparison table

| Component | Question answered | Example |
|---|---|---|
| Definition | What does the symbol mean? | x is the number of servers |
| Domain | What is x allowed to take? | \(x\in\mathbb Z_{\geq0}\) |
| Parameter | What known data is used? | Each machine has 8 cores |
| Assumption | What are we treating as true? | Servers have the same capacity |
| Constraint | What must the solution satisfy? | Total cores do not exceed 64 |
| Objective | What quantity do we want to optimize? | Minimize active machines |

Separating these components clearly makes the model easier to read, verify, and modify.

## 7. Units and dimensional consistency

### 7.1. Attaching units to variables

Each variable should have clear units:

- \(t\): seconds.
- \(v\): bytes.
- \(n\): number of requests.
- \(r\): requests per second.
- \(c\): currency units per product.

Operations can then be checked by units, not only by symbols.

### 7.2. Do not add quantities with different units

The expression:

\[
5\text{ seconds}+3\text{ bytes}
\]

has no ordinary physical meaning. If a model adds two quantities, they must have the same dimension or be converted by a meaningful relation.

### 7.3. Checking constraints

If:

\[
3x+2y\leq60\text{ minutes},
\]

then coefficients 3 and 2 must have units of minutes per unit of x and y, respectively.

### 7.4. Checking the objective function

If the objective is cost:

\[
C=5x+8y,
\]

then coefficients 5 and 8 must be the cost per unit of each variable. When x,y are numbers of products, C has currency units.

### 7.5. Unit conversion

Before building a model, standardize units:

- Seconds or milliseconds.
- Bytes or megabytes.
- Hours or minutes.
- Kilograms or grams.

If units are mixed, convert beforehand or include an explicit conversion factor in the equation.

## 8. From natural language to mathematical relations

### 8.1. Common phrases

| Wording | Representation |
|---|---|
| Does not exceed b | \(x\leq b\) |
| At least b | \(x\geq b\) |
| Exactly equal to b | \(x=b\) |
| More than b | \(x>b\) |
| Not less than b | \(x\geq b\) |
| At most b | \(x\leq b\) |
| Minimum b | \(x\geq b\) |
| One of two choices | \(x\in\{0,1\}\), depending on context |

The words “at least”, “at most”, and “exactly” cannot be used interchangeably.

### 8.2. Additive relations

If the total number of objects is N:

\[
x_1+x_2+\cdots+x_k=N.
\]

If part remains unallocated:

\[
x_1+\cdots+x_k+s=N,\qquad s\geq0.
\]

### 8.3. Proportional relations

If quantity y is directly proportional to x with coefficient k:

\[
y=kx.
\]

If y increases with x but has a fixed cost:

\[
y=a+bx.
\]

The second relation is still linear in x but does not pass through the origin.

### 8.4. Logical relations

A condition “if A then B” can be represented in propositional logic:

\[
A\Rightarrow B.
\]

If A and B are encoded as binary variables a,b, the condition can be converted into a constraint:

\[
a\leq b.
\]

Since a,b belong to \(\{0,1\}\), if a=1 then b is forced to equal 1. If a=0, b can equal 0 or 1.

### 8.5. Time-dependent relations

If the state at the next step depends on the previous state and the current decision:

\[
s_{t+1}=g(s_t,u_t).
\]

Where \(s_t\) is the state and \(u_t\) is the decision at time t. This is the general form of a discrete-time state model.

## 9. Complete example: modeling raw material blending

### 9.1. Situation

A facility needs to blend two raw materials A and B to produce 20 kg of a mixture. Each kg of A supplies 3 units of nutrient P and costs 4 currency units. Each kg of B supplies 5 units of P and costs 6 currency units. The mixture must contain at least 80 units of P. Find the blend with the lowest cost.

### 9.2. Question and boundary

Question: how many kg of each material are needed to make 20 kg, achieve at least 80 units of P, and minimize cost?

Model scope:

- Consider only two raw materials A and B.
- Consider only total mass and nutrient P.
- Ignore loss during the mixing process.
- Ignore transportation or storage costs.

### 9.3. Decision variables

Let:

\[
x=\text{mass of A used, in kg},
\]

\[
y=\text{mass of B used, in kg}.
\]

Since raw materials can be weighed in fractional parts of a kg:

\[
x,y\in\mathbb R_{\geq0}.
\]

### 9.4. Parameters

| Parameter | Meaning | Value |
|---|---|---:|
| \(M\) | Total mass of mixture | 20 kg |
| \(p_A\) | Nutrient P in one kg of A | 3 units/kg |
| \(p_B\) | Nutrient P in one kg of B | 5 units/kg |
| \(c_A\) | Price of one kg of A | 4 currency units/kg |
| \(c_B\) | Price of one kg of B | 6 currency units/kg |
| \(P_{\min}\) | Minimum amount of P | 80 units |

### 9.5. Assumptions

1. The P content in each raw material is constant.
2. Mass and components add linearly when mixed.
3. Raw materials can be purchased and weighed in continuous amounts.
4. Supply is sufficient for all options considered.
5. There is no loss, fixed fee, or volume discount.

These assumptions need to be revisited if applied to a real process with loss or minimum purchase limits.

### 9.6. Constraints

Total mass is exactly 20 kg:

\[
x+y=20.
\]

Amount of nutrient P is at least 80:

\[
3x+5y\geq80.
\]

Non-negative quantities:

\[
x,y\geq0.
\]

### 9.7. Objective function

Total cost:

\[
C=4x+6y.
\]

Need to minimize:

\[
\boxed{\min C=4x+6y.}
\]

### 9.8. Complete model

\[
\boxed{
\begin{aligned}
\min\quad&C=4x+6y\\
\text{subject to}\quad
&x+y=20,\\
&3x+5y\geq80,\\
&x,y\geq0.
\end{aligned}
}
\]

### 9.9. Solution analysis

From \(x+y=20\), we have \(x=20-y\). Substituting into the nutrient condition:

\[
3(20-y)+5y\geq80
\]

\[
60+2y\geq80
\Longrightarrow y\geq10.
\]

Cost:

\[
\begin{aligned}
C
&=4(20-y)+6y\\
&=80+2y.
\end{aligned}
\]

Cost increases with y, so the minimum value is achieved at \(y=10\), \(x=10\).

Result:

\[
\boxed{x^*=10\text{ kg},\qquad y^*=10\text{ kg},}
\]

\[
\boxed{C_{\min}=100\text{ currency units}.}
\]

### 9.10. Verification

Mass:

\[
10+10=20\text{ kg}.
\]

Nutrient P:

\[
3(10)+5(10)=80\text{ units}.
\]

Cost:

\[
4(10)+6(10)=100.
\]

The solution satisfies the model's conditions. The optimal result relies on the assumption that material costs and composition are constant.

## 10. Complete example: job scheduling with binary variables

### 10.1. Situation

A team has three jobs A, B, C and two time slots T1, T2. Each job must be placed into exactly one slot. Each slot can hold at most two jobs. A and B cannot be executed in the same slot because they share equipment.

### 10.2. Decision variables

Let:

\[
x_{it}=
\begin{cases}
1,&\text{if job i is scheduled in slot t},\\
0,&\text{otherwise}.
\end{cases}
\]

With \(i\in\{A,B,C\}\), \(t\in\{1,2\}\).

Domain:

\[
x_{it}\in\{0,1\}.
\]

### 10.3. Each job is scheduled exactly once

For each i:

\[
x_{i1}+x_{i2}=1.
\]

### 10.4. Capacity limits

Each slot has at most two jobs:

\[
x_{A1}+x_{B1}+x_{C1}\leq2,
\]

\[
x_{A2}+x_{B2}+x_{C2}\leq2.
\]

### 10.5. Resource conflict

A and B cannot share a slot:

\[
x_{At}+x_{Bt}\leq1,\qquad t\in\{1,2\}.
\]

### 10.6. Model and remarks

The model above only needs to find a feasible schedule. If optimization is desired, an objective must be added, such as minimizing changeover cost or balancing load between the two slots.

The key point is that binary variables express yes/no decisions. If continuous variables were used, a solution like \(x_{A1}=0.5\) could appear, which is not a realistic schedule.

## 11. Complete example: network model

### 11.1. Graph

A network has a node set V and an edge set E. Each edge e has cost \(c_e\). Find a path from source node s to target node t with minimum total cost.

### 11.2. Variables

For each edge e:

\[
x_e=
\begin{cases}
1,&\text{if the path uses edge e},\\
0,&\text{otherwise}.
\end{cases}
\]

### 11.3. Objective function

\[
\min\sum_{e\in E}c_ex_e.
\]

### 11.4. Flow conservation

For each node v, set \(B_{ve}=1\) if edge e leaves v, \(B_{ve}=-1\) if edge e enters v, and 0 if not incident.

Condition:

\[
\sum_{e\in E}B_{ve}x_e=
\begin{cases}
1,&v=s,\\
-1,&v=t,\\
0,&v\notin\{s,t\}.
\end{cases}
\]

This is a unit flow model. For a graph with non-negative costs and appropriate conditions, the solution represents a minimum-cost path. If cycles must be forbidden or multiple flows handled, additional structure and constraints may be needed.

## 12. Variables and assumptions in algorithm models

### 12.1. Counting operations

When analyzing algorithms, the variable n usually represents the input size. We can define:

\[
T(n)=\text{number of basic operations when processing an input of size n}.
\]

Domain:

\[
n\in\mathbb Z_{\geq0}.
\]

### 12.2. Choosing basic operations

Assuming each comparison or assignment has constant cost is an abstract model. It allows analyzing operation counts independently of hardware.

If actual execution time needs to be estimated, parameters such as CPU speed, memory access, I/O latency, and synchronization overhead must be added.

### 12.3. Best, average, and worst cases

An algorithm may have an operation count that depends on how the data is arranged. An input model must be specified:

- Best case.
- Worst case.
- Expectation under an input distribution.

Probability distribution assumptions must be stated explicitly if average running time is used.

### 12.4. The RAM model

The RAM (Random Access Machine) model typically assumes that a set of basic operations on machine words have constant cost. This is a convenient model for algorithm analysis, but has limitations when integer size, cache, disk access, or parallelization becomes important.

### 12.5. When assumptions change

If integers can be arbitrarily long, addition and multiplication no longer have constant cost in the number of bits. If data does not fit in main memory, I/O cost may dominate. The model must be chosen according to the practical question.

## 13. Models with uncertain data

### 13.1. Uncertain parameters

In practice, demand, processing time, or failure rates may not be known precisely. There are several ways to represent them:

- Using an average forecast value.
- Using an interval of values.
- Using a random variable with a probability distribution.
- Using multiple scenarios.

Each approach answers a different kind of question.

### 13.2. Interval models

If processing time lies in an interval:

\[
t\in[4,7]\text{ minutes},
\]

we can analyze alternatives under the fastest and slowest cases.

### 13.3. Probabilistic models

If X is a random processing time:

\[
X\sim\text{a chosen distribution},
\]

we may be interested in:

\[
E[X],\qquad P(X\leq d),\qquad \operatorname{Var}(X).
\]

The distribution must be estimated from data or justified from the generating mechanism.

### 13.4. Scenario models

For example, demand has three scenarios:

| Scenario | Demand | Probability |
|---|---:|---:|
| Low | 80 | 0.2 |
| Medium | 100 | 0.5 |
| High | 130 | 0.3 |

Expected value:

\[
E[D]=0.2(80)+0.5(100)+0.3(130)=105.
\]

However, choosing a plan based on the expected demand of 105 does not guarantee meeting the high scenario. If stockouts cause large losses, risk or service level must also be considered.

### 13.5. Distinguishing forecasts and assumptions

A forecast is an estimate derived from data or a model. An assumption is something we accept in order to proceed with analysis. A highly uncertain forecast should not be presented as a certain fact.

## 14. Choosing the appropriate level of detail

### 14.1. Overly simple models

An overly simple model may omit decisive factors:

- Omitting network latency in a server allocation problem.
- Omitting setup time in a scheduling problem.
- Omitting integer constraints in an equipment counting problem.
- Omitting failure probabilities in a reliability problem.

The result may look mathematically elegant yet be unusable.

### 14.2. Overly complex models

An overly detailed model may:

- Require data that cannot be collected.
- Be difficult to solve or difficult to verify.
- Create many parameters that cannot be estimated.
- Obscure the factors that truly affect the decision.

Complexity is only useful if it improves the answer enough relative to the added cost.

### 14.3. Hierarchical modeling

One can start with a simple model, then add detail when discrepancies are discovered:

1. Baseline model with few variables and clear assumptions.
2. Check against data and real-world cases.
3. Identify factors causing discrepancies.
4. Add necessary variables, constraints, or uncertainty.
5. Re-evaluate accuracy and computational cost.

This is an iterative way to develop a model, avoiding building a complex system right from the start.

## 15. Model verification and validation

### 15.1. Checking internal consistency

Verification asks: is the model or solver program built correctly according to the mathematical specification?

Common checks:

- Vector and matrix dimensions match.
- Units on both sides are compatible.
- Every variable has a valid domain.
- No contradictory constraints due to notation errors.
- Conservation equations are satisfied.
- Computed results satisfy numerical tolerances.

### 15.2. Validating against reality

Validation asks: does the model reflect the real-world situation well enough for the stated purpose?

It is possible to:

- Compare predictions with data not used to build the model.
- Have domain experts review assumptions.
- Compare against actual workflows.
- Check boundary cases.
- Evaluate error according to business criteria.

A model can be implemented correctly in code yet still fail to fit reality.

### 15.3. Checking boundary cases

Test cases such as:

- No input.
- A single object.
- Zero resources.
- Demand exceeding capacity.
- All jobs having the same deadline.
- A parameter reaching its upper or lower bound.

These cases often expose hidden assumptions or domain errors.

### 15.4. Checking with small examples

For algorithmic or network models, a small instance can be created to solve by hand and then compared with the program's output. Small examples help catch indexing errors, edge direction errors, or sign errors in constraints.

### 15.5. Checking conservation

Many models have quantities that must be conserved:

- Total mass.
- Total inflow and outflow.
- Number of assigned jobs.
- Total probability equal to 1.
- Allocated budget plus remaining budget.

Conservation equalities are strong checks for correctness.

## 16. Sensitivity analysis and robustness

### 16.1. Sensitivity

Sensitivity analysis examines how the result changes when input parameters change.

For example, if unit cost increases by 10%, does the optimal plan stay the same? If server capacity decreases, how much does the maximum number of requests change?

### 16.2. Changing one parameter

One parameter can be varied at a time:

\[
p\leftarrow p+\Delta p
\]

and the output recomputed. This helps understand local impact but does not show the combined effect of multiple parameters.

### 16.3. Combined scenarios

A scenario can vary demand, cost, and capacity simultaneously. It must be clearly documented which parameter combination is treated as low, baseline, or high.

### 16.4. Robustness

A robust decision is one that remains acceptable across many plausible situations, rather than only being best for a single parameter set.

For example, a work schedule may not be strictly optimal in the normal case yet still remain feasible when one job is delayed.

### 16.5. Do not confuse optimality with robustness

Being optimal for a deterministic model does not mean being robust against all fluctuations. When uncertainty matters, robust optimization, stochastic optimization, or multi-scenario evaluation may be needed.

## 17. From mathematical model to algorithm

### 17.1. Specifying inputs and outputs

Once a model is established, determine:

- What input data must be supplied?
- What are the unit and data type of each field?
- What output needs to be returned?
- What conditions must be checked before computing?
- How should the infeasible case (no solution) be handled?

### 17.2. Invariants

An invariant is a condition that must always hold during execution or after each update step.

For example, when assigning jobs:

\[
\sum_t x_{it}=1
\]

must hold after finishing the schedule for each job i.

In a queue-processing algorithm, the number of elements cannot be negative:

\[
q_t\geq0.
\]

Invariants help turn mathematical assumptions and constraints into software test conditions.

### 17.3. Data types reflecting domains

If a variable only takes true/false, use a Boolean type. If a variable counts quantities, use an integer type. If a variable represents a ratio, use floating-point or an appropriate decimal type.

A program's data types should reflect the model's domains. However, computer data types also have representation limits such as integer overflow, precision, and finite value ranges.

### 17.4. Input validation

Inputs need to be validated:

- Non-negative quantities.
- Ratios within permitted bounds.
- Object IDs exist.
- Start time is not after end time.
- Total probability is normalized.

This checking prevents out-of-domain data from rendering the model meaningless.

## 18. Common mistakes in modeling

- **Starting with formulas before defining the question:** easily produces a model that does not address the actual need.
- **Not stating the boundary:** readers do not know which factors were omitted.
- **Confusing variables with parameters:** known data and decisions to be found play different roles.
- **Not declaring domains:** fractional solutions may appear for quantities that must be integers.
- **Using binary variables for multi-state quantities:** multiple variables or an appropriate encoding are needed.
- **Treating categorical labels as numbers:** arithmetic addition and comparison may have no meaning for labels.
- **Omitting units:** the model may add or compare incompatible quantities.
- **Unchecked linearity assumptions:** discounts, fixed fees, or interactions may make relations nonlinear.
- **Hidden time assumptions:** a daily average is not the same as values at individual points in time.
- **Confusing assumptions with constraints:** something assumed true is not always a decision condition that must be satisfied.
- **Using forecast data as certain data:** the level of uncertainty must be described.
- **Forgetting the infeasible case:** there may be no option satisfying all constraints.
- **Rounding solutions without checking:** rounding can break feasibility.
- **Not testing the model against reality:** an internally correct model does not necessarily reflect the real system accurately.
- **Adding too much detail:** increasing the number of parameters without improving the answer can make the model hard to use.
- **Not recording assumption versions:** results cannot be reproduced without knowing which set of assumptions was used.

## 19. Integrated practical workflow

When given a real-world problem, follow this sequence:

1. **Write the question:** state precisely what needs to be predicted, explained, or decided.
2. **Choose the boundary:** define the objects, time, and space under consideration.
3. **List the data:** separate observed data, known parameters, and missing data.
4. **Define variables:** record the name, meaning, unit, and role of each variable.
5. **Choose domains:** continuous, integer, binary, categorical, or vector.
6. **State assumptions:** explicitly note what is treated as fixed, independent, linear, or divisible.
7. **Write relations:** translate descriptive statements into equations, inequalities, functions, or graph structures.
8. **Define the criterion:** if selecting an option is required, clearly state the objective function and rationale.
9. **Check dimensionality:** ensure units in every relation are compatible.
10. **Check feasibility:** determine whether any option satisfies all conditions.
11. **Solve or simulate:** choose a method suited to the model structure.
12. **Verify:** test small examples, boundary cases, invariants, and real data.
13. **Analyze sensitivity:** examine how results change when parameters or assumptions change.
14. **Interpret limitations:** state clearly what the results can and cannot conclude.
15. **Update the model:** add detail only when there is concrete evidence or need.

## 20. Self-check

1. How does a mathematical model differ from a real-world situation?
2. Why must the question and boundary be defined before defining variables?
3. Distinguish decision variables, parameters, and state variables.
4. What role does a variable's domain play?
5. When should continuous, integer, and binary variables be used?
6. Why can categorical labels not automatically be used as numbers?
7. What does the linearity assumption mean?
8. Distinguish definitions, domains, assumptions, and constraints.
9. Why is it necessary to check units?
10. How does a deterministic model differ from a probabilistic model?
11. How do verification and validation differ?
12. How do invariants help when turning a model into an algorithm?
13. Why can rounding a solution break feasibility?
14. What question does sensitivity analysis answer?
15. When should the level of detail of a model be increased?

**Suggested answers:**

1. A model is a selective representation that retains only elements relevant to the question.
2. Because the question and boundary determine the objects, data, and required level of detail.
3. Decision variables are choices to be found; parameters are data fixed during a solve; state variables describe the system's condition at a point in time.
4. It restricts valid values and affects the structure of the solving algorithm.
5. Continuous for divisible quantities; integer for counts; binary for yes/no decisions.
6. Labels lack natural arithmetic spacing; meaningful encoding is required.
7. Each variable's contribution is treated as linearly additive with constant coefficients.
8. A definition states a symbol's meaning; a domain states permitted values; an assumption states what is accepted as true; a constraint is what a solution must satisfy.
9. To avoid adding or comparing quantities with different dimensions.
10. A deterministic model uses fixed parameters; a probabilistic model represents variation using random variables or distributions.
11. Verification checks whether the model/program is built correctly according to specification; validation checks whether the model fits reality for the intended purpose.
12. Invariants turn mathematical conditions into conditions that must always hold during execution.
13. Because rounded values may violate equations, inequalities, or integer domains.
14. It examines how results change when data or assumptions change.
15. When the baseline model fails to explain significant discrepancies or decision needs require additional detail.

## 21. Connections to subsequent topics

Modeling begins with a question and a boundary, then identifies objects, variables, parameters, domains, and assumptions. Mathematical relations turn natural-language descriptions into structures that can be reasoned about; units check consistency; validation with data and boundary cases evaluates how well the model fits.

When a model is turned into an algorithm, domains become data types and invariants become check conditions. When data are uncertain, intervals, scenarios, or probabilistic models are needed. These skills form the foundation for further study in optimization, graph models, probability, algorithm analysis, simulation, and software system design.
