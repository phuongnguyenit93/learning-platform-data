# Thiết kế local search và simulated annealing cho bài chấm điểm

## 1. Mục tiêu và bối cảnh

Trong bài lập trình chấm điểm, một lời giải hợp lệ có thể chưa tối ưu nhưng vẫn nhận điểm theo chất lượng. Mục tiêu thực tế là tạo lời giải tốt nhất có thể trước khi hết thời gian và bộ nhớ, không phải chỉ tìm một trạng thái rồi dừng.

Bài này hướng dẫn cách:

- Chọn biểu diễn trạng thái và phép biến đổi nhỏ, gọi là *move*.
- Tính mức thay đổi điểm mà không chấm lại toàn bộ lời giải.
- Xây dựng local search làm đường cơ sở.
- Dùng simulated annealing để đôi khi đi qua trạng thái xấu hơn nhằm thoát cực trị cục bộ.
- Quản lý lời giải tốt nhất, ngân sách chạy và thí nghiệm để quyết định một thay đổi có thực sự hữu ích.

Kiến thức cần có: mảng, danh sách kề, độ phức tạp, số nguyên 64 bit và bộ sinh số giả ngẫu nhiên. Không cần kiến thức vật lý để cài đặt simulated annealing.

> Đây là heuristic: chất lượng có thể thay đổi theo dữ liệu và seed. Simulated annealing với ngân sách hữu hạn không bảo đảm tìm được nghiệm tối ưu toàn cục. Với bài yêu cầu đáp án chính xác, không thể thay thuật toán đúng bằng heuristic chỉ vì nó thường chạy tốt.

## 2. Đọc cách chấm trước khi thiết kế thuật toán

Trước khi tối ưu, cần trả lời bốn câu hỏi:

1. **Thế nào là hợp lệ?** Mỗi đối tượng phải được gán đúng một lần? Có giới hạn dung lượng, tính liên thông hay các điều kiện bắt buộc khác không?
2. **Điểm được tính thế nào?** Tối đa hóa lợi ích, tối thiểu hóa chi phí, hay ghép nhiều thành phần?
3. **Giới hạn tính toán là gì?** Thời gian có bao gồm đọc dữ liệu, khởi tạo và in kết quả không? Bộ nhớ phải chứa cả trạng thái phụ và bản lưu nghiệm tốt nhất.
4. **Điểm giữa các test được tổng hợp thế nào?** Nếu điểm chính thức đã chuẩn hóa theo từng test, hãy đánh giá bằng cách tổng hợp chính thức thay vì cộng các giá trị mục tiêu có thang đo rất khác nhau.

Trong phần còn lại, ta tối đa hóa một hàm mục tiêu \(F\). Với bài tối thiểu hóa chi phí \(C\), có thể dùng \(F=-C\) về mặt lập luận. Khi cài đặt, cũng có thể giữ trực tiếp chi phí và đổi dấu các điều kiện so sánh cho nhất quán.

Cần phân biệt:

- **Trạng thái hiện tại:** nơi thuật toán đang đứng, có thể kém hơn một trạng thái từng gặp.
- **Nghiệm tốt nhất đã gặp:** lời giải hợp lệ có điểm cao nhất được lưu lại để xuất.

Không xuất trạng thái cuối chỉ vì đó là trạng thái thuật toán đang giữ.

## 3. Bài toán xuyên suốt: chia đỉnh để tối đa hóa tổng trọng số cắt

Cho đồ thị vô hướng có \(n\) đỉnh, \(m\) cạnh, không có cạnh khuyên. Mỗi cạnh \((u,v)\) có trọng số nguyên dương \(w_{uv}\). Chia các đỉnh vào hai nhóm, cho phép một nhóm rỗng, sao cho tổng trọng số các cạnh nối hai nhóm lớn nhất.

Đây là phiên bản có trọng số của **Max-Cut**. Biểu diễn trạng thái bằng mảng nhị phân:

