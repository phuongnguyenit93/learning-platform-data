# Flow networks, capacities, and flow conservation

A flow network describes how a quantity is transferred from a source to a sink through routes with limits. That quantity may be water in pipes, data across network links, goods through a transportation system, or work through processing stages. Each arc has a **capacity** indicating the maximum amount transferable across the arc; at intermediate nodes, the incoming amount must equal the outgoing amount.

The three components forming a flow model are a directed network structure, capacity limits, and conservation conditions. When these three components are properly understood, one can determine whether a flow assignment is valid, compute the total amount transferred from source to sink, and derive system bounds.

This lesson belongs to the **Paths and Networks** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners develop skills in reasoning about correctness, analyzing algorithmic growth, and modeling problems with mathematical notation and structures.

After this lesson, learners can:

- Model a transfer system as a directed network with a source and a sink.
- Determine arc capacities and distinguish capacity from actual flow amount.
- State the non-negativity and capacity constraints.
- Write the flow conservation condition at intermediate nodes.
- Compute the flow value using net outflow at the source or net inflow at the sink.
- Check whether a flow assignment satisfies all constraints.
- Explain the role of cuts and upper bounds created by capacities.
- Identify parallel arcs, opposite arcs, and conventions in network representation.
- Apply the model to transportation, data transmission, distribution, and scheduling.

## 1. What is a flow network?

A **flow network** is a directed graph with capacities on each arc, together with a designated source vertex and sink vertex.

We denote the network:

\[
N=(G,c,s,t),
\]

where:

- \(G=(V,E)\) is a directed graph.
- \(V\) is the set of vertices.
- \(E\) is the set of directed arcs.
- \(c:E\to\mathbb{R}_{\geq0}\) assigns a capacity to each arc.
- \(s\in V\) is the **source**.
- \(t\in V\) is the **sink** (destination), with \(s\ne t\).

An arc \(e=(u,v)\) goes from vertex \(u\) to vertex \(v\). The direction of the arc indicates the permitted direction of flow transfer in the original model.

The capacity \(c(u,v)\) is the maximum amount allowed to pass through the arc from \(u\) to \(v\) per unit time or over a chosen operational interval. Units must be consistent across the entire network, such as liters per minute, data packets per second, or tons per day.

### 1.1. Source and sink

The source \(s\) is where the quantity enters the network. The sink \(t\) is where the quantity is collected.

Vertices other than \(s,t\) are called **intermediate vertices**. They forward flow through the network.

Example:

~~~text
       7
  s ------> a
  |          \
5 |           \ 4
  v            v
  b ----------> t
        8
~~~

In the figure, \(s\) is the source, \(t\) is the sink, and \(a,b\) are intermediate vertices. The numbers on the arcs represent capacities. This figure only illustrates the structure; a specific flow assignment must also specify the actual amount passing through each arc.

### 1.2. Why must the network be directed?

Flow describes an amount transferred from one end to the other. In many systems, the transfer direction matters:

- Water flows through valves in the installed direction.
- Packets are routed from one router to another.
- Goods are transported from warehouses to distribution centers.
- Work moves through stages in order.

If a physical link permits transfer in both directions, it can be modeled by two opposite arcs. These two arcs have their own capacities and their own flow amounts.

### 1.3. Capacity is not flow

Two quantities must be distinguished:

- **Capacity** \(c(e)\): the maximum limit permitted by the arc.
- **Flow** \(f(e)\): the amount currently transferred through the arc.

For example, an arc with capacity 10 units may currently be carrying 0, 4, or 10 units. The validity condition is that flow is non-negative and does not exceed capacity.

Capacity is a property of the network; flow is an operating plan on the network.

## 2. Flow function and capacity constraints

A **flow** is a function:

\[
f:E\to\mathbb{R}_{\geq0},
\]

assigning a flow amount \(f(e)\) to each arc \(e\).

For every arc \(e\in E\), the flow must satisfy:

\[
\boxed{0\leq f(e)\leq c(e).}
\]

The two inequalities mean:

1. \(f(e)\geq0\): flow does not go against the arc direction in the original flow variables.
2. \(f(e)\leq c(e)\): flow does not exceed the arc's capacity.

A flow satisfying all capacity constraints is not yet guaranteed to be a valid network-wide flow. We must also check conservation conditions at intermediate vertices.

### 2.1. Can flow be real or integer?

If the quantity is divisible, such as water or continuous traffic, \(f(e)\) can be a non-negative real number.

If the quantity is indivisible, such as data packets or shipping crates, we usually require integer flow:

\[
f(e)\in\mathbb{Z}_{\geq0}.
\]

If all capacities are integers, the integrality theorem guarantees that an integer-valued maximum flow exists. That does not mean every feasible flow is integral; the general definition still allows non-negative real values not exceeding capacity.

### 2.2. Arcs with capacity 0

If:

\[
c(e)=0,
\]

then the capacity constraint forces:

\[
f(e)=0.
\]

Such an arc may be kept in the model to record a closed connection or a currently unavailable route.

### 2.3. Parallel arcs and opposite arcs

If there are two independent routes from \(u\) to \(v\), they can be represented by two separate arcs:

\[
e_1=(u,v),\qquad e_2=(u,v).
\]

Each arc has its own capacity and flow. They should not be merged if per-route information must be preserved.

If the network allows transfer in both directions, we may have:

\[
e_1=(u,v),\qquad e_2=(v,u).
\]

Two opposite arcs are two distinct flow variables. Flow on \(u\to v\) is not automatically flow on \(v\to u\).

When implementing, each arc should have its own identifier so as not to confuse an original opposite arc with a reverse arc created in an algorithm's residual network.

## 3. Flow conservation condition

At an intermediate vertex, flow is neither created nor destroyed. Total incoming amount must equal total outgoing amount.

For a vertex \(v\ne s,t\), the conservation condition is:

\[
\boxed{
\sum_{(u,v)\in E}f(u,v)
=
\sum_{(v,w)\in E}f(v,w).
}
\]

The left-hand side is the sum of flow on all arcs entering \(v\). The right-hand side is the sum of flow on all arcs leaving \(v\).

We can also write this in terms of net outflow:

\[
\sum_{(v,w)\in E}f(v,w)
-
\sum_{(u,v)\in E}f(u,v)=0.
\]

### 3.1. Example at an intermediate node

Suppose vertex \(a\) receives:

- 3 units from \(s\).
- 2 units from \(b\).

Vertex \(a\) forwards:

- 4 units to \(t\).
- 1 unit to \(b\).

Total inflow is:

\[
3+2=5.
\]

Total outflow is:

\[
4+1=5.
\]

Since total inflow equals total outflow, conservation at \(a\) is satisfied.

If total inflow were 5 yet total outflow were only 4, that assignment would lose 1 unit at the intermediate node and would not be a valid flow.

### 3.2. Conservation at every intermediate vertex

The condition must be checked separately for each intermediate vertex. One node can be balanced while another node gains or loses flow.

For example, a network has two intermediate nodes \(a,b\). Even if the total amount entering the two nodes together equals the total amount leaving them together, it could still happen that:

- \(a\) receives 5, sends 6.
- \(b\) receives 6, sends 5.

The network-wide total still balances, yet both nodes violate conservation. Therefore, one cannot check only the overall sum; each vertex must be checked individually.

### 3.3. Source and sink do not apply conservation like intermediate nodes

The source is where flow enters the network, and the sink is where flow is received. Thus, at these two vertices, inflow and outflow are usually unequal.

- The source typically has positive net outflow.
- The sink typically has positive net inflow.

We measure the flow value by the net outflow at the source, and equivalently by the net inflow at the sink.

## 4. Value of a flow

For a flow \(f\), the **flow value**, denoted \(|f|\) or \(\operatorname{val}(f)\), is the total flow leaving the source minus the total flow entering the source:

\[
\boxed{
|f|=
\sum_{(s,v)\in E}f(s,v)
-
\sum_{(u,s)\in E}f(u,s).
}
\]

This is the net flow sent from the source into the network.

