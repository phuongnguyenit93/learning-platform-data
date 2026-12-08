# The Ski Rental Problem

**The ski rental problem** is a classic example of **online algorithms**: the decision-maker must act while future data is still unknown. On each day a service is still used, you can either **rent** for that day at price R, or **buy** once at price B and never pay rent again. You **do not know in advance how many days D you will end up using it**. The question is not merely choosing the cheapest option if D were known, but designing a day-by-day decision policy whose cost is not too far from someone allowed to know D from the start.

The lesson **"The Ski Rental Problem"** belongs to the **Online and Streaming** group of Computer Science Algorithms. It is one of the easiest models for learning **competitive analysis**: comparing online algorithm cost with **offline OPT**, distinguishing decisions made with current information from looking ahead into the future, constructing a **2-competitive** policy, proving the ratio bound, and understanding the role of randomized strategies.

In this lesson, the main algorithm is **rent for k−1 days and buy on day k**, where k=ceil(B/R). This is a simple deterministic strategy guaranteed to cost **less than 2 times OPT** whenever D≥1. The lesson also clarifies that k=ceil(B/R) is a choice with a simple 2-competitive proof, **not always the optimal threshold for competitive ratio in the discrete-day model when B/R is non-integer**. The Java 17+ section includes a day-by-day simulator and an independent offline oracle; it has passed **11,808 exhaustive cases**, **2,500 seeded cases**, and huge-integer checks with `BigInteger`.

## 1. Cost Model Formulation

Quantities:

~~~text
R = daily rental price, R > 0.
B = one-time purchase price, B > 0.
D = total number of days actually used, D >= 0.
~~~

Each day is numbered 1,2,3,... and occurs only if the user still needs the equipment/service on that day.

At the **start of a usage day**, if not yet purchased, the online algorithm has two choices:

- **RENT:** pay R for the current day; on the next day, if still needed, decide again.
- **BUY:** pay B once **at the start of the current day**, use it that day and on all future days **with no further rental fee**.

Once purchased, the action on subsequent days is simply **OWN**, paying nothing more. There is no resale value, holding cost, interest, depreciation, discount, or refund in the base model.

Key point: **D is known only after the process finishes**, and must not be used in any single day's decision. Prices R and B are known upfront and remain constant throughout.

## 2. How Does Online Differ from Offline?

**Online:** on the morning of day t, we know days 1..t−1 have passed and know day t has demand. We do not yet know whether day t+1 will occur. The buy/rent decision must be made **without inspecting future D**.

**Offline:** knows D exactly from the beginning, so it picks the cheapest option for the entire usage sequence.

Example R=1, B=5:

~~~text
If D=2 is known:
    rent 2 days, cost 2.

If D=100 is known:
    buy on day 1, cost 5.
~~~

The online decision-maker **cannot** know from day 1 which scenario is about to happen. Therefore, an algorithm is evaluated by its **maximum penalty relative to OPT**, not by expecting it to always act as if it knew the future.

## 3. Offline Optimal Solution

For D days, offline has two useful types of plans:

1. **Rent all D days:** cost D·R.
2. **Buy immediately on day 1:** cost B.

A plan that buys on day t>1 after renting t−1 days costs (t−1)R+B, which cannot be cheaper than buying on day 1 since R>0. Hence when D is known, there is no economic reason to **rent first and buy later**, unless additional information/constraints outside the model exist.

Thus the exact formula is:

~~~text
OPT(D) = min(D*R, B) when D>=1.

OPT(0) = 0.
~~~

When D=0, there are no usage days, so neither offline nor online pays anything. In this case, do not compute the ratio 0/0; report the ratio separately as undefined or use cost inequalities.

Example R=3, B=10:

~~~text
D=1: OPT=min(3,10)=3.
D=2: OPT=min(6,10)=6.
D=3: OPT=min(9,10)=9.
D=4: OPT=min(12,10)=10.
D=5: OPT=min(15,10)=10.
~~~

From day 4 onward, offline chooses to buy right from the start for price 10.

## 4. Why Can Always Renting or Always Buying Both Be Bad?

An **always-rent** policy, though economical for small D, incurs:

~~~text
C_online(D)=D*R.
OPT(D)=B for sufficiently large D.
C_online/OPT = D*R/B.
~~~

As D grows unboundedly, the ratio grows unboundedly. Therefore **renting forever has no constant competitive ratio** in ski rental with finite B.

A **buy-on-day-1** policy costs B for all D≥1. If B is very large compared to R yet usage stops after just one day, offline pays only R:

~~~text
C_online/OPT = B/R.
~~~

If B/R is huge, buying immediately is a bad online choice for a short trip.

A policy with a good guarantee must **rent for a bounded period to avoid buying too early**, then **buy before rental costs grow too large relative to the purchase price**.

## 5. Cost-Balancing Rule: Choosing Purchase Day k

A simple, memorable standard policy:

~~~text
k = ceil(B/R).

Day t < k: RENT.
Day t = k: BUY if day k actually occurs.
Day t > k: OWN (already bought on day k).
~~~

That is, **rent for the first k−1 days**, then buy at the start of day k if demand still exists.

`ceil(B/R)` means **rounding up to an integer**, not rounding down by floating-point truncation. In Java with positive `long`s, this can be computed safely as:

~~~java
long k = B / R + (B % R == 0 ? 0 : 1);
~~~

