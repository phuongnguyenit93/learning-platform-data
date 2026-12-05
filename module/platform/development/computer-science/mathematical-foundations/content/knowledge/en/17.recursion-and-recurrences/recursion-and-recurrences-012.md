# Modeling discrete processes with difference equations

Many processes change step by step: an account balance after each month, remaining inventory after each day, population size across breeding seasons, the state of a system after each processing cycle, or the position of an object at sampling times. When time is divided into discrete steps, we can describe the change using **difference equations**.

A difference equation relates the state at the current step to the state at one or more previous steps. It helps turn a verbal description into a model that can be computed, predicted, analyzed for stability, and implemented as an algorithm. This lesson presents how to choose state variables, set up equations from rules of change, specify initial conditions, and check whether a model fits the process being described.

## 1. Discrete processes and state variables

### 1.1. Discrete time

In a discrete model, we observe the system at time points:

\[
t_n=n\Delta t,\qquad n=0,1,2,\ldots
\]

Where:

- \(n\) is the step index, taking non-negative integer values.
- \(\Delta t\) is the time interval between two consecutive observations.
- \(t_n\) is the time point corresponding to step \(n\).

For example, if a balance is measured at the end of each month, one step corresponds to one month. If the number of requests remaining in a queue is counted after each processing cycle, one step corresponds to one cycle.

Not every discrete process uses time as the index. An algorithm can also be described by the number of iterations, the length of the processed prefix, or the number of consumed elements.

### 1.2. State variables

A **state variable** describes the necessary information about the system at a step. The notation \(x_n\) usually represents the state at step \(n\).

Examples:

| Process | Possible state variables |
|---|---|
| Savings account | Balance \(B_n\) |
| Warehouse | Inventory level \(I_n\) |
| Population | Number of individuals \(P_n\) |
| Queue | Number of waiting requests \(Q_n\) |
| Moving object | Position \(s_n\) and velocity \(v_n\) |
| Multi-group system | State vector \(\mathbf{x}_n\) |

A good state must contain enough information to determine the next step given the update rule and inputs. If knowing only the current quantity is insufficient because the next step also depends on another unrecorded variable, we need to expand the state vector.

### 1.3. Inputs and parameters

A process is typically affected by:

- **Time-varying input** \(u_n\): deposit amount, incoming stock, new requests, or external influence at step \(n\).
- **Parameters** \(\theta\): interest rate, growth rate, state transition probabilities, or processing capacity.
- **Initial condition** \(x_0\): the starting state of the system.

A general model has the form:

\[
x_{n+1}=F(n,x_n,u_n;\theta).
\]

If there is no time-varying input, we can write concisely:

\[
x_{n+1}=F(x_n).
\]

This model states that the new state is determined from the current state, step index, inputs, and parameters.

## 2. Finite differences

### 2.1. First difference

For a sequence \(x_0,x_1,x_2,\ldots\), the **first forward difference** is defined as:

\[
\boxed{\Delta x_n=x_{n+1}-x_n.}
\]

It measures the change of the sequence from step \(n\) to step \(n+1\).

For example, if:

\[
x_n=5+3n,
\]

then:

\[
\Delta x_n=x_{n+1}-x_n=3.
\]

The sequence increases by 3 at each step.

If each step corresponds to a time interval \(\Delta t\), the average rate of change over the step is:

\[
\frac{x_{n+1}-x_n}{\Delta t}
=\frac{\Delta x_n}{\Delta t}.
\]

### 2.2. First-order difference equation

If the amount of change depends on the current state, we can describe it as:

\[
\Delta x_n=g(n,x_n).
\]

Substitute the definition of the difference:

\[
\boxed{x_{n+1}=x_n+g(n,x_n).}
\]

This is the state update equation. For example, if each step increases the quantity by a fixed amount \(c\):

\[
\Delta x_n=c
\quad\Longleftrightarrow\quad
x_{n+1}=x_n+c.
\]

### 2.3. Second difference

The second difference is the difference of the first difference:

\[
\Delta^2x_n=\Delta x_{n+1}-\Delta x_n.
\]

Expand:

\[
\boxed{\Delta^2x_n=x_{n+2}-2x_{n+1}+x_n.}
\]

It describes the change in the amount of increase. If \(\Delta^2x_n\) is positive, the first difference increases; if negative, the first difference decreases.

For example, with \(x_n=n^2\):