\[
x_v\in\{0,1\},\qquad
F(x)=\sum_{(u,v)\in E} w_{uv}[x_u\ne x_v].
\]

Ký hiệu \([P]\) bằng 1 khi mệnh đề \(P\) đúng, bằng 0 nếu sai. Mỗi cạnh xuất hiện đúng một lần trong tổng, dù danh sách kề lưu nó ở cả hai đầu.

Ví dụ:

| Cạnh | Trọng số |
|---|---:|
| 1–2 | 2 |
| 1–3 | 3 |
| 1–4 | 1 |
| 2–3 | 1 |
| 2–4 | 3 |
| 3–4 | 2 |

Với \(x=(0,0,1,1)\), các cạnh cắt là 1–3, 1–4, 2–3 và 2–4, nên \(F(x)=8\). Với \(x=(1,0,0,1)\), điểm là \(2+3+3+2=10\).

Bài này thuận tiện để học heuristic vì mọi mảng nhị phân đều hợp lệ. Bài toán phân nhóm có yêu cầu hai nhóm bằng nhau là **bài khác**: phép lật một đỉnh sẽ không còn bảo toàn tính hợp lệ.

## 4. Thiết kế local search từ trạng thái đến độ chênh điểm

### 4.1. Chọn lân cận

Một move đơn giản là lật nhóm của một đỉnh \(v\):

\[
x_v\leftarrow 1-x_v.
\]

Lân cận của một trạng thái gồm tất cả trạng thái nhận được bằng một lần lật. Move rẻ, dễ kiểm tra và luôn hợp lệ. Nhưng chính lựa chọn lân cận này cũng quyết định loại cực trị mà thuật toán có thể mắc kẹt.

Các bài khác có thể dùng:

| Biểu diễn | Move gợi ý | Điều cần kiểm tra |
|---|---|---|
| Hoán vị | Đổi chỗ hai vị trí, đảo một đoạn | Có giữ đủ mỗi phần tử đúng một lần không? |
| Phân công công việc | Chuyển một việc, đổi hai việc | Có vượt dung lượng hoặc vi phạm hạn chót không? |
| Tập con | Thêm, xóa hoặc thay một phần tử | Có giữ điều kiện về kích thước và tương thích không? |
| Hai nhóm cân bằng | Đổi chỗ hai đỉnh khác nhóm | Có bảo toàn số lượng mỗi nhóm không? |

Một phép biến đổi chỉ đáng dùng khi ta biết nó tác động tới những phần nào của hàm mục tiêu.

### 4.2. Tính delta thay vì chấm lại toàn bộ

Định nghĩa:

\[
\Delta(v)=F(\operatorname{flip}(x,v))-F(x).
\]

Chỉ các cạnh kề \(v\) thay đổi trạng thái cắt:

\[
\Delta(v)=
\sum_{u:(u,v)\in E,\ x_u=x_v} w_{uv}
-
\sum_{u:(u,v)\in E,\ x_u\ne x_v} w_{uv}.
\]

- Hai đầu đang cùng nhóm: cạnh chưa đóng góp, sau lật được thêm \(w\).
- Hai đầu đang khác nhóm: cạnh đang đóng góp, sau lật bị mất \(w\).

Tính delta tốn \(O(\deg(v))\), thay vì \(O(m)\) để chấm lại toàn đồ thị. Nếu chấp nhận move, chỉ cần cập nhật mảng nhóm và cộng delta vào điểm hiện tại.

Với trạng thái \((0,0,1,1)\), lật đỉnh 1 cho:

\[
\Delta(1)=+2-3-1=-2.
\]

Điểm mới là 6. Lật tiếp đỉnh 3 đưa trạng thái thành \((1,0,0,1)\), tăng thêm 4 và đạt điểm 10.

### 4.3. Ba cách chọn bước local search