Equivalently, the flow value equals the total flow entering the sink minus the total flow leaving the sink:

\[
\boxed{
|f|=
\sum_{(u,t)\in E}f(u,t)
-
\sum_{(t,v)\in E}f(t,v).
}
\]

### 4.1. Why are the two formulas equal?

Consider the sum of net outflow over all vertices:

\[
\sum_{v\in V}
\left(
\sum_{(v,w)\in E}f(v,w)
-
\sum_{(u,v)\in E}f(u,v)
\right).
\]

Each arc \(u\to v\) appears:

- Once with a plus sign in the outflow sum of \(u\).
- Once with a minus sign in the inflow sum of \(v\).

Hence all arcs cancel out pairwise, and the sum above equals 0.

For intermediate vertices, net outflow equals 0 by the conservation condition. Only the source and sink remain:

\[
\operatorname{net}(s)+\operatorname{net}(t)=0.
\]

It follows that:

\[
\operatorname{net}(s)=-\operatorname{net}(t),
\]

or net outflow at the source equals net inflow at the sink.

### 4.2. Flow value calculation example

If source \(s\) sends a total of 9 units out along arcs and receives no flow, then:

\[
|f|=9-0=9.
\]

If the sink receives 9 units and sends no flow out, we also have:

\[
|f|=9-0=9.
\]

If the model has arcs entering the source or leaving the sink, the net formula must still be used, rather than summing only one side.

### 4.3. Zero flow

An assignment transferring zero units across every arc:

\[
f(e)=0\quad\forall e\in E
\]

always satisfies non-negativity, capacity, and conservation. This is called the **zero flow**.

The zero flow is a valid starting point in many algorithms for finding maximum flow.

## 5. Complete example: checking a flow assignment

Consider a network with the following arcs and capacities:

| Arc | Capacity |
|---|---:|
| \(s\to a\) | 7 |
| \(s\to b\) | 5 |
| \(a\to b\) | 3 |
| \(a\to t\) | 4 |
| \(b\to t\) | 8 |

A proposed flow assignment:

| Arc | Capacity \(c\) | Flow \(f\) | Check |
|---|---:|---:|---|
| \(s\to a\) | 7 | 5 | \(0\leq5\leq7\) |
| \(s\to b\) | 5 | 4 | \(0\leq4\leq5\) |
| \(a\to b\) | 3 | 1 | \(0\leq1\leq3\) |
| \(a\to t\) | 4 | 4 | \(0\leq4\leq4\) |
| \(b\to t\) | 8 | 5 | \(0\leq5\leq8\) |

Every arc satisfies the capacity constraint.

### 5.1. Checking vertex \(a\)

Flow entering \(a\) is 5 from \(s\). Flow leaving consists of 1 to \(b\) and 4 to \(t\):

\[
\operatorname{in}(a)=5,
\qquad
\operatorname{out}(a)=1+4=5.
\]

Conservation at \(a\) is satisfied.

### 5.2. Checking vertex \(b\)

Flow entering \(b\) consists of 4 from \(s\) and 1 from \(a\):

\[
\operatorname{in}(b)=4+1=5.
\]

Flow leaving \(b\) is 5 to \(t\):

\[
\operatorname{out}(b)=5.
\]

Conservation at \(b\) is also satisfied.

### 5.3. Computing flow value

Source \(s\) sends:

\[
5+4=9
\]

units and receives no incoming flow. Therefore:

\[
|f|=9.
\]

Sink \(t\) receives:

\[
4+5=9
\]

units and sends no outgoing flow. The two calculations match.

Thus the assignment above is a **feasible flow of value 9**.

Note: a feasible flow is not necessarily a maximum-value flow. To conclude optimality, one must prove no valid assignment with a strictly larger value exists.

## 6. Checking an invalid assignment

Consider the same network as before, but change the flow on arc \(a\to b\) from 1 to 4.

The capacity of this arc is 3, so:

\[
f(a,b)=4>3=c(a,b).
\]

The assignment violates the capacity limit. Even if other arcs could be adjusted to balance at \(a,b\), the assignment remains invalid.