Do not use `(B+R−1)/R` when B and R may be near `Long.MAX_VALUE`, because adding B+R−1 can overflow before dividing.

If B≤R then k=1, meaning **buy immediately on the first usage day**. When the purchase price is no higher than one day of rent, this is also offline optimal for all D≥1.

## 6. The Policy Never Looks Ahead at D

A common bug when coding ski rental is writing:

~~~text
if (D*R < B) rent else buy
~~~

Computing using **D** is an offline solution, not an online algorithm. That is looking ahead into the future.

The correct decision function in this lesson:

~~~text
actionForDay(contract, currentDay):
    k = ceil(B/R).
    if currentDay < k: RENT.
    if currentDay == k: BUY.
    otherwise: OWN.
~~~

This function **does not accept D** and cannot know whether demand continues after the current day. The actual final day D is passed only to **`evaluate`** to **assess cost** after the real outcome is known, never into decision logic.

If there are no usage days (D=0), the policy is never called for day 1 and incurs zero cost. This is the difference between **planning to buy if demand reaches day k** and **paying the purchase price upfront**.

## 7. Online Cost Formula in Terms of D

With k=ceil(B/R):

**Case 1: D<k.** The buy day never arrives. The algorithm rents for all D days:

~~~text
ONLINE(D) = D*R.
~~~

**Case 2: D≥k.** The algorithm rents for k−1 days and buys at the start of day k:

~~~text
ONLINE(D) = (k−1)*R + B.
~~~

The two cases align with the convention of buying **before using day k**. Do not charge both rent on day k and purchase on day k when the model allows buying right at the start of the day.

Summary:

~~~text
ONLINE(D) =
    D*R                  if 0 <= D < k.
    (k−1)*R + B          if D >= k.

OPT(D) =
    0                    if D=0.
    min(D*R, B)          if D>=1.
~~~

Online cost after day k **never increases further**, since the item is owned. For extremely large D, many usage days incur no new rental charges.

## 8. Proof of the 2-Competitive Guarantee

Set k=ceil(B/R). By definition of ceiling:

~~~text
(k−1)*R < B <= k*R.
~~~

**If D<k:** since D≤k−1, we have D·R≤(k−1)R<B. Offline also rents, so:

~~~text
ONLINE(D)=D*R=OPT(D).
~~~

The ratio is 1 for D≥1.

**If D≥k:** we have D·R≥kR≥B, so OPT(D)=B. Online cost:

~~~text
ONLINE(D) = (k−1)*R + B
          < B+B
          = 2*OPT(D).
~~~

Hence for all D≥1:

~~~text
OPT(D) <= ONLINE(D) < 2*OPT(D).
~~~

This is a **worst-case deterministic guarantee**, requiring no probability, independent of D's value or whether an adversary stops right before or right after a specific day.

At D=0, both costs are 0; the statement **ONLINE(0)≤2 OPT(0)** still holds, though the competitive ratio is not taken due to division by 0.

## 9. What Does Competitive Ratio Mean?

An online algorithm is called **c-competitive** if over all valid input sequences (characterized here by D):

~~~text
ONLINE(D) <= c*OPT(D) + alpha.
~~~

Here `alpha` is an additive constant independent of input length in the general definition. For the policy here, c=2 and **alpha=0**, i.e., a purely multiplicative guarantee.

For inputs with OPT>0, the ratio of a single instance is:

~~~text
ratio(D) = ONLINE(D)/OPT(D).
~~~

The worst-case competitive ratio is an **upper bound on ratio(D) as D varies**. It is not the average ratio over a random dataset, nor an absolute difference of 2 currency units.

Difference from offline approximation algorithms: online does not know the future sequence when deciding, whereas an offline approximation algorithm knows the entire input but may settle for near-optimality due to computational limits.

## 10. Example R=1, B=5

With rent 1 per day and purchase price 5:

~~~text
k = ceil(5/1) = 5.
Rent days 1,2,3,4.
If still used on day 5, buy at the start of day 5.
~~~

Cost table:

| D | Actual decisions | ONLINE(D) | OPT(D) | Ratio |
| ---: | --- | ---: | ---: | ---: |
| 0 | Not used | 0 | 0 | Undefined |
| 1 | Rent 1 day | 1 | 1 | 1 |
| 3 | Rent 3 days | 3 | 3 | 1 |
| 4 | Rent 4 days | 4 | 4 | 1 |
| 5 | Rent 4 days then buy | 9 | 5 | 1.8 |
| 6 | Rent 4 days then buy | 9 | 5 | 1.8 |
| 100 | Rent 4 days then buy | 9 | 5 | 1.8 |

The D=5 case illustrates online risk: just after paying four days of rent, it must pay the full purchase price. Yet the ratio is only 9/5=1.8, below 2.

`actionForDay` in Java prints specifically:

~~~text
Day 4 -> RENT.
Day 5 -> BUY.
Day 6 -> OWN.
~~~

If the trip stops at day 4, the BUY action on day 5 **is never executed**. The ratio at D=4 stays 1.

## 11. Example R=3, B=10: Non-Integer B/R

Rent R=3, purchase price B=10:

~~~text
B/R = 10/3 ≈ 3.333...
k = ceil(10/3) = 4.
~~~

The baseline policy rents days 1,2,3; if day 4 occurs, it buys.

~~~text
D=3:
    ONLINE = 3*3 = 9.
    OPT = min(9,10) = 9.
    ratio = 1.