- **Best improvement:** thử mọi move, chọn move có delta dương lớn nhất. Một lượt quét toàn bộ đỉnh trong ví dụ tốn \(O(n+m)\).
- **First improvement:** duyệt theo một thứ tự, nhận ngay move cải thiện đầu tiên. Xáo trộn thứ tự giúp giảm thiên lệch theo chỉ số.
- **Random proposal:** chọn ngẫu nhiên một move, chỉ nhận nếu nó cải thiện. Mỗi đề xuất rẻ, phù hợp với vòng lặp có ngân sách thời gian.

Với điều kiện chỉ nhận \(\Delta>0\), một lời giải là cực đại cục bộ theo lân cận nếu mọi move đều có \(\Delta\le0\). Chỉ thử một số move ngẫu nhiên mà chưa tìm thấy cải thiện **không đủ chứng minh** đã đạt cực đại cục bộ.

Ví dụ đang xét là một bẫy rõ ràng: tại \((0,0,1,1)\), lật bất kỳ đỉnh nào cũng có delta bằng \(-2\). Local search đơn đỉnh không thể bước đi, dù tồn tại trạng thái điểm 10. Bước xấu đi trước rồi tốt lên sau chính là động lực của simulated annealing.

## 5. Simulated annealing: chấp nhận bước xấu có kiểm soát

### 5.1. Quy tắc chấp nhận cho bài tối đa hóa

Với nhiệt độ \(T>0\), chấp nhận move theo xác suất:

\[
P(\text{nhận})=
\begin{cases}
1, & \Delta\ge0,\\
\exp(\Delta/T), & \Delta<0.
\end{cases}
\]

Khi \(\Delta<0\), số mũ âm, nên xác suất nằm giữa 0 và 1.

Ví dụ bước mất 2 điểm:

- \(T=2\): xác suất nhận là \(e^{-1}\approx0{,}368\).
- \(T=0{,}4\): xác suất nhận là \(e^{-5}\approx0{,}0067\).

Nhiệt độ cao cho phép khám phá rộng hơn; nhiệt độ thấp khiến hành vi gần giống local search. Tuy nhiên nhiệt độ quá cao có thể làm thuật toán đi gần như ngẫu nhiên, còn giảm quá nhanh khiến nó bị khóa sớm vào một vùng.

Sai dấu là lỗi nghiêm trọng: với bài tối đa hóa, không dùng \(\exp(-\Delta/T)\) cho delta âm, vì biểu thức đó lớn hơn 1.

### 5.2. Lịch giảm nhiệt

Một lịch hình học theo tiến độ chuẩn hóa \(s\in[0,1]\) là:

\[
T(s)=T_0\left(\frac{T_f}{T_0}\right)^s,
\qquad T_0>T_f>0.
\]

Có hai cách định nghĩa tiến độ:

- Theo số đề xuất: \(s=i/K\). Dễ tái lập nếu seed, dữ liệu và số bước cố định.
- Theo thời gian đã dùng: \(s=t/B\). Tận dụng thời gian tốt hơn, nhưng cùng seed vẫn có thể cho kết quả khác khi máy chạy nhanh chậm khác nhau.

Nhiệt độ nên phù hợp **đơn vị của delta**, không phải giá trị tuyệt đối của tổng điểm. Cộng một hằng số vào mọi điểm không đổi quyết định, còn nhân mọi trọng số với 100 đòi hỏi nhân nhiệt độ tương ứng nếu muốn giữ xác suất chấp nhận.

### 5.3. Ước lượng nhiệt độ ban đầu

Lấy mẫu một số move và ước lượng độ mất điểm điển hình \(d>0\) từ các move có delta âm. Muốn bước mất \(d\) điểm được nhận với xác suất \(p_0\), giải:

\[
p_0=e^{-d/T_0}
\quad\Longrightarrow\quad
T_0=-\frac{d}{\ln p_0}.
\]

Tương tự, chọn \(T_f=-d/\ln p_f\), trong đó \(0<p_f<p_0<1\). Chẳng hạn, \(p_0=0{,}8\) và \(p_f=0{,}01\) là điểm khởi đầu để thí nghiệm, không phải bộ tham số tối ưu cho mọi dữ liệu.