\[
\Delta x_n=2n+1,\qquad \Delta^2x_n=2.
\]

The second difference is constant, analogous to the role of the second derivative for a quadratic function in a continuous model.

### 2.4. Higher-order differences

Recursive definition:

\[
\Delta^0x_n=x_n,\qquad
\Delta^{k+1}x_n=\Delta^k x_{n+1}-\Delta^k x_n.
\]

Higher-order differences help describe more complex laws of change. For instance, a sequence that is a degree-\(k\) polynomial in \(n\) has a constant `k`-th difference and a `(k+1)`-th difference equal to 0.

## 3. Difference equations and recurrence relations

The two terms are closely related:

- A **recurrence relation** describes a term through one or more other terms of the sequence.
- A **difference equation** is often written using finite differences, such as \(\Delta x_n=c\) or \(\Delta^2x_n=a\), and can then be rewritten as a relation between terms.

In many texts, the two terms are used almost interchangeably. The important point is that the model must specify the indices, the applicable domain, and the initial conditions.

Example:

\[
\Delta x_n=3
\]

is equivalent to:

\[
x_{n+1}-x_n=3
\]

or:

\[
x_{n+1}=x_n+3.
\]

If we also know \(x_0=4\), the entire sequence is determined:

\[
x_n=4+3n.
\]

## 4. Procedure for modeling a discrete process

To turn a real-world description into a difference equation, one can follow these steps:

1. **Choose the time unit or processing step:** decide whether one step is one second, one day, one month, one loop iteration, or one update.
2. **Choose the state variables:** specify the quantity to track at the start or end of each step.
3. **Identify factors changing the state:** analyze inflows, outflows, growth, decay, and external influences.
4. **Write the balance law:** the new state equals the old state plus additions minus reductions, or use an appropriate state transition rule.
5. **Specify parameters and inputs:** state values, units, and reasonable ranges for each quantity.
6. **Provide initial conditions:** specify the state at the starting step; higher-order equations may require multiple initial values.
7. **Check domain and constraints:** non-negative quantities, probabilities in \([0,1]\), finite capacity, or physical limits.
8. **Test the model:** evaluate initial steps, examine boundary cases, and compare with data or known laws.

A clear model must answer the question: knowing the current state and the next step's input, can we compute the next state consistently?

## 5. Models with fixed addition or subtraction

### 5.1. Constant change

Suppose a system increases by \(c\) units after each step:

\[
\Delta x_n=c.
\]

We have:

\[
x_{n+1}=x_n+c.
\]

With initial condition \(x_0\), expanding gives:

\[
\begin{aligned}
x_1&=x_0+c,\\
x_2&=x_0+2c,\\
x_3&=x_0+3c.
\end{aligned}
\]

It follows that:

\[
\boxed{x_n=x_0+cn.}
\]

This is a model of linear growth in the number of steps. If \(c<0\), the state decreases linearly; if \(c=0\), the state is constant.

### 5.2. Example: accumulated data volume

A device writes an additional 120 MB of data per hour. Initially the storage already has 500 MB. Assuming a steady write rate and ignoring capacity limits:

\[
D_{n+1}=D_n+120,\qquad D_0=500.
\]

After \(n\) hours:

\[
D_n=500+120n\quad\text{(MB)}.
\]

After 6 hours:

\[
D_6=500+120\cdot6=1220\text{ MB}.
\]

If the device capacity is finite, the model must add a storage-full condition or a data-deletion mechanism.

## 6. Proportional growth models

### 6.1. Rate of change proportional to state

Suppose at each step the state increases by a proportion \(r\) of its current value:

\[
\Delta x_n=rx_n.
\]

It follows that:

\[
\boxed{x_{n+1}=(1+r)x_n.}
\]

Set \(a=1+r\), giving:

\[
x_n=a^n x_0=(1+r)^n x_0.
\]

This is an exponential growth model. If \(-1<r<0\), the state decreases proportionally; if \(r>0\), the state increases proportionally.

### 6.2. Example: population growing proportionally

Suppose a population initially has 800 individuals and grows by 5% after each season. A simple model:

\[
P_{n+1}=1.05P_n,\qquad P_0=800.
\]

After \(n\) seasons:

\[
P_n=800(1.05)^n.
\]

After 3 seasons:

\[
P_3=800(1.05)^3\approx926.1.
\]

If \(P_n\) represents the actual number of individuals, the model result may need rounding or a probabilistic model. The fixed-rate model also assumes unlimited resources and environmental conditions.