D=4:
    ONLINE = 3*3+10 = 19.
    OPT = min(12,10) = 10.
    ratio = 1.9.
~~~

The ratio 1.9 is still below 2, though close to the upper bound. This example shows why the purchase day must be rounded **deliberately**, rather than blindly applying optimal formulas derived only for cases where R divides B.

Important: the k=ceil(B/R) policy is **sufficient** to prove 2-competitiveness, yet not always the policy **optimizing the worst-case ratio** in the integer-day model; this issue is separated out in the next section.

## 12. Optimal Threshold in the Discrete-Day Model

Consider the entire family of deterministic policies **rent before day t, buy on day t if still used**, for a positive integer t.

If D<t, cost equals D·R. If D≥t, cost equals (t−1)R+B. When B>R, the worst-case ratio of policy t is attained at D=t and equals:

~~~text
W(t) = [B+(t−1)R] / min(tR, B).
~~~

Reason: before t, the rent/OPT ratio is non-decreasing as D increases; from t onward, online cost is fixed while OPT is non-decreasing, so the maximum ratio occurs right at the purchase time.

Let q=floor(B/R), k=ceil(B/R). When B/R is non-integer and B>R:

- For t≤q, denominator is tR; `W(t)=1+(B−R)/(tR)`, **decreasing as t increases**.
- For t≥k, denominator is B; `W(t)=1+(t−1)R/B`, **increasing as t increases**.

Thus, to find the **optimal threshold among fixed-day-buy policies**, one only needs to compare **t=q and t=k** (when q≥1). When B/R is an integer, q=k is the natural candidate; when B≤R, buying on day 1 is optimal.

Example R=3, B=10:

~~~text
q=3, k=4.

Buy on day 3:
    D=3: ONLINE=2*3+10=16, OPT=9.
    W(3)=16/9≈1.7778.

Buy on day 4:
    D=4: ONLINE=3*3+10=19, OPT=10.
    W(4)=19/10=1.9.
~~~

Here **day 3 has a better worst-case ratio**, even though the lesson's baseline strategy picks day 4 for a very simple direct 2-competitive proof. Never claim k=ceil(B/R) is the optimal deterministic strategy for all R, B.

## 13. When B≤R: Buying Immediately Is Optimal

If purchase price B is at most **one day of rent R**, renting on the first day already brings no advantage over buying:

~~~text
B <= R.
k=ceil(B/R)=1.
~~~

If D≥1, online buys immediately on day 1 for B; offline also pays min(DR,B)=B. Hence the ratio equals 1 for all D≥1.

Example:

~~~text
R=4, B=3, D=7.

ONLINE=3.
OPT=min(7*4,3)=3.
ratio=1.
~~~

If D=0, there is no day 1, so it **does not buy** and costs 0. Buying before knowing whether at least one usage day exists is a different model that requires restating.

## 14. Is the Bound of 2 Tight?

With R=1 and integer B=k≥1, the policy buys at the start of day k after k−1 rental days. If horizon D=k, we have:

~~~text
ONLINE(k) = (k−1)+k = 2k−1.
OPT(k)=k.

ratio(k)=(2k−1)/k=2−1/k.
~~~

As k increases, the ratio approaches 2 from below. Therefore **no uniform bound strictly smaller than 2 can be proved** for **the specific strategy k=ceil(B/R)** across all B/R.

Note this is a **statement about a specific strategy**, not automatically a lower bound of 2 for all randomized policies in all models. Randomized algorithms and different adversary knowledge levels can achieve different guarantees.

## 15. An Adversary Stopping Right Before or After the Buy Day

We can picture an **adversary** choosing horizon D to put online at a disadvantage. For a purchase-day threshold k, two opposing cases arise:

~~~text
D=k−1:
    Online only rents (k−1) days.
    If k=ceil(B/R), cost equals OPT.

D=k:
    Online rented k−1 days and bought.
    Offline knew D so could buy on day 1.
~~~

If the algorithm buys too early, the adversary stops right after the purchase day to waste the purchase cost. If the algorithm buys too late, the adversary extends the horizon to pile up rental fees.

**Competitive analysis** does not require knowing D upfront; it examines **every possible D** and proves that regardless of which case the adversary picks, online cost remains within the stated bound.

If daily changing promotions are added, or the adversary may alter prices daily, the proof based on fixed R, B no longer applies directly.

## 16. Randomized Ski Rental: Idea for Lowering the Expected Ratio

A deterministic policy has a predictable buy time, so an adversary can pick the worst horizon right around that moment. **Randomizing the buy time** keeps the adversary from knowing the exact moment of purchase, provided the horizon is chosen **without observing the algorithm's random outcome**.

In the **continuous-time** model, with rental rate R per unit time and purchase price B, a classic strategy achieves an **expected competitive ratio of e/(e−1)≈1.582** against an oblivious adversary (choosing the horizon without seeing internal randomness).

Set x=R·t/B, i.e., normalized rental time so buying at t=B/R corresponds to x=1. Draw a random buy time X in [0,B/R] with cumulative distribution function:

~~~text
F_X(t) = (exp(R*t/B)−1)/(e−1),
         0 <= t <= B/R.
~~~

Density:

~~~text
f_X(t) = (R/B)*exp(R*t/B)/(e−1).
~~~

The action is to rent until time X and buy at X if demand remains. If the horizon is shorter than X, never buy. This is a policy **of the continuous model**, not the lesson's main Java code.