Nếu mẫu không có bước âm, cần giá trị dự phòng dương; không được chia cho 0 hoặc dùng \(T=0\). Trung bình có thể bị vài delta rất lớn kéo lệch; trung vị hoặc phân vị là lựa chọn khác khi phân bố lệch mạnh. Phân bố delta cũng thay đổi khi tìm kiếm, nên phép ước lượng ở đầu chỉ là xấp xỉ.

## 6. Vòng tìm kiếm hoàn chỉnh và restart

Khung tổng quát:

```text
best = một lời giải hợp lệ ban đầu
chia ngân sách thành các lượt restart
với mỗi lượt còn thời gian:
    current = một lời giải khởi tạo
    cập nhật best nếu current tốt hơn
    chọn T0, Tf
    trong khi còn ngân sách của lượt:
        chọn move
        tính delta trên current nhưng chưa sửa current
        tính nhiệt độ theo tiến độ
        nếu move được chấp nhận:
            áp dụng move
            current_score += delta
            nếu current tốt hơn best:
                lưu cả điểm lẫn trạng thái vào best
xuất best
```

**Random restart** bắt đầu một lần tìm kiếm mới từ trạng thái khác, nhưng giữ nghiệm tốt nhất toàn cục. Nó giúp phân tán rủi ro của khởi tạo xấu. Chia quá nhiều lượt làm mỗi lượt chưa kịp khai thác; chỉ một lượt lại có thể dành cả ngân sách cho một vùng kém.

**Reheating** tăng nhiệt trở lại trong cùng lượt tìm kiếm. Nó khác restart: reheating thường giữ trạng thái hiện tại; restart thay trạng thái khởi tạo. Không nên thêm cả hai cùng nhiều tham số trước khi có đường cơ sở đo được.

Một cách triển khai an toàn là tính delta mà chưa thay đổi dữ liệu. Nếu thiết kế phức tạp buộc phải sửa thử rồi mới đánh giá, cần hoàn tác đầy đủ khi từ chối: mảng chính, tổng điểm, bộ đếm và các cấu trúc phụ đều phải trở về như cũ.

## 7. Cài đặt tham khảo C++17

### 7.1. Hợp đồng dữ liệu minh họa

Chương trình dưới đây dùng đúng bài Max-Cut phía trên:

- \(1\le n\le 2\,000\), \(0\le m\le20\,000\).
- Đỉnh đánh số từ 1 đến \(n\); mỗi cạnh vô hướng được nhập một lần; không có cạnh khuyên; \(1\le w\le10^6\).
- Dòng đầu chứa `n m`, sau đó là `m` dòng `u v w`.
- Xuất một dòng điểm, rồi một dòng gồm \(n\) số 0/1. Đây là định dạng tự quy ước để học, không phải định dạng chung của mọi hệ thống chấm.

Tổng điểm không vượt \(2\cdot10^{10}\), nên dùng `long long`. Danh sách kề lưu mỗi cạnh hai lần chỉ để tính delta; hàm chấm dùng danh sách cạnh gốc để không đếm đôi.

Ngân sách tìm kiếm `0.6` giây và bốn restart trong code là giá trị minh họa. Thời gian này **không bao gồm** đọc dữ liệu và in kết quả. Khi nộp thực tế phải đặt ngân sách theo toàn bộ giới hạn của đề, chừa biên cho khởi tạo, kiểm tra và xuất; không có hằng số thời gian nào bảo đảm phù hợp mọi máy chấm.