Another example: keep all flows as in the original assignment except change \(f(b,t)=4\). Then:

\[
\operatorname{in}(b)=5,\qquad
\operatorname{out}(b)=4.
\]

Vertex \(b\) is unbalanced by 1 unit. The assignment violates flow conservation, even though each arc remains within its capacity limit.

These two examples show that both groups of conditions must be checked:

- Constraints on each individual arc.
- Conservation conditions at each intermediate vertex.

## 7. Cuts and upper bounds on flow value

A **cut** of a network is a partition of the vertex set into two disjoint parts \(S\) and \(T\), such that:

\[
S\cup T=V,\qquad S\cap T=\varnothing,
\]

and:

\[
s\in S,\qquad t\in T.
\]

The cut capacity is the sum of capacities of arcs going from the source side \(S\) to the sink side \(T\):

\[
\boxed{
c(S,T)=
\sum_{\substack{(u,v)\in E\\u\in S,\ v\in T}}c(u,v).
}
\]

Only arcs going from \(S\) to \(T\) are added into the cut capacity. Arcs going backward from \(T\) to \(S\) do not belong to this capacity sum.

### 7.1. Flow value does not exceed cut capacity

For every feasible flow \(f\) and every cut \((S,T)\):

\[
\boxed{|f|\leq c(S,T).}
\]

To see this, sum the net outflow of all vertices in \(S\). Arcs with both endpoints in \(S\) cancel out: counted once as outgoing, once as incoming.

Since \(s\in S\), \(t\notin S\), and every other vertex in \(S\) is an intermediate vertex with net outflow 0, the remaining sum equals \(|f|\). Thus:

\[
|f|=
\sum_{\substack{u\in S\\v\in T}}f(u,v)
-
\sum_{\substack{u\in T\\v\in S}}f(u,v).
\]

Flows are non-negative, so:

\[
|f|
\leq
\sum_{\substack{u\in S\\v\in T}}f(u,v).
\]

By the capacity constraint:

\[
\sum_{\substack{u\in S\\v\in T}}f(u,v)
\leq
\sum_{\substack{u\in S\\v\in T}}c(u,v)
=c(S,T).
\]

Hence \(|f|\leq c(S,T)\).

### 7.2. Example using a cut to bound flow

In the example network, choose:

\[
S=\{s\},\qquad T=\{a,b,t\}.
\]

The arcs going from \(S\) to \(T\) are \(s\to a\) and \(s\to b\), with total capacity:

\[
c(S,T)=7+5=12.
\]

Therefore every flow from \(s\) to \(t\) has value at most 12:

\[
|f|\leq12.
\]

We already found a feasible flow of value 9. That tells us the maximum value lies between 9 and 12, though it does not yet pinpoint the exact maximum value.

### 7.3. Connection to maximum flow and minimum cut

The **maximum flow** problem finds a feasible flow of maximum value. The **minimum cut** problem finds a cut of minimum capacity.

The max-flow min-cut theorem states that in a finite flow network with non-negative capacities, the maximum flow value equals the minimum cut capacity.

In this lesson, we have only used the upper-bound corollary \(|f|\leq c(S,T)\). To prove the two values are equal and build algorithms to find maximum flow, one needs to study residual networks, augmenting paths, and flow algorithms further.

## 8. Residual network and flow adjustment capability

When an arc has not used all its capacity, we can increase flow in the direction of that arc. When an arc is carrying positive flow, we can decrease the sent flow to adjust the plan.

For arc \(u\to v\), the forward residual capacity is:

\[
\boxed{c_f(u,v)=c(u,v)-f(u,v).}
\]

This amount tells how much more flow can be sent on the arc without exceeding capacity.

The reverse direction can adjust at most the current flow amount:

\[
\boxed{c_f(v,u)=f(u,v).}
\]

The backward residual arc allows canceling or rerouting part of the flow already sent across the original arc. It does not mean the original network has a physical reverse arc; it is a mathematical tool for adjusting the assignment.

### 8.1. Example

If arc \(u\to v\) has capacity 10 and currently carries flow 6, then:

- Forward residual capacity is \(10-6=4\).
- Backward residual capacity is \(6\).

We can increase the original flow by at most 4 units or decrease the original flow by at most 6 units via the corresponding adjustment operation.

### 8.2. Augmenting paths

A path from source to sink in the residual network along which every residual arc has positive capacity is called an **augmenting path**.

Flow along this path can be increased by an amount equal to the smallest residual capacity among the arcs of the path:

\[
\Delta=\min_{e\in P}c_f(e).
\]

The value \(\Delta\) is the bottleneck of the augmenting path. The adjustment must increase flow on forward residual arcs and decrease flow on backward residual arcs so that:

- Flow remains non-negative.
- Original capacities are not exceeded.
- Flow conservation holds at intermediate vertices.
- Flow value from source to sink increases by \(\Delta\).

This is the foundation of maximum flow algorithms. Note that when the original network has parallel arcs or opposite arcs, residual arcs must be tied to the exact original arc to avoid misupdating.

## 9. Systematic procedure for checking a flow

When given a network and a flow table, one can check in the following order:

1. **Check structure.** Identify vertex set, arc set, source, and sink.
2. **Check capacities.** For each arc \(e\), confirm \(0\leq f(e)\leq c(e)\).
3. **Compute inflow and outflow.** For each vertex, separately sum incoming and outgoing arcs.
4. **Check conservation.** Every intermediate vertex must have total inflow equal to total outflow.
5. **Compute flow value.** Take net outflow at the source.
6. **Cross-check at sink.** Take net inflow at the sink; the result must equal the value at the source.
7. **Check cut bounds if available.** Flow value cannot exceed the capacity of any cut.
8. **State conclusion clearly.** Distinguish a feasible flow, a flow of a specific value, and a maximum flow.

### 9.1. Per-vertex verification table

A verification table may take the form:

| Vertex | Total inflow | Total outflow | Conclusion |
|---|---:|---:|---|
| Source \(s\) | 0 | 9 | Net value 9 |
| Intermediate \(a\) | 5 | 5 | Conserved |
| Intermediate \(b\) | 5 | 5 | Conserved |
| Sink \(t\) | 9 | 0 | Net value 9 |

This table makes it immediately visible which node violates conservation and avoids misadding flows across arcs.

### 9.2. Pseudocode to validate a flow

~~~text
validateFlow(vertices, arcs, capacity, flow, source, sink):
    for each arc e:
        if flow[e] < 0 or flow[e] > capacity[e]:
            return INVALID_CAPACITY

    for each vertex v:
        incoming = sum(flow[e] for e entering v)
        outgoing = sum(flow[e] for e leaving v)

        if v != source and v != sink:
            if incoming != outgoing:
                return INVALID_CONSERVATION(v)

    valueAtSource =
        sum(flow[e] for e leaving source)
        - sum(flow[e] for e entering source)

    valueAtSink =
        sum(flow[e] for e entering sink)
        - sum(flow[e] for e leaving sink)

    if valueAtSource != valueAtSink:
        return INVALID_VALUE

    return VALID(valueAtSource)
~~~

In floating-point implementations, exact equality comparisons may be unsafe due to floating-point rounding errors. An allowable tolerance \(\varepsilon\) can be used, checking:

\[
|\operatorname{in}(v)-\operatorname{out}(v)|\leq\varepsilon.
\]

If capacities and flows are integers, exact integer comparison is usually more appropriate.

## 10. Modeling real-world problems

### 10.1. Goods distribution

- Vertices: warehouses, transfer hubs, and stores.
- Arcs: directed shipping routes.
- Capacity: maximum number of crates shippable in one day.
- Source: shipping warehouse.
- Sink: receiving point or consumption hub.

Conservation at a transfer hub means total crates received equals total crates shipped out, assuming no inventory buildup or loss. If inventory changes exist, the model must be extended with inventory change variables or auxiliary sources/sinks.

### 10.2. Data transmission

- Vertices: servers or routers.
- Arcs: directed data links.
- Capacity: link bandwidth.
- Flow: current data transmission rate.
- Source and sink: sender and receiver.