Do not claim without proof that rounding X to an integer day preserves the e/(e−1) bound. The optimal distribution for the discrete-day model with arbitrary R, B must be analyzed separately.

## 17. Proof Sketch of the Continuous Randomized Ratio

Let D be the actual usage duration, with rental cost R per unit time and purchase price B.

If D≤B/R:

~~~text
E[ONLINE(D)] =
    integral_0^D (R*t+B)*f_X(t) dt
    + (R*D)*(1−F_X(D)).
~~~

Substituting the density and distribution above:

~~~text
integral_0^D (R*t+B)*f_X(t) dt
    = R*D*exp(R*D/B)/(e−1).

(R*D)*(1−F_X(D))
    = R*D*(e−exp(R*D/B))/(e−1).
~~~

Adding both terms:

~~~text
E[ONLINE(D)] = (e/(e−1))*R*D.
OPT(D) = R*D if D<=B/R.
~~~

If D≥B/R, purchase always occurs at or before B/R:

~~~text
E[ONLINE(D)] = E[R*X+B]
             = (e/(e−1))*B.

OPT(D)=B.
~~~

Hence for all D>0, the expected ratio is e/(e−1) in the continuous model stated. **Crucial assumption:** the adversary must not observe the random purchase time and choose D depending directly on that random draw; if the adversary has such adaptive power, the evaluation changes.

## 18. Differences Between the Probabilistic Strategy and the Java Strategy

The Java lesson deliberately implements an **easily verifiable deterministic algorithm**:

~~~text
k = ceil(B/R).
actionForDay(day) ∈ {RENT, BUY, OWN}.
~~~

It guarantees **ONLINE(D)<2 OPT(D)** for D>0 and equality at 0 when D=0, needing no seed.

The randomized section above is **extension material**: picking a random buy time in a continuous model and proving an expectation bound. Do not confuse:

- The Java policy's deterministic bound with the random policy's expected bound.
- Continuous time with integer days.
- Expected competitive ratio with every single run having ratio at most e/(e−1).
- An oblivious adversary with an adversary that sees the algorithm's randomness.
- Randomness generating **test data** with randomness choosing **algorithm actions**; the Java code here uses random only for test cases.

## 19. Extensions: Rent/Buy in Real-World Scenarios

Ski rental is an abstraction for many situations:

- Renting servers by the hour vs. buying a physical machine.
- Renting equipment daily vs. buying equipment for long-term use.
- Paying per access vs. buying a lifetime license.
- Using a daily service pass vs. buying a monthly pass.
- Flexible operating expenses vs. fixed capital investment.

Real situations may include variants beyond the model:

1. **Time-varying rental prices:** R is no longer constant; the B/R threshold must be replaced by another policy based on cumulative rent paid and available information.
2. **Purchase price rising/falling over time:** buying on day k costs B_k, so the fixed-B proof no longer holds.
3. **Maintenance costs after purchase:** offline optimum is no longer simply min(DR,B).
4. **Resale value:** net ownership cost differs from B.
5. **Discounts, coupons, refunds:** discount timing and eligibility affect decisions.
6. **Uncertainty about whether today has demand:** if buying before confirming a demand day, D=0 could incur cost; the model must be restated.

Before applying a strategy, verify the **cost and information model**. The simplicity of ski rental lies in having **two actions, fixed prices, and an unknown horizon**.

## 20. Overflow and Exact Ratio Computation

If R, B, and D are large `long` integers, the product D·R can exceed **Long.MAX_VALUE**, even though each operand fits in `long`.

Example:

~~~text
R=1.
B=Long.MAX_VALUE.
D=Long.MAX_VALUE.

k=B.
ONLINE=(B−1)*1+B
      =2*Long.MAX_VALUE−1.
~~~

This ONLINE value **cannot fit in `long`**, even though k and D can. The Java code uses:

~~~java
BigInteger online = BigInteger.valueOf(rentedDays)
        .multiply(BigInteger.valueOf(rentPerDay));
if (purchased) {
    online = online.add(BigInteger.valueOf(buyPrice));
}
~~~

Similarly, OPT is computed with `BigInteger` to avoid overflowing before taking `min`. Purchase day k is computed via **integer division and remainder** rather than `Math.ceil` on `double`, because `double` cannot represent large 64-bit integers exactly.

To verify the 2-competitive guarantee, the code compares two integers:

~~~text
ONLINE < 2*OPT when D>0.
~~~

No floating-point division is needed. Only when **displaying the ratio** does it use `BigDecimal` to 4 decimal places; if OPT=0 it prints **n/a** to avoid dividing by zero.

## 21. Why Choose BigInteger in the Java Example?

The Java lab targets both **mathematical correctness** and **numeric safety**:

- Usage days are nonnegative `long`.
- R, B are positive `long`.
- k=ceil(B/R) is computed using `long` division and remainder.
- Rented days when buying is k−1, never negative.
- Online and offline costs are **`BigInteger`**, since total cost can exceed `long`.
- Avoids running a day-by-day simulation loop for huge D; uses the closed-form cost formula instead.
- For small D, an **independent day-by-day simulation** cross-checks the closed-form formula.
- Verifies results using integer inequalities rather than rounded `double` ratios.

If an exam guarantees R, B, D≤10^6, `long` usually suffices for all additions/multiplications in this model. Using `BigInteger` in the demo is a defensive choice for **the entire positive `long` domain** and avoids depending on unstated input bounds.

## 22. Java 17+: Standalone Program