```cpp
#include <bits/stdc++.h>
using namespace std;

using ll = long long;
using Clock = chrono::steady_clock;

struct Edge {
    int u, v;
    ll w;
};

struct AdjEdge {
    int to;
    ll w;
};

ll score(const vector<int>& x, const vector<Edge>& edges) {
    ll ans = 0;
    for (const auto& e : edges)
        if (x[e.u] != x[e.v]) ans += e.w;
    return ans;
}

ll deltaFlip(int v, const vector<int>& x,
             const vector<vector<AdjEdge>>& adj) {
    ll delta = 0;
    for (const auto& e : adj[v])
        delta += (x[v] == x[e.to] ? e.w : -e.w);
    return delta;
}

pair<ll, vector<int>> anneal(const vector<Edge>& edges,
                            const vector<vector<AdjEdge>>& adj,
                            double budgetSeconds, uint64_t seed) {
    int n = (int)adj.size(); // Hop dong: n >= 1.
    mt19937_64 rng(seed);
    uniform_int_distribution<int> vertex(0, n - 1);
    uniform_int_distribution<int> bit(0, 1);
    uniform_real_distribution<double> unit(0.0, 1.0);

    vector<int> best(n, 0); // Luon la mot nghiem hop le, diem bang 0.
    ll bestScore = 0;
    if (budgetSeconds <= 0) return {bestScore, best};

    ll totalWeight = 0;
    for (const auto& e : edges) totalWeight += e.w;
    double fallback = edges.empty() ? 1.0
                     : (double)totalWeight / edges.size();

    const int restarts = 4;
    auto begin = Clock::now();
    for (int r = 0; r < restarts; ++r) {
        auto phaseEnd = begin + chrono::duration_cast<Clock::duration>(
            chrono::duration<double>(budgetSeconds * (r + 1) / restarts));
        if (Clock::now() >= phaseEnd) continue;

        vector<int> x(n);
        for (int& b : x) b = bit(rng);
        ll currentScore = score(x, edges);
        if (currentScore > bestScore) {
            bestScore = currentScore;
            best = x;
        }

        double lossSum = 0;
        int lossCount = 0;
        for (int k = 0; k < 256; ++k) {
            ll d = deltaFlip(vertex(rng), x, adj);
            if (d < 0) {
                lossSum += -(double)d;
                ++lossCount;
            }
        }
        double loss = lossCount ? lossSum / lossCount : fallback;
        double T0 = -loss / log(0.8);
        double Tf = -loss / log(0.01);
        double logRatio = log(Tf / T0);
        auto phaseBegin = Clock::now();
        double span = chrono::duration<double>(phaseEnd - phaseBegin).count();
        if (span <= 0) continue;

        while (true) {
            auto now = Clock::now();
            if (now >= phaseEnd) break;
            double progress = chrono::duration<double>(now - phaseBegin).count()
                              / span;
            progress = clamp(progress, 0.0, 1.0);
            double T = T0 * exp(logRatio * progress);

            int v = vertex(rng);
            ll d = deltaFlip(v, x, adj);
            // unit trong [0, 1), nen u trong (0, 1]: log(u) luon xac dinh.
            double u = 1.0 - unit(rng);
            if (d >= 0 || log(u) < (double)d / T) {
                x[v] ^= 1;
                currentScore += d;
                if (currentScore > bestScore) {
                    bestScore = currentScore;
                    best = x;
                }
            }
        }
    }
    return {bestScore, best};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) return 0;
    vector<Edge> edges;
    edges.reserve(m);
    vector<vector<AdjEdge>> adj(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        ll w;
        cin >> u >> v >> w;
        --u; --v;
        edges.push_back({u, v, w});
        adj[u].push_back({v, w});
        adj[v].push_back({u, w});
    }

    auto result = anneal(edges, adj, 0.6, 123456789ULL);
    // Cham lai nghiem se xuat; khong dua vao bo dem tang dan de in diem.
    ll verifiedScore = score(result.second, edges);
    cout << verifiedScore << '\n';
    for (int i = 0; i < n; ++i)
        cout << result.second[i] << (i + 1 == n ? '\n' : ' ');
}
```

Thay vì trực tiếp tính \(e^{\Delta/T}\), code so sánh:

\[
\ln U < \Delta/T.
\]