The conservation condition describes the case where no data is generated or consumed at intermediate nodes. If routers have buffers, a static model assumes buffer levels remain unchanged over the measurement interval.

### 10.3. Pipeline networks

- Vertices: junctions or pumping stations.
- Arcs: directed pipe segments.
- Capacity: maximum flow rate.
- Flow: actual flow rate.

If there is no leakage or accumulation at junctions, total inflow equals total outflow. For incompressible fluids in steady state, this directly expresses conservation of mass.

### 10.4. Task assignment

An assignment problem can be converted into a flow network:

- Source connects to nodes representing personnel or processing machines.
- These nodes connect to eligible tasks.
- Task nodes connect to the sink.
- Capacities represent task counts or resource limits.

By adjusting capacities, the model can express that each person receives at most one task, each task is assigned to at most one person, or more general limits.

### 10.5. When conservation does not apply

Not every node must conserve flow in every application. A node may:

- Generate additional data.
- Consume goods.
- Store items causing inventory to grow.
- Lose material.
- Convert units or materials.

In such cases, generation, consumption, or inventory changes must be modeled explicitly. Pure conservation must not be forced onto a system that has generation or consumption at intermediate nodes.

## 11. Assumptions to specify beforehand

Basic flow networks typically use the assumptions:

- Finite network.
- Non-negative capacities.
- Non-negative flow not exceeding capacity.
- Flow is conserved at all vertices other than source and sink.
- Source and sink are two distinct vertices.
- Quantities are measured in the same unit and over the same time interval.

Some problems require extensions:

- **Lower capacities:** each arc must carry at least a minimum amount.
- **Arc costs:** each unit of flow incurs a cost.
- **Multiple sources or sinks:** a super-source and super-sink can be added.
- **Multiple commodities or data types:** multiple flow variables or coupled networks are needed.
- **Flows over time:** capacities and states vary by time step.
- **Nodes with supply or demand:** conservation is replaced by balance equations with node supplies/demands.

When assumptions change, the mathematical model must be rewritten to accurately reflect the new conditions.

## 12. Common mistakes

**Confusing capacity with flow.** Capacity is the limit, while flow is the actual amount currently transferred. The two quantities are equal only when the arc is fully utilized.

**Forgetting arc direction.** Arc \(u\to v\) does not imply arc \(v\to u\). If both directions are allowed, they must be represented and checked separately.

**Checking only capacities and forgetting conservation.** Every arc can be within bounds while an intermediate node still has excess or deficit flow.

**Checking only the global network sum.** Imbalances at multiple nodes can cancel out when summed together. Each intermediate vertex must be checked individually.

**Requiring source and sink to conserve flow like intermediate nodes.** Source and sink are allowed to have net outflow or net inflow; that is precisely the flow value.

**Computing flow value by summing outflow without subtracting inflow at the source.** The general formula is net outflow. Similarly, at the sink, net inflow must be computed.

**Counting parallel arcs as one arc.** If routes are independent, each arc and its own capacity must be preserved.

**Confusing backward residual arcs with physical arcs.** Backward residual arcs allow adjusting sent flow; they are not necessarily physical transfer routes in the original network.

**Concluding a feasible flow is maximum.** A feasible flow only satisfies constraints. Concluding optimality requires proving it cannot be increased further, for instance using a cut whose capacity equals the flow value.

**Using conservation when inventory or loss exists.** If an intermediate node stores, consumes, or generates quantity, the balance equation must include corresponding terms.

**Ignoring measurement units.** Flow rates in liters per minute cannot be added to flow rates in cubic meters per hour without conversion.

**Comparing floating-point numbers with exact equality.** In programs, floating-point rounding errors can cause a mathematically balanced flow to be judged invalid. Integers or an appropriate tolerance should be used.

## 13. Self-check exercises

**Exercise 1 — Model identification.** A system has a shipping warehouse, two transfer stations, and a receiving store. Identify the source, sink, intermediate vertices, arcs, and meaning of capacity.

