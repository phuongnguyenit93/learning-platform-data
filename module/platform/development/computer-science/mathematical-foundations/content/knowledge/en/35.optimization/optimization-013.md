# Regularization and balancing fit vs. stability

In **Computer Science Mathematical Foundations**, an optimization model is typically constructed to fit data or minimize a cost function. If we only seek to make the error on the training data as small as possible, the model can become overly complex, sensitive to noise, and change sharply when the input data changes slightly. Conversely, a model that is too simple or overly constrained may fail to capture the true structure of the data.

**Regularization** is a way of adding a penalty or constraint to control the complexity, magnitude, or variation of a solution. It creates a trade-off between fitting the data and the stability of the model. An appropriate level of regularization can improve generalization and reduce sensitivity to noise; regularization that is too strong can make the model biased and underfit.

This lesson constructs the regularized objective function, explains the bias–variance trade-off, compares L1, L2, and Elastic Net, analyzes the effect on curvature and the condition number of the problem, and then presents how to choose the regularization strength in computational applications.

## 1. Model fit and complexity

Suppose the data consists of input-output pairs:

\[
\mathcal D=\{(x_i,y_i)\}_{i=1}^{n}.
\]

A model with parameters \(\theta\) predicts:

\[
\hat y_i=f_\theta(x_i).
\]

A **loss function** measures the discrepancy between the prediction and the observed value. For example, with least-squares regression:

\[
L_{\text{train}}(\theta)
=
\frac{1}{2n}\sum_{i=1}^{n}
(f_\theta(x_i)-y_i)^2.
\]

Minimizing the training loss makes the model fit the observed sample better. However, fit on the sample does not imply good predictive ability on new data.

A model with too many degrees of freedom can memorize random noise as well. This phenomenon is called **overfitting**. A model that is too simple may fail to capture the true relationship, leading to **underfitting**.

Regularization introduces additional information about the desired structure of the solution, such as parameters not being too large, few non-zero parameters, or a prediction function that varies smoothly.

## 2. Regularized objective function

A general form is:

\[
\boxed{
J(\theta)=L_{\text{data}}(\theta)+\lambda R(\theta)
}
\]

Where:

- \(L_{\text{data}}(\theta)\) measures the fit to the data.
- \(R(\theta)\) is the **regularizer**, measuring the complexity or property to be restricted.
- \(\lambda\geq0\) is the **regularization strength**, determining the penalty level.

Optimal solution:

\[
\theta^*=\arg\min_\theta J(\theta).
\]

When \(\lambda=0\), we only minimize the data loss. As \(\lambda\) increases, the solution must balance more strongly between fit and penalty.

Note the loss normalization convention. Some sources use the sum of errors, while others use the average error. Therefore, the same numerical value of \(\lambda\) can produce different regularization levels if the factor \(1/n\) changes.

## 3. Regularization in constrained form

Regularization can be written as a constrained optimization problem:

\[
\min_\theta L_{\text{data}}(\theta)
\quad\text{with}\quad R(\theta)\leq c.
\]

We restrict the solution to a region of allowable complexity. Under appropriate conditions of convex optimization, the penalized problem:

\[
\min_\theta L_{\text{data}}(\theta)+\lambda R(\theta)
\]

is related to the constrained problem via the Lagrange multiplier \(\lambda\). In that case, increasing \(\lambda\) usually corresponds to tightening the penalty level or the bound on the magnitude of the solution.

Not every problem or every parameter value has a simple one-to-one mapping between \(c\) and \(\lambda\). The penalized representation and the constrained representation may differ in convenience depending on the problem.

## 4. Trade-off between fit and stability

A model can achieve a very low training error yet change sharply when a few data points are changed. Another model may accept a slightly higher training error while producing more stable predictions on new samples.

We can view this trade-off through two goals:

- **Fit:** how well the model explains the observed data.
- **Stability:** how much the solution or prediction changes when the data, noise, or computational conditions change slightly.

Regularization usually reduces the degrees of freedom of the model. This can reduce prediction variance and improve generalization, but usually increases bias because the model is constrained.

Stability does not have only one meaning. In this lesson, we should distinguish:

1. **Statistical stability:** the model changes little when the training sample changes.
2. **Numerical stability:** the solution is insensitive to rounding errors or numerical noise in computation.
3. **Prediction stability:** the output changes in a controlled way when the input changes slightly.

One type of regularization can improve one aspect without guaranteeing that every aspect improves.