Save the code below as **SkiRentalOnlineLesson.java**. The program includes:

- `Contract(rentPerDay,buyPrice)` validating positive prices.
- `Action` with three states RENT, BUY, OWN.
- `purchaseDay(c)` computing k=ceil(B/R) without addition overflow.
- `actionForDay(c,day)` deciding **without receiving future D**.
- `evaluate(c,days)` summarizing after the horizon is known via the closed-form formula, returning an `Outcome` containing purchase day, rented days, purchase status, online cost, and offline cost.
- `exhaustiveOffline`: oracle enumerating every possible purchase day **plus the never-buy plan** for small horizons.
- `simulateOnline`: simulates day by day using the policy's action, independent of the closed-form formula.
- `check`: compares both oracles and verifies the 2-competitive inequality using **`BigInteger`**.
- `verify`: exhaustively tests small prices/horizons, seeded random tests, extreme inputs, and invalid inputs.
- `description`: prints the ratio in decimal with `RoundingMode.HALF_UP` without dividing by zero.

The code implements **the baseline k=ceil(B/R) policy**, not the continuous randomized distribution from earlier theoretical sections. Each online decision depends only on contract prices and current day index, **never on D**.

~~~java
import java.math.*;
import java.util.*;

public final class SkiRentalOnlineLesson {
    private SkiRentalOnlineLesson() {}

    public record Contract(long rentPerDay, long buyPrice) {
        public Contract {
            if (rentPerDay <= 0 || buyPrice <= 0) {
                throw new IllegalArgumentException(
                        "rent and purchase price must be positive");
            }
        }
    }

    public enum Action { RENT, BUY, OWN }

    public record Outcome(long days, long buyOnDay, long rentedDays,
                          boolean purchased, BigInteger onlineCost,
                          BigInteger offlineOptimal) {}

    public static long purchaseDay(Contract c) {
        if (c == null) throw new IllegalArgumentException("null contract");
        long quotient = c.buyPrice() / c.rentPerDay();
        long remainder = c.buyPrice() % c.rentPerDay();
        return quotient + (remainder == 0 ? 0 : 1);
    }

    public static Action actionForDay(Contract c, long day) {
        if (c == null || day <= 0) {
            throw new IllegalArgumentException("invalid contract or day");
        }
        long k = purchaseDay(c);
        if (day < k) return Action.RENT;
        if (day == k) return Action.BUY;
        return Action.OWN;
    }

    private static BigInteger big(long x) {
        return BigInteger.valueOf(x);
    }

    public static Outcome evaluate(Contract c, long days) {
        if (c == null || days < 0) {
            throw new IllegalArgumentException("invalid contract or horizon");
        }
        long k = purchaseDay(c);
        boolean bought = days >= k;
        long rentedDays = bought ? k - 1 : days;
        BigInteger online = big(rentedDays).multiply(big(c.rentPerDay()));
        if (bought) online = online.add(big(c.buyPrice()));
        BigInteger offline = big(days)
                .multiply(big(c.rentPerDay()))
                .min(big(c.buyPrice()));
        return new Outcome(days, k, rentedDays, bought, online, offline);
    }

    private static BigInteger exhaustiveOffline(Contract c, int days) {
        BigInteger best = big(days).multiply(big(c.rentPerDay()));
        for (int buyDay = 1; buyDay <= days; buyDay++) {
            BigInteger candidate = big(buyDay - 1L)
                    .multiply(big(c.rentPerDay()))
                    .add(big(c.buyPrice()));
            best = best.min(candidate);
        }
        return best;
    }

    private static BigInteger simulateOnline(Contract c, int days) {
        BigInteger cost = BigInteger.ZERO;
        boolean owns = false;
        for (int day = 1; day <= days; day++) {
            Action action = actionForDay(c, day);
            if (action == Action.RENT) {
                if (owns) throw new AssertionError("rent after purchase");
                cost = cost.add(big(c.rentPerDay()));
            } else if (action == Action.BUY) {
                if (owns) throw new AssertionError("duplicate purchase");
                cost = cost.add(big(c.buyPrice()));
                owns = true;
            } else if (!owns) {
                throw new AssertionError("own before purchase");
            }
        }
        return cost;
    }

    private static void check(Contract c, long days) {
        Outcome outcome = evaluate(c, days);
        BigInteger expectedOffline = big(days)
                .multiply(big(c.rentPerDay()))
                .min(big(c.buyPrice()));
        if (!outcome.offlineOptimal().equals(expectedOffline)) {
            throw new AssertionError("offline formula mismatch");
        }
        if (days <= 40) {
            BigInteger brute = exhaustiveOffline(c, (int) days);
            BigInteger simulated = simulateOnline(c, (int) days);
            if (!brute.equals(outcome.offlineOptimal())
                    || !simulated.equals(outcome.onlineCost())) {
                throw new AssertionError("oracle/simulator mismatch: "
                        + c + " days=" + days);
            }
        }

        long k = purchaseDay(c);
        if (k < 1 || outcome.buyOnDay() != k
                || outcome.purchased() != (days >= k)
                || outcome.rentedDays() != (days >= k ? k - 1 : days)) {
            throw new AssertionError("policy or state mismatch");
        }

        if (outcome.onlineCost().compareTo(outcome.offlineOptimal()) < 0) {
            throw new AssertionError("online cost below offline optimum");
        }
        if (days > 0 && outcome.onlineCost().compareTo(
                outcome.offlineOptimal().multiply(BigInteger.TWO)) >= 0) {
            throw new AssertionError("strict 2-competitive bound failed");
        }
        if (days == 0 && (!outcome.onlineCost().equals(BigInteger.ZERO)
                || !outcome.offlineOptimal().equals(BigInteger.ZERO))) {
            throw new AssertionError("zero horizon must cost zero");
        }
    }