## 7. Linear models with an additive source

### 7.1. Affine equation

Many processes have both a part proportional to the current state and a fixed additive amount:

\[
\boxed{x_{n+1}=ax_n+b.}
\]

Here \(a\) describes the fraction of the state retained or scaled, while \(b\) is the net addition at each step.

If \(a\ne1\), expansion gives:

\[
x_n=a^nx_0+b(1+a+\cdots+a^{n-1}).
\]

Using the geometric sum formula:

\[
\boxed{
x_n=a^nx_0+b\frac{1-a^n}{1-a}
\quad(a\ne1).
}
\]

If \(a=1\):

\[
\boxed{x_n=x_0+nb.}
\]

### 7.2. Equilibrium state

An equilibrium state \(x^*\) is a value that remains unchanged across steps:

\[
x^*=ax^*+b.
\]

If \(a\ne1\):

\[
\boxed{x^*=\frac{b}{1-a}.}
\]

Set the deviation \(e_n=x_n-x^*\). Then:

\[
e_{n+1}=ae_n,
\qquad e_n=a^ne_0.
\]

If \(|a|<1\), the deviation approaches 0 and the state converges to equilibrium. If \(|a|>1\), the deviation usually grows in magnitude. If \(a=-1\), the deviation flips sign at each step without shrinking to 0 unless it started at equilibrium.

### 7.3. Example: account balance with periodic deposits

An account has balance \(B_n\) at the start of month \(n\). Each month the balance earns interest rate \(r\), after which the user deposits an additional \(d\) at the end of the month. Model:

\[
B_{n+1}=(1+r)B_n+d,\qquad B_0\text{ known}.
\]

If \(r\ne0\):

\[
B_n=(1+r)^nB_0+
d\frac{(1+r)^n-1}{r}.
\]

If there is no interest, \(r=0\), we have:

\[
B_n=B_0+nd.
\]

The order of interest calculation and deposit is part of the model. If the deposit is made at the beginning of the month and also earns interest during that month, the equation will be different:

\[
B_{n+1}=(1+r)(B_n+d).
\]

The two models cannot be used interchangeably; they must match the actual rule.

## 8. Inventory models using difference equations

### 8.1. Inventory balance

Let \(I_n\) be the inventory in the warehouse at the beginning of period \(n\), \(R_n\) be the quantity received during the period, and \(D_n\) be the demand or quantity shipped during the period.

If all demand is met and there is no capacity limit:

\[
\boxed{I_{n+1}=I_n+R_n-D_n.}
\]

This is a balance equation: ending inventory equals beginning inventory plus receipts minus shipments.

### 8.2. Example

A warehouse has 250 products. Each day it receives 40 products and ships 55 products:

\[
I_{n+1}=I_n+40-55=I_n-15,
\qquad I_0=250.
\]

If we keep applying the linear equation:

\[
I_n=250-15n.
\]

After 10 days, the model gives \(I_{10}=100\) products.

However, after day 16 the linear model will give negative inventory. That shows the assumption “all demand is met” no longer holds once the warehouse runs out of stock.

### 8.3. Adding inventory bounds and shortages

If inventory cannot be negative and the warehouse has maximum capacity \(C\), a simple model can be:

\[
I_{n+1}=
\min\left(C,\max(0,I_n+R_n-D_n)\right).
\]

This model assumes goods exceeding capacity are rejected and demand exceeding available goods is lost. If the business records backorders, a backlog variable \(L_n\) must be added instead of clamping inventory to 0 and discarding the shortage.

For example, when demand exceeds available stock:

\[
L_{n+1}=\max(0,D_n-(I_n+R_n))
\]

can represent the shortage in the period, depending on how beginning backlog and old orders are handled. A realistic model must specify priority rules and when arrivals and shipments are recorded.

## 9. Modeling motion with second-order differences

### 9.1. Discrete position and velocity

Let \(s_n\) be the position of an object at time \(t_n=n\Delta t\). The average velocity over the step from \(n\) to \(n+1\) is:

\[
v_n=\frac{s_{n+1}-s_n}{\Delta t}.
\]

Difference acceleration can be described through the change in velocity:

\[
a_n=\frac{v_n-v_{n-1}}{\Delta t}.
\]

Substitute the velocity expression:

\[
a_n=
\frac{s_{n+1}-2s_n+s_{n-1}}{(\Delta t)^2}.
\]