## 5. Bias–variance trade-off

In regression with squared loss, the expected prediction error at a point can be decomposed into:

\[
\mathbb E[(\hat f(x)-Y)^2]
=
\operatorname{Bias}(\hat f(x))^2
+\operatorname{Var}(\hat f(x))
+\sigma^2,
\]

assuming a new response \(Y=f(x)+\varepsilon\), where the test noise is independent of the training sample, has mean 0, and variance \(\sigma^2\); the expectation is taken over the training samples and test noise. If we only consider the estimation error of the true function \(f(x)\), the noise term \(\sigma^2\) does not appear.

- **Bias:** the systematic discrepancy between the model's average prediction and the true function.
- **Variance:** the variability of the prediction when the training sample changes.
- \(\sigma^2\): noise variance that cannot be eliminated simply by changing the model.

Stronger regularization usually makes the model less flexible, reducing variance while potentially increasing bias. Weaker regularization can reduce bias while increasing variance.

The goal is not to make bias or variance individually equal to 0 in every case. We seek a balance to reduce the overall error on unseen data.

## 6. L2 regularization: Ridge and weight decay

L2 regularization penalizes the sum of squares of the parameters:

\[
\boxed{
R_2(\theta)=\frac12\|\theta\|_2^2
=\frac12\sum_{j=1}^{d}\theta_j^2
}.
\]

Objective function:

\[
J(\theta)=L_{\text{data}}(\theta)
+\frac{\lambda}{2}\|\theta\|_2^2.
\]

Gradient of the penalty term:

\[
\nabla_\theta\frac{\lambda}{2}\|\theta\|_2^2
=\lambda\theta.
\]

In linear regression, this approach is commonly called **Ridge regression**. In neural network training, an L2 penalty on weights is commonly called **weight decay**, although the update details of some adaptive optimizers can differ from direct weight shrinking.

L2 continuously pulls coefficients toward 0, but typically does not make them exact 0. It is useful when many features contribute together and we want to avoid overly large coefficients.

Typically, the intercept is not penalized, unless the problem states otherwise. If the intercept is penalized, the model also has its baseline prediction pulled toward 0, which may be inappropriate.

## 7. Example: computing the one-variable Ridge solution

Consider the model:

\[
\hat y=\theta x
\]

with data:

\[
(x_1,y_1)=(1,2),\qquad
(x_2,y_2)=(2,4).
\]

Using the objective function:

\[
J(\theta)
=
\frac12\sum_{i=1}^{2}(y_i-\theta x_i)^2
+\frac{\lambda}{2}\theta^2.
\]

Taking the derivative and setting it to 0:

\[
-\sum_i x_i(y_i-\theta x_i)+\lambda\theta=0.
\]

It follows that:

\[
\boxed{
\theta^*=
\frac{\sum_i x_i y_i}
{\sum_i x_i^2+\lambda}
}.
\]

With the given data:

\[
\sum_i x_i y_i=1\cdot2+2\cdot4=10,
\qquad
\sum_i x_i^2=1+4=5.
\]

- If \(\lambda=0\), \(\theta^*=10/5=2\), the model fits the two points exactly.
- If \(\lambda=5\), \(\theta^*=10/(5+5)=1\), the coefficient is shrunk toward 0.

When \(\theta=1\), the training error increases because the predictions are 1 and 2 instead of 2 and 4. In return, the penalty restricts the magnitude of the coefficient. This example clearly illustrates how regularization trades off fit against solution complexity.

## 8. Matrix form of the Ridge solution

For linear regression:

\[
\hat y=X\theta,
\]

and objective function:

\[
J(\theta)=
\frac{1}{2n}\|X\theta-y\|_2^2
+\frac{\lambda}{2}\|\theta\|_2^2,
\]

the zero-gradient condition gives:

\[
\frac{1}{n}X^T(X\theta-y)+\lambda\theta=0.
\]

Therefore:

\[
\boxed{
\theta^*=
\left(\frac{X^TX}{n}+\lambda I\right)^{-1}
\frac{X^Ty}{n}
}
\]

when the matrix to be inverted is invertible. This formula assumes all components of \(\theta\) receive the L2 penalty. For \(\lambda>0\), the matrix \(\frac{X^TX}{n}+\lambda I\) is positive definite, so it is invertible even when the columns of \(X\) are linearly dependent. If the model has an unpenalized intercept, a penalty matrix with the corresponding structure must be used and invertibility must be checked separately.