Hai cách tương đương về quy tắc xác suất đối với \(\Delta<0\). Cách log tránh phải biểu diễn một xác suất cực nhỏ bằng phép lấy hàm mũ. `u` luôn dương để không gọi `log(0)`.

### 7.2. Độ phức tạp và giới hạn của bản tham khảo

Gọi \(R\) là số restart, \(P\) là tổng số đề xuất, \(v_i\) là đỉnh của đề xuất thứ \(i\), và \(B\) là số lần lưu nghiệm tốt nhất:

- Khởi tạo và chấm ban đầu: \(O(R(n+m))\).
- Đánh giá các đề xuất: \(O(\sum_{i=1}^{P}\deg(v_i))\), cộng chi phí lấy mẫu nhiệt độ.
- Mỗi lần `best = x` tốn \(O(n)\), nên tổng chi phí lưu là \(O(Bn)\), không phải \(O(B)\).
- Bộ nhớ: \(O(n+m)\).

Với cách chọn đỉnh đều ngẫu nhiên, bậc kỳ vọng của một đỉnh được đề xuất là \(2m/n\), nhưng một đề xuất riêng lẻ vẫn có thể gặp đỉnh bậc lớn. Không dùng giá trị trung bình để khẳng định một bước không bao giờ chậm.

Code ưu tiên rõ ràng: kiểm tra đồng hồ mỗi vòng và sao chép mảng khi phá kỷ lục. Nếu chúng chiếm phần lớn thời gian, có thể giảm tần suất kiểm tra giờ hoặc dùng cơ chế lưu/khôi phục trạng thái tốt nhất theo từng đợt. Mọi tối ưu như vậy phải tính cả nguy cơ quá giờ và độ phức tạp hoàn tác; đừng xóa bản lưu nghiệm tốt nhất để đổi lấy tốc độ.

Một bước đã bắt đầu có thể kết thúc sau mốc ngân sách, và pha khởi tạo/lấy mẫu cũng có chi phí. Vì vậy đồng hồ trong vòng lặp không thay thế được biên an toàn cho tổng thời gian chương trình.

## 8. Từ trạng thái luôn hợp lệ đến bài có ràng buộc

Trong Max-Cut minh họa, ta không cần sửa tính hợp lệ. Với bài phân công hoặc định tuyến, chọn một trong các chiến lược sau:

1. **Move bảo toàn hợp lệ:** chẳng hạn đổi hai đỉnh khác nhóm để giữ cân bằng. Cách này thường đơn giản hóa việc xuất kết quả.
2. **Sửa nghiệm sau move:** chỉ dùng khi biết rõ chi phí và tác động của bước sửa. Delta phải tính cả sửa nghiệm, không chỉ phép biến đổi ban đầu.
3. **Cho phép vi phạm trong tìm kiếm bằng hàm phạt:** tối đa hóa \(F(x)-\lambda V(x)\), với \(V\ge0\) đo mức vi phạm. Luôn lưu riêng nghiệm hợp lệ tốt nhất theo điểm thật.

Hàm phạt không tự biến một nghiệm vi phạm thành nghiệm được chấp nhận. \(\lambda\) quá nhỏ có thể làm thuật toán thích vi phạm; quá lớn có thể cản mọi bước đi hữu ích. Khi đổi \(\lambda\), điểm phạt đang lưu cũng cần được tính nhất quán. Nếu chưa có cách bảo đảm xuất hợp lệ, ưu tiên khởi tạo hợp lệ và move bảo toàn hợp lệ.

## 9. Kiểm thử trước khi tin vào điểm số

### 9.1. Kiểm tra tính đúng của cài đặt

Heuristic không bảo đảm tối ưu nhưng các phép tính của nó vẫn phải đúng. Có thể tự tạo các kiểm tra sau:

- **Đối chiếu delta:** với đồ thị nhỏ và trạng thái bất kỳ, tính \(a=F(x)\), tính delta, lật đỉnh rồi tính lại \(b\). Phải có \(b-a=\Delta\).
- **Lật hai lần:** trạng thái và điểm phải trở về như cũ.
- **Đối xứng hai nhóm:** thay mọi bit \(x_v\) bằng \(1-x_v\) không đổi điểm Max-Cut.
- **Đối chiếu điểm tăng dần:** trong bản debug, định kỳ chấm lại và so với biến `currentScore`.
- **Nghiệm lưu tốt nhất:** điểm tốt nhất không được giảm; điểm chấm lại trên bản lưu phải bằng điểm được ghi nhớ.
- **Vét cạn nhỏ:** với \(n\le20\), duyệt các mảng bit để biết tối ưu. Nếu heuristic trả điểm lớn hơn tối ưu thì có lỗi; trả thấp hơn tối ưu chưa đủ kết luận cài đặt sai.

Tập test nên gồm: một đỉnh không cạnh, nhiều đỉnh cô lập, một cạnh, tam giác, đồ thị hai phía, đồ thị thưa/dày, một đỉnh bậc rất lớn và trọng số chênh lệch mạnh. Với trọng số dương, đồ thị hai phía có thể cắt toàn bộ cạnh bằng một phân hoạch phù hợp, là mốc kiểm tra chất lượng hữu ích.

### 9.2. Đo chất lượng một cách công bằng

So sánh ít nhất ba đường cơ sở trên cùng bộ test và cùng ngân sách tổng:

1. Khởi tạo ngẫu nhiên và giữ nghiệm tốt nhất.
2. Local search với nhiều restart.
3. Simulated annealing với cùng kiểu khởi tạo và move.

Khi đổi một yếu tố, giữ các yếu tố khác cố định. Thử nhiều seed được ghi lại; báo cả trung bình, trung vị và trường hợp kém, không chỉ seed thắng lớn. Với vòng lặp theo thời gian, seed cố định giúp tái hiện chuỗi ngẫu nhiên ban đầu nhưng không bảo đảm tái hiện toàn bộ lần chạy; khi cần gỡ lỗi, dùng số đề xuất cố định.

Các số đo hữu ích:

| Số đo | Dùng để phát hiện |
|---|---|
| Điểm tốt nhất theo thời gian | Cải thiện đến sớm hay chỉ xuất hiện sát cuối |
| Số đề xuất mỗi giây | Chi phí delta, đồng hồ, sao chép và cấu trúc dữ liệu |
| Tỷ lệ nhận bước âm | Nhiệt độ có quá nóng hoặc quá lạnh không |
| Tỷ lệ đề xuất hợp lệ | Lân cận có lãng phí phần lớn ngân sách không |
| Điểm theo từng seed/test | Mức ổn định và nhóm dữ liệu bị yếu |

Tỷ lệ chấp nhận cao không đồng nghĩa nghiệm tốt hơn. Chấp nhận toàn bộ bước đi rất nhanh vẫn có thể kém local search đơn giản. Chỉ giữ một thay đổi khi nó giúp mục tiêu chấm điểm trong ngân sách thực tế.

Nếu có thể, tách test dùng chỉnh tham số khỏi test dùng đánh giá cuối. Không đổi nhiều lịch nhiệt, tỷ lệ move và số restart cùng lúc rồi kết luận rằng simulated annealing là nguyên nhân cải thiện.

## 10. Lỗi thường gặp và thứ tự cải tiến