Therefore:

\[
\boxed{s_{n+1}-2s_n+s_{n-1}=a_n(\Delta t)^2.}
\]

This is a second-order difference equation for position.

### 9.2. Constant acceleration

If \(a_n=a\) is constant:

\[
s_{n+1}-2s_n+s_{n-1}=a(\Delta t)^2.
\]

To determine the sequence, two initial values \(s_0,s_1\) are needed. The solution is:

\[
\boxed{
s_n=s_0+n(s_1-s_0)
+\frac{a(\Delta t)^2}{2}n(n-1).
}
\]

If we set the first-step velocity \(v_0=(s_1-s_0)/\Delta t\), the formula becomes:

\[
s_n=s_0+n v_0\Delta t+
\frac{a(\Delta t)^2}{2}n(n-1).
\]

This is the discrete formula under the convention that acceleration is computed from the velocity difference between two consecutive steps. It resembles the continuous motion formula, yet the coefficient in the quadratic part reflects step-by-step updating.

### 9.3. Numerical example

An object has \(s_0=2\) m, \(s_1=5\) m, time step \(\Delta t=1\) s, and discrete acceleration \(a=2\) m/s². Then:

\[
s_n=2+3n+n(n-1)=n^2+2n+2.
\]

At step \(n=3\):

\[
s_3=9+6+2=17\text{ m}.
\]

## 10. Bounded growth models

### 10.1. Why might a proportional growth model be unsuitable?

The model:

\[
P_{n+1}=(1+r)P_n
\]

assumes a constant growth rate. For populations, limited resources, space, and competition can cause the growth rate to decrease when the population becomes large.

### 10.2. Discrete logistic model

A commonly used model is:

\[
\boxed{
P_{n+1}=P_n+rP_n\left(1-\frac{P_n}{K}\right).
}
\]

Where:

- \(P_n\) is the population size at step \(n\).
- \(r\) is the per-step growth parameter.
- \(K\) is the carrying capacity of the environment.

When \(P_n\) is small compared to \(K\), the factor \(1-P_n/K\) is close to 1, so the population grows nearly proportionally at rate \(r\). As \(P_n\) approaches \(K\), the increase shrinks. At \(P_n=K\), the change equals 0.

### 10.3. Equilibrium and local stability

Equilibrium states satisfy:

\[
P=P+rP\left(1-\frac PK\right).
\]

For \(r\ne0\), we get \(P=0\) or \(P=K\).

Consider the update function:

\[
F(P)=P+rP\left(1-\frac PK\right).
\]

Derivative:

\[
F'(P)=1+r-\frac{2rP}{K}.
\]

At \(P=K\):

\[
F'(K)=1-r.
\]

Thus the equilibrium \(K\) is locally stable when:

\[
|1-r|<1
\quad\Longleftrightarrow\quad
0<r<2.
\]

This conclusion describes behavior near the equilibrium point. For large parameters, the population may oscillate strongly; the model must also be checked for conditions ensuring \(P_n\) stays non-negative and within a meaningful range.

## 11. Systems of difference equations and state vectors

### 11.1. Multiple state variables

When a system has multiple interacting components, we group the state into a vector:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_{1,n}\\
x_{2,n}\\
\vdots\\
x_{m,n}
\end{bmatrix}.
\]

A linear system with inputs usually has the form:

\[
\boxed{\mathbf{x}_{n+1}=A\mathbf{x}_n+B\mathbf{u}_n.}
\]

Here \(A\) describes internal state transitions, \(B\) describes the effect of inputs, and \(\mathbf{u}_n\) is the input vector at step \(n\).

If an output quantity needs to be observed:

\[
\mathbf{y}_n=C\mathbf{x}_n.
\]

### 11.2. Example: transitioning between two states

Suppose a group of objects can only be in state 1 or state 2. At each step:

- A fraction \(p\) from state 1 moves to state 2.
- A fraction \(q\) from state 2 moves to state 1.

Set:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_{1,n}\\
x_{2,n}
\end{bmatrix}.
\]

Then:

\[
\mathbf{x}_{n+1}
=
\begin{bmatrix}
1-p&q\\
p&1-q
\end{bmatrix}
\mathbf{x}_n,
\qquad 0\leq p,q\leq1.
\]

Both columns of the matrix sum to 1, so the total number of objects is conserved:

\[
x_{1,n+1}+x_{2,n+1}=x_{1,n}+x_{2,n}.
\]

This example shows that a state transition matrix is a compact representation of a multi-variable discrete process.

### 11.3. Multi-step model

If there is no external input:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n,
\]

then:

\[
\mathbf{x}_n=A^n\mathbf{x}_0.
\]

Therefore, analyzing matrix powers helps forecast the state after many steps and study the steady state of the system.

## 12. Order of a difference equation and initial conditions

### 12.1. First order

The equation:

\[
x_{n+1}=F(n,x_n)
\]

needs only one initial value \(x_0\), provided the rule determines every subsequent step.

### 12.2. Second order

The equation:

\[
x_{n+2}=F(n,x_{n+1},x_n)
\]

usually requires two initial values \(x_0,x_1\).

Fibonacci example:

\[
F_{n+2}=F_{n+1}+F_n,
\qquad F_0=0,\ F_1=1.
\]

### 12.3. Order \(k\)

A `k`-th order difference equation usually relates \(x_{n+k}\) to previous values:

\[
x_{n+k}=G(n,x_{n+k-1},\ldots,x_n).
\]

If the right-hand side is uniquely determined, \(k\) initial values are usually required:

\[
x_0,x_1,\ldots,x_{k-1}.
\]

Missing initial conditions can allow multiple sequences to satisfy the equation; initial conditions incompatible with the domain can leave the model undefined.

## 13. Analyzing second-order linear difference equations

### 13.1. General form

A second-order linear difference equation with constant coefficients has the form:

\[
x_{n+2}+p x_{n+1}+q x_n=g_n.
\]

If \(g_n=0\), the equation is homogeneous:

\[
x_{n+2}+p x_{n+1}+q x_n=0.
\]

We need two initial conditions \(x_0,x_1\).

### 13.2. Characteristic equation

Try the form \(x_n=\lambda^n\). Substitute into the homogeneous equation:

\[
\lambda^{n+2}+p\lambda^{n+1}+q\lambda^n=0.
\]

For \(\lambda\ne0\), divide by \(\lambda^n\):

\[
\boxed{\lambda^2+p\lambda+q=0.}
\]

This is the characteristic equation.

- If there are two distinct roots \(\lambda_1,\lambda_2\), the general solution has the form \(x_n=c_1\lambda_1^n+c_2\lambda_2^n\).
- If there is a double root \(\lambda\), the general solution has the form \(x_n=(c_1+c_2n)\lambda^n\).
- If there is a pair of complex conjugate roots, the real sequence can be expressed as a combination of trigonometric functions multiplied by an exponentially growing or decaying amplitude.

The constants are determined from the initial conditions. This shows that the solution of a difference equation can grow, decay, or oscillate depending on the characteristic roots.

### 13.3. Fibonacci example

With:

\[
F_{n+2}=F_{n+1}+F_n,
\]

the characteristic equation is:

\[
\lambda^2-\lambda-1=0.
\]

Two roots:

\[
\lambda_1=\frac{1+\sqrt5}{2},\qquad
\lambda_2=\frac{1-\sqrt5}{2}.
\]

Combining the solution with \(F_0=0,F_1=1\) gives the closed form:

\[
F_n=\frac{\lambda_1^n-\lambda_2^n}{\sqrt5}.
\]

This model describes a sequence generated from two previous values; the closed form is useful for analyzing growth rate without computing all terms sequentially.

## 14. Equilibria and stability of a model

### 14.1. Equilibrium point

For an autonomous model:

\[
x_{n+1}=F(x_n),
\]

an equilibrium point \(x^*\) satisfies:

\[
x^*=F(x^*).
\]

If the system starts right at \(x^*\), it stays in that state through all steps.

### 14.2. Stability

An equilibrium point is called asymptotically stable if states starting sufficiently close to it converge toward that point as \(n\) increases.

For a differentiable one-variable model, a common sufficient condition for equilibrium \(x^*\) to be asymptotically stable is:

\[
|F'(x^*)|<1.
\]