In numerical practice, we typically solve the linear system instead of computing the inverse explicitly. Solving via Cholesky decomposition or another stable method is usually preferable in terms of accuracy and cost.

## 9. L1 regularization: Lasso

L1 regularization penalizes the sum of absolute values:

\[
\boxed{
R_1(\theta)=\|\theta\|_1
=\sum_{j=1}^{d}|\theta_j|
}.
\]

Objective function:

\[
J(\theta)=L_{\text{data}}(\theta)+\lambda\|\theta\|_1.
\]

L1 has an important property: the optimal solution can have some coefficients equal to exact 0. Therefore, **Lasso** both regularizes and performs feature selection in some problems.

The absolute value function is not differentiable at 0. When optimizing, we use subgradients or specialized algorithms such as coordinate descent and proximal gradient.

In the simple one-variable case:

\[
\min_\theta
\frac12(\theta-z)^2+\lambda|\theta|,
\]

the solution is the soft-thresholding operator:

\[
\boxed{
\theta^*=
\operatorname{sign}(z)\max(|z|-\lambda,0)
}.
\]

If \(|z|\leq\lambda\), the solution equals 0. If \(|z|>\lambda\), the magnitude of the solution is reduced by \(\lambda\). This is why L1 can produce sparse solutions.

## 10. Comparing L1 and L2

| Characteristic | L1 (Lasso) | L2 (Ridge) |
|---|---|---|
| Penalty function | \(\sum_j|\theta_j|\) | \(\frac12\sum_j\theta_j^2\) |
| Coefficient behavior | Can drive some coefficients to exact 0 | Typically shrinks coefficients close to 0 |
| Result | Solution can be sparse | Coefficients are usually small but still non-zero |
| Optimization | Non-differentiable at 0 | Differentiable and smooth |
| When appropriate | Want to select a small subset of features | Want to shrink many coefficients, especially when features are correlated |
| Limitation | May select one feature from a correlated group unstably | Does not automatically produce exact feature selection |

Neither type is best for every dataset. If many features are strongly correlated, Lasso may pick one of them and the selection can vary across samples. Ridge usually distributes weight among correlated features more stably, but does not eliminate them.

## 11. Elastic Net

**Elastic Net** combines L1 and L2:

\[
\boxed{
J(\theta)=L_{\text{data}}(\theta)
+\lambda_1\|\theta\|_1
+\frac{\lambda_2}{2}\|\theta\|_2^2
}.
\]

L1 encourages sparse solutions; L2 shrinks coefficients and can help handle groups of correlated features. The two coefficients \(\lambda_1,\lambda_2\) control the contribution of each penalty type.

Elastic Net is useful when we both want to reduce the number of features and avoid arbitrarily picking one feature in a highly correlated group. The choice still needs to be evaluated on test data or via cross-validation.

## 12. Smoothness regularization and Tikhonov

Complexity is not always measured by the magnitude of the parameter vector. For a function \(f\) to be estimated, we can penalize its variation:

\[
R(f)=\int_a^b |f'(x)|^2\,dx.
\]

Objective function:

\[
J(f)=L_{\text{data}}(f)
+\lambda\int_a^b |f'(x)|^2\,dx.
\]

This penalty encourages the solution to vary more smoothly over the domain under consideration. Variants can penalize the second derivative to restrict curvature.

In linear inverse problems \(Ax\approx b\), **Tikhonov regularization** typically has the form:

\[
\boxed{
\min_x \|Ax-b\|_2^2+\lambda\|Lx\|_2^2
}.
\]

The matrix \(L\) specifies the property to be restricted. If \(L=I\), we penalize the solution magnitude; if \(L\) is a finite-difference operator, we can penalize changes between adjacent components.

Smoothness regularization is useful when the data is noisy but we expect the true signal to vary slowly or have a smooth structure.

## 13. Regularization and solution stability

A problem with many solutions having nearly equivalent data loss can be very sensitive: changing a small amount of data can cause the optimal solution to shift to a faraway parameter region. Regularization can give the objective function better curvature around the solution and limit that shift.

Consider a twice-differentiable convex loss function with Hessian:

\[
H_L(\theta)=\nabla^2 L_{\text{data}}(\theta).
\]

With L2 regularization:

\[
J(\theta)=L_{\text{data}}(\theta)
+\frac{\lambda}{2}\|\theta\|_2^2,
\]

we have:

\[
\boxed{
\nabla^2J(\theta)=H_L(\theta)+\lambda I
}.
\]

If \(L_{\text{data}}\) is convex, the eigenvalues of the Hessian are non-negative. Adding \(\lambda I\) with \(\lambda>0\) raises the eigenvalues by at least \(\lambda\), making the objective function **strongly convex** under the corresponding assumptions. Strong convexity guarantees a unique optimal solution on a convex domain if a solution exists.

This is an important source of stability: the objective function has a better-defined solution, rather than a flat region consisting of many nearly equivalent solutions.

## 14. Condition number and numerical stability

For least-squares problems, the matrix \(X^TX\) can be nearly singular when features are linearly dependent or nearly linearly dependent. In that case, the solution can be very sensitive to noise in the data or numerical errors.

Ridge replaces the normalized Hessian matrix with:

\[
\frac{X^TX}{n}+\lambda I.
\]

If the eigenvalues of \(\frac{X^TX}{n}\) lie in the interval \([\mu_{\min},\mu_{\max}]\), with \(\mu_{\min}\geq0\), then the spectral-norm condition number of the regularized matrix is:

\[
\boxed{
\kappa=
\frac{\mu_{\max}+\lambda}
{\mu_{\min}+\lambda}
}.
\]

When \(\mu_{\min}\) is very small, adding \(\lambda>0\) makes the denominator larger and typically improves the condition number. However, if \(\lambda\) is too large, the solution is heavily shrunk and model bias increases.

Regularization improves the condition number of the linear system in this case, but does not replace choosing a stable solver algorithm, normalizing data, or checking measurement quality.

## 15. Quantifying solution sensitivity

A useful intuition is: if the objective function has strong convexity \(m>0\), the optimal solution is less sensitive to a small perturbation in the gradient.

Suppose \(F\) is \(m\)-strongly convex with solution \(\theta^*\), and a perturbed problem has gradient \(\nabla\widetilde F\) satisfying:

\[
\|\nabla\widetilde F(\theta)-\nabla F(\theta)\|
\leq\varepsilon
\]

in the region under consideration. Suppose both functions are differentiable and both optimal solutions lie in the interior of the domain, so the gradient at each solution is 0. Then, from the strong convexity of \(F\) and the gradient perturbation bound at \(\widetilde\theta^*\), we can deduce:

\[
\boxed{
\|\widetilde\theta^*-\theta^*\|
\leq\frac{\varepsilon}{m}
}.
\]

This means that when the strong convexity \(m\) is larger, the same level of gradient perturbation can cause a smaller shift in the solution. With L2 regularization, \(\lambda\) typically contributes at least \(\lambda\) to the strong convexity level if the loss term is convex.

This is a result on solution sensitivity under specific assumptions, not a guarantee that every type of data noise or every model becomes stable solely by increasing \(\lambda\).

## 16. Choosing the regularization strength

The coefficient \(\lambda\) is usually chosen by evaluating predictive performance on data not used to fit the parameters.

A common procedure:

1. Split the data into training and test sets; if data is scarce, use cross-validation on the training portion.
2. Choose a range of \(\lambda\) values, usually spanning multiple orders of magnitude on a logarithmic scale.
3. For each value, train the model on the training folds.
4. Evaluate the loss on the corresponding validation fold.
5. Choose \(\lambda\) with validation performance matching the objective.
6. Retrain on the full training set with the chosen value.
7. Only use the final test set to estimate generalization performance after the choice has been finalized.

One should not choose \(\lambda\) by repeatedly looking at the final test set, because information from the test set then participates in the model selection process.

## 17. Feature scaling and intercept selection

The magnitude of coefficients depends on the measurement units of the features. If one feature is measured in milliseconds and another in seconds, the same real-world change can correspond to coefficients of very different magnitudes.

Because L1 and L2 penalize coefficients directly, it is usually necessary to standardize or scale features before regularizing. The scaling parameters must be computed only on the training set of each fold to avoid data leakage.

The intercept is usually left out of the penalty. Otherwise, the model can be pulled toward predicting 0 when all features are 0, even if the true baseline value is non-zero. This decision depends on the modeling approach and should be stated clearly.

## 18. Other regularization methods

Besides L1, L2, and smoothness regularization, there are other ways to restrict complexity:

- **Early stopping:** stopping training when validation performance no longer improves; the number of training steps serves as a form of complexity control.
- **Dropout:** in some neural networks, randomly dropping units during training to reduce over-reliance on a specific group of activations.
- **Data augmentation:** generating valid data variants to encourage the model to be invariant to appropriate transformations.
- **Norm bounds:** constraining \(\|\theta\|\) or the gradient norm within an allowable region.
- **Structural regularization:** penalizing the number of active parameter groups or the differences between related parameters.

These techniques have different mechanisms. They should not be viewed as mathematically equivalent in every problem; one must choose according to data structure, model, and stability goals.

## 19. Application example: regression with correlated features

Suppose we predict processing time from two features: number of elements and total data size. These two features can be strongly correlated because data with many elements usually has a large total size.

If we only minimize squared error, many different pairs of coefficients can produce nearly identical predictions. When the training data changes, each feature's coefficient can fluctuate significantly.

- Ridge shrinks both coefficients, usually distributing influence between the two correlated features.
- Lasso may set one coefficient to 0, producing a more compact model, though feature selection may vary across samples.
- Elastic Net combines the sparsity of L1 with L2's ability to shrink correlated groups.

We should compare models using cross-validation, tracking both validation error and coefficient variability across folds. If the goal is to explain causal effects, regularization does not by itself solve confounding or observational design issues; separate causal models and assumptions are needed.

## 20. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Thinking regularization always reduces test error | Overly strong regularization can cause underfitting; penalty strength must be chosen via validation. |
| Looking only at training error to choose \(\lambda\) | Must evaluate on validation data not used to fit parameters. |
| Equating L1 and L2 | L1 can produce coefficients equal to 0; L2 usually shrinks coefficients without zeroing them out exactly. |
| Assuming Ridge always eliminates features | Ridge usually keeps all coefficients, only making them smaller. |
| Ignoring feature measurement units | Should consider scaling before penalizing coefficients. |
| Penalizing the intercept by default | Usually leave the intercept unpenalized, unless the model requires it. |
| Thinking regularization makes data less noisy | It controls the solution or model; it does not fix raw data or sampling bias. |
| Treating L2 regularization as always making the problem have a unique solution | That conclusion requires assumptions on the domain, loss function, and \(\lambda>0\). |
| Confusing improved condition number with improved model accuracy | The system of equations may be easier to solve yet the solution still has high bias if penalized too strongly. |
| Choosing \(\lambda\) on the final test set | Doing so leaks information and makes test evaluation optimistic. |
| Treating dropout, early stopping, and L2 as the same penalty | They are different regularization mechanisms. |

## 21. Self-check

**Question 1.** What is the general form of a regularized objective function?

**Hint:** \(J(\theta)=L_{\text{data}}(\theta)+\lambda R(\theta)\).

**Question 2.** Why can minimizing only training error cause overfitting?

**Hint:** The model can memorize noise and idiosyncrasies of the training sample.

**Question 3.** How does L2 regularization affect coefficients?

**Hint:** It penalizes the squared magnitude and usually shrinks coefficients toward 0.

**Question 4.** Why can L1 produce sparse solutions?

**Hint:** The absolute value function has a kink at 0; the optimal solution can lie exactly at 0.

**Question 5.** When can Elastic Net be useful?

**Hint:** When wanting both feature selection and to handle groups of correlated features.

**Question 6.** How do bias and variance change as regularization increases?

**Hint:** Usually bias increases and variance decreases, though the extent depends on the model and data.

**Question 7.** Why can Ridge improve the condition number of a least-squares problem?

**Hint:** \(\lambda I\) is added to the Hessian, increasing the eigenvalues by at least \(\lambda\).

**Question 8.** Why must \(\lambda\) be chosen using validation data?

**Hint:** To estimate generalization ability and avoid choosing a penalty level just because it fits the training sample well.

**Question 9.** Can regularization fix bias from an unrepresentative sample?

**Hint:** No. It controls solution complexity, whereas sampling bias needs to be addressed through appropriate data design and modeling.

## 22. Connections to upcoming topics

Regularization adds a complexity or structure criterion to an optimization problem. L1 induces sparsity, L2 shrinks coefficients and often improves the condition number, while Elastic Net combines the two mechanisms. These choices alter the balance between data-fit error, bias, variance, and solution sensitivity.

In computer science, regularization appears in regression, machine learning, inverse problems, signal processing, and neural network optimization. When building a model, clearly identify the quantity to stabilize, choose an appropriate penalty function, standardize features when needed, and use validation data to select the regularization strength.