| Hiện tượng | Nguyên nhân nên kiểm tra trước |
|---|---|
| Điểm được báo cao nhưng lời giải bị chấm thấp | Đếm đôi cạnh, delta sai hoặc bản lưu khác trạng thái được chấm |
| Trạng thái hiện tại tốt rồi cuối cùng kém | Không lưu nghiệm tốt nhất tách khỏi trạng thái hiện tại |
| Hầu như không nhận bước xấu từ đầu | Sai dấu, nhiệt độ quá thấp hoặc thang nhiệt không khớp delta |
| Chạy gần như ngẫu nhiên tới cuối | Nhiệt độ cuối còn quá cao hoặc lịch nhiệt dùng sai tiến độ |
| Chỉ tốt trên một seed | Đánh giá quá ít lần, khởi tạo thiên lệch hoặc tham số quá khớp test |
| Quá thời gian dù có đồng hồ | Chưa tính khởi tạo, lần chấm cuối, in kết quả hoặc một move rất đắt |
| Nghiệm vi phạm được lưu làm tốt nhất | Nhầm điểm phạt với điểm thật, thiếu kho lưu nghiệm hợp lệ |

Thứ tự cải tiến nên là:

1. Làm đúng hàm chấm, delta và tính hợp lệ.
2. Có khởi tạo và local search làm đường cơ sở.
3. Giảm chi phí của move đang dùng.
4. Thêm simulated annealing với ít tham số, đo bằng nhiều seed.
5. Nếu vẫn mắc bẫy có cấu trúc, thử lân cận mới hoặc kết hợp nhiều loại move.

Trong ví dụ bốn đỉnh, move đổi nhóm đồng thời đỉnh 1 và 3 vượt trực tiếp từ điểm 8 lên 10. Điều này minh họa một nguyên tắc quan trọng: **thiết kế lân cận tốt đôi khi đáng giá hơn chỉnh nhiệt độ rất kỹ**. Nhưng delta của move nhiều thành phần phải xử lý đúng tương tác giữa chúng; không cộng delta của từng đỉnh trên cùng trạng thái cũ một cách máy móc.

## 11. Bài tập tự thực hành

### Đề bài

1. Với đồ thị sáu cạnh trong bài, tính delta của cả bốn đỉnh tại \((0,0,1,1)\). Giải thích vì sao local search nhận bước cải thiện nghiêm ngặt không đi tiếp được.
2. Muốn nhận một bước mất 5 điểm với xác suất 0,2, cần nhiệt độ bao nhiêu?
3. Đề xuất move cho biến thể bắt buộc hai nhóm có số đỉnh bằng nhau. Vì sao move lật một đỉnh không dùng được?
4. Thiết kế thí nghiệm so sánh bốn restart ngắn với một lượt dài, tổng thời gian bằng nhau. Những gì cần giữ cố định và cần ghi lại?

### Tự đối chiếu

1. Bốn delta đều bằng \(-2\). Mỗi đỉnh có cạnh cùng nhóm trọng số 2 và tổng cạnh khác nhóm trọng số 4. Dù vậy, hai lần lật liên tiếp có thể đi qua điểm 6 để tới điểm 10.
2. \(T=-5/\ln(0{,}2)\approx3{,}107\). Đây là nhiệt độ ứng với mức mất cụ thể, không phải bảo đảm về chất lượng nghiệm cuối.
3. Chọn hai đỉnh khác nhóm rồi đổi nhóm đồng thời; nếu ban đầu cân bằng thì vẫn cân bằng. Delta phải tính cạnh nối hai đỉnh đúng một lần và chú ý cạnh này vẫn là cạnh cắt sau khi đổi cả hai đầu.
4. Giữ bộ test, tổng ngân sách, cách khởi tạo, tập seed và các loại move cố định; ghi điểm theo test/seed, thời gian và tốc độ đề xuất. Lịch nhiệt mỗi lượt cần được công bố rõ để biết đang so sánh cấu hình nào.

## Kết luận

Một heuristic đáng tin bắt đầu từ lời giải hợp lệ, hàm điểm đúng và move có delta rẻ. Local search khai thác vùng đang đứng; simulated annealing thêm khả năng đi qua bước xấu với xác suất giảm dần; restart phân tán rủi ro khởi tạo. Kết quả cần được lưu riêng, kiểm tra lại trước khi xuất và đánh giá trên nhiều lần chạy trong đúng giới hạn thời gian, bộ nhớ của bài chấm điểm.