If \(|F'(x^*)|>1\), small perturbations are usually amplified. If the magnitude equals 1, further analysis is needed; checking only the first derivative is inconclusive.

### 14.3. Stability of linear models

With:

\[
x_{n+1}=ax_n,
\]

we have:

\[
x_n=a^nx_0.
\]

Therefore:

- \(|a|<1\): the state approaches 0.
- \(a=1\): the state remains unchanged.
- \(a=-1\): the state alternates sign at each step with constant magnitude.
- \(|a|>1\): the magnitude grows exponentially if \(x_0\ne0\).

For a vector system \(\mathbf{x}_{n+1}=A\mathbf{x}_n\), long-term behavior is related to the eigenvalues of \(A\). If all eigenvalues have modulus less than 1, the state approaches the zero vector; if any eigenvalue has modulus greater than 1, there is a growing state direction. The case of eigenvalues with modulus equal to 1 requires examining finer structure.

## 15. Discrete models and continuous models

### 15.1. Differences in representation

Continuous models usually describe rates of change using derivatives:

\[
\frac{dx}{dt}=f(t,x).
\]

Discrete models describe differences between steps:

\[
\frac{x_{n+1}-x_n}{\Delta t}=f(t_n,x_n).
\]

Hence:

\[
x_{n+1}=x_n+\Delta t\,f(t_n,x_n).
\]

This is the forward Euler update, a way to discretize a differential equation. It is only an approximation of the continuous model in general, and the error depends on the time step and properties of the system.

### 15.2. Not every discrete model is an approximation

Some processes inherently occur in discrete periods: end-of-day transactions, batch processing rounds, breeding seasons, or game turns. For those processes, a difference equation can be the natural model from the start.

Therefore, one must distinguish:

- A discrete model built directly from step-by-step rules.
- A discrete model created by approximating a continuous equation.

The two have different meanings and errors.

### 15.3. Choosing the time step

If a process changes rapidly while \(\Delta t\) is too large, the model may miss important fluctuations or produce behavior absent from the real system. Too small a step increases computation and requires finer-grained data.

Choosing \(\Delta t\) requires balancing accuracy, observability, computational cost, and the goal of the model.

## 16. Modeling in computer science

### 16.1. Counters and accumulators

A counter increments when events occur:

\[
C_{n+1}=C_n+u_n,
\]

where \(u_n\) is the number of events occurring at step \(n\). If \(u_n=1\), each step has exactly one event and \(C_n=C_0+n\).

### 16.2. Request queues

Let \(Q_n\) be the number of waiting requests at the start of a cycle, \(A_n\) be the number of newly arriving requests, and \(S_n\) be the number of requests processed. An ideal model:

\[
Q_{n+1}=\max(0,Q_n+A_n-S_n).
\]

If the system has capacity limit \(C\), we can add a cap:

\[
Q_{n+1}=\min(C,\max(0,Q_n+A_n-S_n)).
\]

The model needs to state clearly whether requests exceeding capacity are rejected, dropped, or placed into an external queue.

### 16.3. Memory and resources

Remaining resources can be described by:

\[
M_{n+1}=M_n+R_n-U_n,
\]

where \(R_n\) is newly allocated resources and \(U_n\) is usage. If resources are bounded, the model must handle depletion or overflow states.

### 16.4. Iterative algorithms

An algorithm updating an estimate across loop iterations can be described as:

\[
x_{n+1}=F(x_n).
\]

For example, an iterative root-finding method can generate a sequence \(x_0,x_1,\ldots\). Analyzing the difference equation helps study whether the sequence converges to the desired root, the convergence speed, and conditions to avoid oscillation or divergence.

## 17. Checking whether a model is reasonable

An equation can be algebraically valid yet still describe the process incorrectly. After setting up a model, check:

- **Units:** both sides of the equation must have the same units; rate parameters must match the duration of one step.
- **Initial conditions:** does the initial value match the start time of measurement?
- **Value domain:** can counts become negative, can probabilities exceed 1, or can inventory exceed capacity?
- **Special cases:** if input is 0, growth rate is 0, or the system has no external influence, are the results reasonable?
- **Balance:** do total inflows, outflows, and state changes match?
- **Stability:** are small errors in the initial state amplified?
- **Data:** do predictions match observations within the range for which the model was designed?
- **Assumptions:** are parameters truly constant across steps; are there delays or omitted factors?

Simple models are often easy to analyze, yet they are useful only when their assumptions match the question being asked.

## 18. Comprehensive example: modeling a system with loss and replenishment

A tank contains \(x_n\) liters of water at the start of day \(n\). Each day the tank loses 4% of its water due to evaporation and has 12 liters pumped in at the end of the day. Initially the tank has 200 liters. Ignore capacity limits:

### Step 1: Choose variables and parameters

- \(x_n\): amount of water at the start of day \(n\), in liters.
- Retention fraction after loss: \(a=1-0.04=0.96\).
- Replenishment amount: \(b=12\) liters/day.

### Step 2: Set up the equation

After loss, \(0.96x_n\) remains. At the end of the day 12 liters are pumped in:

\[
\boxed{x_{n+1}=0.96x_n+12,\qquad x_0=200.}
\]

### Step 3: Compute several steps

\[
\begin{aligned}
x_1&=0.96\cdot200+12=204,\\
x_2&=0.96\cdot204+12=207.84,\\
x_3&=0.96\cdot207.84+12=211.5264.
\end{aligned}
\]

### Step 4: Find equilibrium

\[
x^*=0.96x^*+12
\]

so:

\[
0.04x^*=12
\quad\Longrightarrow\quad
\boxed{x^*=300\text{ liters}.}
\]

Since \(|0.96|<1\), the state approaches 300 liters:

\[
x_n=300+(200-300)(0.96)^n.
\]

### Step 5: Interpret model limitations

The result assumes the tank has no capacity limit, the evaporation rate is always 4%, and the pumped amount is always 12 liters per day. If the tank holds at most 250 liters, the model must add an overflow rule or capacity cap; then the 300-liter equilibrium state is no longer feasible.

## 19. Common mistakes

- **Not defining what one step is:** one cannot interpret \(n\) or parameters if the time interval is unclear.
- **Mixing beginning-of-period and end-of-period states:** the order of recording inflows and outflows changes the equation.
- **Confusing amount of change with rate of change:** increasing by 5 units differs from increasing by 5%.
- **Missing initial conditions:** a `k`-th order equation usually needs \(k\) starting values.
- **Ignoring time-varying inputs:** arrivals or demand may vary from step to step.
- **Not checking the domain:** linear models can produce negative inventory or negative population counts.
- **Using parameters in wrong units:** a monthly rate cannot be applied directly per day without conversion.
- **Equating discrete models with continuous models:** Euler updates are approximations, not exact equalities for every system.
- **Ignoring stability:** an equation may define every step while the state still grows unboundedly or oscillates.
- **Over-interpreting:** a predictive model is only reliable within the range of its assumptions and supporting data.

## 20. Self-check

1. What does the state variable \(x_n\) represent?
2. How is the first forward difference defined?
3. Write the difference equation for a process that increases by \(c\) units per step.
4. If the state increases proportionally at rate \(r\), what is the update formula?
5. For \(x_{n+1}=ax_n+b\), what is the equilibrium condition \(x^*\)?
6. Why does a second-order difference equation usually need two initial conditions?
7. Write the inventory equation with receipts \(R_n\) and shipments \(D_n\).
8. How does the second difference of position relate to discrete acceleration?
9. What is a common local stability condition for a single-variable equilibrium point?
10. Why does the logistic model differ from a fixed-rate growth model?
11. Distinguish a difference equation built directly from one obtained by forward Euler.
12. Name at least three things to check when evaluating a practical model.

**Suggested answers:**

1. The state of the system at step \(n\).
2. \(\Delta x_n=x_{n+1}-x_n\).
3. \(x_{n+1}=x_n+c\), together with an initial condition.
4. \(x_{n+1}=(1+r)x_n\).
5. \(x^*=ax^*+b\); if \(a\ne1\), \(x^*=b/(1-a)\).
6. Because the new term depends on the two previous terms.
7. \(I_{n+1}=I_n+R_n-D_n\), assuming no capacity limit and all demand is met.
8. \(s_{n+1}-2s_n+s_{n-1}=a_n(\Delta t)^2\).
9. \(|F'(x^*)|<1\).
10. The logistic model makes the growth rate depend on the population level relative to carrying capacity \(K\).
11. A direct model stems from step-by-step rules; forward Euler is a discretization approximation of a differential equation.
12. One can check units, initial conditions, value domains, balance, stability, data, and assumptions.

## 21. Connection to upcoming topics

Difference equations describe processes using states and step-by-step update rules. Choosing the right state variables, initial conditions, parameters, and units determines whether a model reflects the system. First differences measure change; second differences describe changes in change; vector systems describe multiple interacting components.

Once an equation is set up, we can solve recurrences, find equilibrium states, study stability, and evaluate growth rates. Those tools connect discrete mathematics with system modeling, simulation, iterative algorithms, and analyzing the long-term behavior of programs.