**Exercise 2 — Capacity check.** An arc has capacity 12. Are the following flow values valid on that arc: 0, 7, 12, 13, and -1?

**Exercise 3 — Node conservation.** A node receives 4 units from the first arc and 7 units from the second arc. The node sends 6 units through the third arc. If there is no generation or consumption at the node, how many more units must be sent via outgoing arcs for conservation?

**Exercise 4 — Flow value calculation.** The source sends out 15 units and receives 3 units. Compute the flow value.

**Exercise 5 — Sink verification.** The sink receives 14 units and sends out 2 units. What is the corresponding flow value?

**Exercise 6 — Assignment verification.** An intermediate node receives 8 units via an incoming arc of capacity 7 and sends 8 units via an outgoing arc of capacity 10. Is the assignment valid? Explain.

**Exercise 7 — Global balance is insufficient.** Two intermediate nodes \(a,b\) have inflow/outflow given by \(a:(5,6)\) and \(b:(6,5)\). Why does the network still violate conservation even though total inflow equals total outflow across the two nodes?

**Exercise 8 — Cut.** A cut has arcs going from the source side to the sink side with capacities 4, 7, and 2. What is the maximum possible flow value according to this cut's bound?

**Exercise 9 — Parallel arcs.** Two independent arcs both go from \(u\) to \(v\), with capacities 3 and 5. If their flows are 2 and 4 respectively, what is the total amount passing between the pair of vertices? Why must the two arcs be stored separately?

**Exercise 10 — Residual network.** An arc has capacity 9 and currently carries flow 6. Compute the forward residual capacity and backward residual capacity.

**Exercise 11 — Finding the error.** An assignment has every arc satisfying \(0\leq f(e)\leq c(e)\), yet an intermediate node receives 7 and sends 5. Is the assignment a feasible flow? What needs to be changed?

**Exercise 12 — Model assumption.** A transfer station retains 2 units of goods in inventory over the considered period. Write the relation between inflow, outflow, and inventory increase at the station.

**Suggested answers:**

1. The shipping warehouse is the source, the store is the sink, the two stations are intermediate vertices; arcs represent shipping routes and capacity is the maximum number of crates transferable along a route in the specified time period.
2. Values 0, 7, 12 are valid; 13 exceeds capacity and -1 violates non-negativity.
3. Total inflow is \(4+7=11\). If currently sending 6, 5 more units must be sent so total outflow reaches 11.
4. Flow value is \(15-3=12\).
5. Flow value is \(14-2=12\).
6. Invalid if the incoming arc only has capacity 7 yet carries flow 8. Capacities must be checked per arc, not just node totals.
7. Node \(a\) has a surplus of 1 unit and node \(b\) has a deficit of 1 unit. The discrepancies cancel in the aggregate sum yet each node still violates its individual condition.
8. Upper bound is \(4+7+2=13\).
9. Total flow is \(2+4=6\). They must be stored separately to preserve each route's capacity, identity, and adjustability.
10. Forward residual \(=9-6=3\); backward residual \(=6\).
11. No. The intermediate node loses 2 units. Total outflow must be increased by 2, or other incoming/outgoing arcs adjusted so total inflow equals total outflow while still satisfying capacities.
12. If inventory increases by 2 units, inflow equals outflow plus 2: \(\operatorname{in}(v)-\operatorname{out}(v)=2\).

## 14. Learning conclusion

A flow network is a directed graph with capacities on each arc, together with a source and a sink. A valid flow assignment must satisfy two groups of constraints: flow on each arc is non-negative and does not exceed capacity; at every intermediate vertex, total inflow must equal total outflow.

The flow value is the net outflow at the source and also the net inflow at the sink. A cut provides an upper bound on flow value because every unit of flow from source to sink must cross the separating boundary. The residual network describes the ability to increase or adjust flow, serving as the foundation for studying maximum flow algorithms.

When modeling a system, clearly specify transfer direction, measurement units, capacities, source, sink, and any nodes that can store or generate/consume the quantity. Checking each arc and each intermediate node distinguishes an assignment that merely looks plausible from a flow that genuinely satisfies the mathematical conditions.