    private static void expectInvalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    private static void verify() {
        int exhaustive = 0;
        for (int rent = 1; rent <= 12; rent++) {
            for (int buy = 1; buy <= 24; buy++) {
                Contract c = new Contract(rent, buy);
                for (int days = 0; days <= 40; days++) {
                    check(c, days);
                    exhaustive++;
                }
            }
        }

        Random rng = new Random(4852026L);
        int seeded = 0;
        for (int trial = 0; trial < 2500; trial++) {
            Contract c = new Contract(1L + rng.nextInt(1_000_000),
                                      1L + rng.nextInt(1_000_000));
            long days = rng.nextInt(1_000_001);
            check(c, days);
            seeded++;
        }

        long max = Long.MAX_VALUE;
        check(new Contract(1, max), max);
        check(new Contract(1, max), max - 1);
        check(new Contract(max, max), max);
        check(new Contract(max, 1), max);
        check(new Contract(2, max), max);
        check(new Contract(max, 2), 0);
        BigInteger gigantic = evaluate(new Contract(1, max), max)
                .onlineCost();
        if (gigantic.compareTo(BigInteger.valueOf(Long.MAX_VALUE)) <= 0) {
            throw new AssertionError("BigInteger overflow defense not exercised");
        }

        expectInvalid(() -> new Contract(0, 10));
        expectInvalid(() -> new Contract(2, 0));
        expectInvalid(() -> new Contract(-3, 5));
        expectInvalid(() -> purchaseDay(null));
        expectInvalid(() -> evaluate(null, 3));
        expectInvalid(() -> evaluate(new Contract(1, 5), -1));
        expectInvalid(() -> actionForDay(new Contract(1, 5), 0));
        expectInvalid(() -> actionForDay(null, 1));

        System.out.println("Exhaustive rent/buy/horizon cases: "
                + exhaustive + " PASS");
        System.out.println("Seeded large-horizon cases: "
                + seeded + " PASS");
        System.out.println("BigInteger extremes and invalid inputs: PASS");
    }

    private static String description(Contract c, long days) {
        Outcome o = evaluate(c, days);
        String ratio = o.offlineOptimal().signum() == 0
                ? "n/a"
                : new BigDecimal(o.onlineCost()).divide(
                        new BigDecimal(o.offlineOptimal()), 4,
                        RoundingMode.HALF_UP).toPlainString();
        return "R=" + c.rentPerDay() + " B=" + c.buyPrice()
                + " D=" + days + " -> buyDay=" + o.buyOnDay()
                + ", rentals=" + o.rentedDays()
                + ", purchased=" + o.purchased()
                + ", online=" + o.onlineCost()
                + ", offline=" + o.offlineOptimal()
                + ", ratio=" + ratio;
    }

    public static void main(String[] args) {
        Contract example = new Contract(1, 5);
        System.out.println(description(example, 4));
        System.out.println(description(example, 5));
        Contract fractional = new Contract(3, 10);
        System.out.println(description(fractional, 3));
        System.out.println(description(fractional, 4));
        System.out.println(description(new Contract(4, 3), 7));
        System.out.println(description(example, 0));
        System.out.println("Day 4 action for R=1 B=5: "
                + actionForDay(example, 4));
        System.out.println("Day 5 action for R=1 B=5: "
                + actionForDay(example, 5));
        System.out.println("Day 6 action for R=1 B=5: "
                + actionForDay(example, 6));
        verify();
    }
}
~~~

Compile/run with JDK 17 or newer:

~~~bash
javac SkiRentalOnlineLesson.java
java SkiRentalOnlineLesson
~~~

**Exact stdout from the test run:**

~~~text
R=1 B=5 D=4 -> buyDay=5, rentals=4, purchased=false, online=4, offline=4, ratio=1.0000
R=1 B=5 D=5 -> buyDay=5, rentals=4, purchased=true, online=9, offline=5, ratio=1.8000
R=3 B=10 D=3 -> buyDay=4, rentals=3, purchased=false, online=9, offline=9, ratio=1.0000
R=3 B=10 D=4 -> buyDay=4, rentals=3, purchased=true, online=19, offline=10, ratio=1.9000
R=4 B=3 D=7 -> buyDay=1, rentals=0, purchased=true, online=3, offline=3, ratio=1.0000
R=1 B=5 D=0 -> buyDay=5, rentals=0, purchased=false, online=0, offline=0, ratio=n/a
Day 4 action for R=1 B=5: RENT
Day 5 action for R=1 B=5: BUY
Day 6 action for R=1 B=5: OWN
Exhaustive rent/buy/horizon cases: 11808 PASS
Seeded large-horizon cases: 2500 PASS
BigInteger extremes and invalid inputs: PASS
~~~

The `PASS` lines are printed after the corresponding check group completes; if the day-selection rule, oracle, or competitive factor is violated, the program throws `AssertionError`.

## 23. Exhaustive Testing of 11,808 Cases

The code iterates over positive integers:

~~~text
R in {1,2,...,12}.
B in {1,2,...,24}.
D in {0,1,...,40}.
~~~

Total cases:

~~~text
12 * 24 * 41 = 11808.
~~~

For each tuple (R,B,D), it runs:

1. `evaluate` using the closed-form formulas for online and offline.
2. `simulateOnline` simulating **day by day 1..D**, calling `actionForDay` directly without using future horizon in decisions.
3. `exhaustiveOffline` trying **renting all D days** and **buying on every day t=1..D** to find the minimum cost.
4. Byte-exact `BigInteger` comparison between the two online and offline calculations.
5. Checking rented days before buying, number of purchases, and post-purchase actions.
6. Checking `ONLINE>=OPT`, `ONLINE<2 OPT` for D>0, and both equal to 0 when D=0.

Since brute offline does not rely on `min(DR,B)` as its primary search method and instead enumerates purchase schedules, it serves as an **independent oracle** suited for small D. Actual run result: **11,808 PASS**.

## 24. Seeded Testing of 2,500 Cost and Horizon Tuples

Beyond the small exhaustive domain, the program uses:

~~~text
Random seed: 4852026.

Count: 2500.
R chosen in [1,1_000_000].
B chosen in [1,1_000_000].
D chosen in [0,1_000_000].
~~~

For large D, the code skips day-by-day simulation as unnecessary; it verifies `evaluate` against the model's closed-form formula and policy invariants. For D≤40, it also runs the enumerating oracle and simulator as in the exhaustive suite.

Random testing covers many configurations with B<R, B=R, B>R, integer and non-integer B/R ratios, and horizons stopping before/after day k. Result: **2,500 PASS**.

**Note:** `Random` here is used only to **generate test cases**. The ski rental policy remains **deterministic**, so decisions on the same R, B, and day t do not change with the seed.

## 25. Testing Huge Integers and Invalid Inputs

Dedicated edge cases include:

~~~text
R=1, B=Long.MAX_VALUE, D=Long.MAX_VALUE.
R=1, B=Long.MAX_VALUE, D=Long.MAX_VALUE−1.
R=Long.MAX_VALUE, B=Long.MAX_VALUE,
    D=Long.MAX_VALUE.
R=Long.MAX_VALUE, B=1, D=Long.MAX_VALUE.
R=2, B=Long.MAX_VALUE, D=Long.MAX_VALUE.
R=Long.MAX_VALUE, B=2, D=0.
~~~

In particular, R=1, B=D=Long.MAX_VALUE produces ONLINE=2B−1 exceeding `Long.MAX_VALUE`, confirming `BigInteger` arithmetic is genuinely needed. The `online < 2*OPT` guarantee is still verified via `BigInteger` multiplication, without using `double`.

The code also rejects `R<=0`, `B<=0`, null contract, negative horizon, day 0 action queries, and policy calls with null contract via **`IllegalArgumentException`**.

The valid input D=0 incurs zero cost. Do not attempt to take the ratio ONLINE/OPT in this case.

## 26. Complexity of Methods in the Code

| Method | Time | Auxiliary Space | Notes |
| --- | --- | --- | --- |
| `purchaseDay` | O(1) arithmetic ops | O(1) | Computes ceil(B/R) via division/remainder |
| `actionForDay` | O(1) | O(1) | Needs no horizon |
| `evaluate` | O(1) arithmetic ops | O(1) bounded objects | Does not loop D days |
| `simulateOnline` | O(D) | O(1) beyond output | Simulation oracle for small-D tests |
| `exhaustiveOffline` | O(D) | O(1) beyond output | Checks all buy days to verify |
| `verify` | Depends on test count | Depends on test data | Not part of online policy cost |

Under the RAM model, operations on fixed-width integers are treated as O(1). `BigInteger`/`BigDecimal` have costs depending on bit/digit counts, but in this code inputs are **`long`**, so one `evaluate` result needs at most roughly **128 bits**; representation size is bounded and computation remains constant with respect to D.

Real-world cost is the rental/purchase money spent, **not Java runtime complexity**. These two concepts are completely different: an O(1)-evaluation algorithm can incur a huge purchase cost yet still remain competitive against offline OPT.

## 27. Common Mistakes

1. **Using D in the decision function**, accidentally solving the offline problem.
2. **Buying immediately even when D=0**, violating the demand-triggered model.
3. **Adding rent on the purchase day**, when purchase happens at the start of that day.
4. **Using floor(B/R) while directly applying the proof meant for ceil**, without checking the threshold.
5. **Concluding ceil(B/R) is optimal for all R, B**, false when B/R is non-integer in the discrete-day model.
6. **Forgetting B≤R**, where buying on day 1 is optimal.
7. **Treating always-rent as c-competitive for a fixed c**, false as D grows arbitrarily.
8. **Computing OPT using a rent-then-buy schedule with online info**, misunderstanding offline.
9. **Forgetting the buy-on-day-1 plan in offline**, overestimating OPT.
10. **Taking the ratio when OPT=0**, hitting 0/0 at D=0.
11. **Confusing competitive ratio with an additive error of 2 units**, instead of a multiple of OPT.
12. **Analyzing average ratio on test data and concluding worst-case**, wrong type of guarantee.
13. **Inferring discrete-day behavior from the continuous randomized strategy by rounding without proof**.
14. **Failing to distinguish oblivious vs. adaptive adversaries** when stating expectation bounds.
15. **Thinking randomized always achieves e/(e−1) on every single run**, when that is an expected bound.
16. **Using `Math.ceil((double)B/R)` for huge `long`**, risking precision loss in `double`.
17. **Computing `(B+R−1)/R` in huge `long`**, risking addition overflow.
18. **Computing `D*R` in `long` before converting to `BigInteger`**, where overflow happens before conversion.
19. **Using a D-day loop just to sum money**, wasting time when D is huge.
20. **Using a chosen buy day without checking whether that day still has demand**, causing an unnecessary purchase.
21. **Buying multiple times** by failing to track owned state.
22. **Paying rent after already buying**, inflating cost erroneously.
23. **Not validating positive R, B**, leading to division by zero or negative-money models.
24. **Computing ratios via integer division**, e.g., 9/5 becoming 1 instead of 1.8.
25. **Applying this strategy when resale value or maintenance fees exist**, even though OPT's formula changed.
26. **Confusing trip length D with rented days**, since after buying, rented days is only k−1.
27. **Claiming c<2 for all B, R with a parameter-independent constant c**, even though for large B/R the ratio approaches 2.
28. **Omitting payment timing**, shifting the ONLINE formula by one rental day.
29. **Thinking the policy uses randomness because tests use `Random`**, confusing the algorithm with the test generator.
30. **Not cross-checking against an oracle enumerating purchase schedules** for small D, easily missing off-by-one bugs.

## 28. Practice Exercises

**Exercise 1 — Offline:** with R=2, B=7, compute OPT(D) for D=0..7. At which D does offline switch from renting to buying?

**Exercise 2 — Baseline Online:** with R=2, B=7, compute k=ceil(B/R) and write the RENT/BUY/OWN schedule for D=3,4,8.

**Exercise 3 — Standard Example:** with R=1, B=5, compute ONLINE and OPT for D=4 and D=5; explain why the ratio jumps from 1 to 9/5.

**Exercise 4 — Proof:** let k=ceil(B/R); prove (k−1)R<B≤kR and use the two cases D<k, D≥k to deduce ONLINE<2OPT when D>0.

**Exercise 5 — Discrete Threshold:** with R=3, B=10, compute W(3) and W(4); why is buying on day 3 better in worst-case ratio even though baseline k is 4?

**Exercise 6 — B≤R:** set R=8, B=5; prove buying on day 1 is optimal for all D≥1 and D=0 still pays nothing.

**Exercise 7 — Fixed Threshold:** with B>R, derive W(t)=[B+(t−1)R]/min(tR,B) for the policy buying on day t and prove the optimum in the threshold family only needs checking floor or ceil of B/R.

**Exercise 8 — Adversary:** describe horizons making always-rent and buy-immediately perform badly; compare with the cost-balancing policy.

**Exercise 9 — Competitive vs. Approximation:** explain why ski rental cannot be solved by passing full D into the online decision.

**Exercise 10 — Testing:** write a brute-force offline enumerating buy days 1..D plus the never-buy plan, and compare with min(DR,B).

**Exercise 11 — Simulation:** run `actionForDay` day by day and compare the total with `ONLINE(D)` for D≤50 and multiple R, B.

**Exercise 12 — Overflow:** with R=1, B=D=Long.MAX_VALUE, compute ONLINE=2B−1 with `BigInteger` and check the inequality against OPT.

**Exercise 13 — Continuous Randomized:** substitute the density into the expectation formula to verify e/(e−1), and explain the role of the oblivious adversary.

**Exercise 14 — Discount:** suppose purchase price B drops on day 10. Identify which step of the k=ceil(B/R) proof no longer holds verbatim.

**Exercise 15 — Varying Rental Cost:** if R_t varies by day, propose a rule based on cumulative rent paid and point out what must be re-proved.

**Exercise 16 — Real World:** pick a rent-or-buy service and list which ski-rental assumptions fail (maintenance, interest, resale, non-daily demand). Do not apply the bound of 2 without adjusting the model.

## 29. Implementation Checklist and Summary

An online ski rental solution should satisfy:

- Prices **R,B>0**, D≥0, and D unknown at decision time.
- Convention **BUY at the start of the buy day**, so no rent is paid on that day itself.
- Policy uses only `currentDay` along with R, B, **never D**.
- Uses k=ceil(B/R), computed via **integer division and remainder** to avoid overflow.
- If D<k, rents only D days and matches OPT.
- If D≥k, rents k−1 days then buys; OPT=B.
- Hence for D≥1, **OPT≤ONLINE<2OPT**.
- For D=0, both equal 0 and the ratio is undefined.
- When B/R is non-integer, **compare floor and ceil thresholds** if optimizing worst-case ratio in the threshold family; do not claim ceil is always optimal.
- Continuous randomized ratio e/(e−1) is an extension with **separate model assumptions**.
- When costs are large, use `BigInteger` for totals and verify bounds via integer comparison.
- Testing includes an independent oracle trying **all buy days** for small horizons alongside day-by-day online simulation.

**Conclusion:** Ski rental teaches how to make decisions **without knowing the future** and how to evaluate them using **competitive ratio**, rather than comparing solutions on a fully known input. The policy of renting up to near the purchase price and buying if demand persists offers a strong guarantee, is easy to implement, and is proved via two cases D<k and D≥k. What matters most is not memorizing a specific discrete formula, but **preserving proper online information, payment timing, and bounds relative to offline OPT**. These concepts form the foundation for online algorithms in resource acquisition, capacity provisioning, and decision-making under an unknown future.
