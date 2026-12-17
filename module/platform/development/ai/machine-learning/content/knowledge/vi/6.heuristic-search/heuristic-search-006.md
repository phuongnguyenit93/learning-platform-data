# Beam search và kiểm soát độ rộng không gian tìm kiếm

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả **beam search** như một chiến lược tìm kiếm theo tầng, chỉ giữ một số lượng giới hạn trạng thái/đường đi có triển vọng tại mỗi tầng.
2. Phân biệt **beam width**, hệ số phân nhánh, độ sâu tìm kiếm, hàm heuristic và hàm chấm điểm trạng thái.
3. Thực hiện từng vòng của beam search, giải thích trạng thái nào bị loại và vì sao lời giải tối ưu có thể mất ngay ở một tầng trung gian.
4. Ước lượng chi phí thời gian, bộ nhớ; thiết kế các cách kiểm soát độ rộng theo ngân sách tính toán và yêu cầu chất lượng.
5. Cài đặt một phiên bản beam search cơ bản, đo số trạng thái đã mở rộng, so sánh kết quả với các độ rộng khác nhau và nhận diện lỗi thường gặp.

Bài thuộc phần **Tìm kiếm heuristic** của module **AI_MACHINE_LEARNING**. Trong các bài toán thực tế, có những nhiệm vụ phù hợp với suy luận và tìm kiếm hơn là huấn luyện mô hình phân loại/hồi quy: tìm lộ trình có ràng buộc, ghép các bước lập kế hoạch, sắp thứ tự hành động hoặc xây dựng chuỗi quyết định. Heuristic có thể được thiết kế bằng tri thức miền hoặc ước lượng từ dữ liệu; beam search dùng điểm số đó để giới hạn số phương án cần theo dõi.

## 1. Từ cây tìm kiếm bùng nổ đến beam search

Một **bài toán tìm kiếm** có thể được mô tả bởi:

- **Trạng thái** \`s\`: thông tin cần có để quyết định bước tiếp theo.
- **Trạng thái đầu** \`s_start\` và **điều kiện đích** \`is_goal(s)\`.
- **Phép chuyển** \`successors(s)\`: những trạng thái đạt được sau một hành động hợp lệ.
- **Chi phí** \`c(s,a,s')\` (nếu có): thời gian, quãng đường, tiền hoặc mức phạt khi chuyển từ \`s\` sang \`s'\`.
- **Độ sâu** \`d\`: số hành động đã đi từ trạng thái đầu.
- **Điểm ưu tiên** \`score(path)\`: đánh giá một đường đi hiện tại có đáng tiếp tục khám phá hay không.

Nếu trung bình mỗi trạng thái sinh \`b\` trạng thái kế tiếp và độ sâu cần duyệt là \`d\`, cây đầy đủ có thể chứa xấp xỉ

\[
1+b+b^2+\cdots+b^d
=\frac{b^{d+1}-1}{b-1}\quad (b\ne1).
\]

Ví dụ, mỗi bước có 10 lựa chọn và cần quyết định 8 bước thì chỉ riêng tầng cuối đã có \`10^8\` chuỗi ứng viên trước khi xét trạng thái trùng hoặc ràng buộc. Không phải ứng dụng nào cũng đủ thời gian/bộ nhớ để xét tất cả.

**Beam search** giải quyết vấn đề ngân sách bằng cách giữ lại tối đa \`B\` ứng viên được đánh giá tốt nhất tại **mỗi tầng**, rồi chỉ mở rộng những ứng viên này:

~~~mermaid
flowchart TD
    S["Trạng thái đầu S"] --> A["Ứng viên A"]
    S --> B["Ứng viên B"]
    S --> C["Ứng viên C"]
    A --> AA["Các bước tiếp theo từ A"]
    B --> BB["Các bước tiếp theo từ B"]
    C -. "Nếu nằm ngoài beam" .-> X["Nhánh bị cắt, không mở rộng"]
~~~

Ở ví dụ minh họa trên, nếu beam width bằng 2 và A, B được ưu tiên hơn C, nhánh C bị loại khỏi phần tìm kiếm tiếp theo. **Bị loại không có nghĩa là đã được chứng minh kém hơn về kết quả cuối cùng**; đó là sự đánh đổi giữa ngân sách và mức độ khám phá.

## 2. Beam width và quy tắc chọn trạng thái

Ký hiệu \(\mathcal B_t\) là tập các đường đi đang được giữ ở độ sâu \(t\), và \(\operatorname{Succ}(\mathcal B_t)\) là tập các đường đi được mở rộng từ beam hiện tại. Với các ứng viên chưa phải đích:

\[
\mathcal B_{t+1}
=\operatorname{TopB}_{\text{điểm tốt nhất}}
\bigl(\operatorname{Succ}(\mathcal B_t)\bigr).
\]

\(\operatorname{TopB}\) chỉ giữ **tối đa \(B\)** ứng viên sau khi áp dụng ràng buộc, loại những đường không hợp lệ và xử lý trùng lặp nếu cần. Với bài toán **tối thiểu hóa**, “tốt nhất” thường là điểm *nhỏ nhất*; với bài toán tối đa hóa điểm thưởng, thường là điểm *lớn nhất*. Phải ghi rõ quy ước.

Các lựa chọn điển hình:

| Thành phần | Ý nghĩa | Tác động |
|---|---|---|
| \`B = 1\` | Mỗi tầng chỉ giữ một ứng viên đang được ưu tiên nhất | Tìm kiếm tham lam theo tầng, nhanh nhưng dễ mắc kẹt |
| \`B > 1\` | Giữ nhiều phương án song song | Có khả năng cứu nhánh tốt bị xếp thứ hai, thứ ba |
| \`B\` lớn | Duy trì nhiều ứng viên gần với tìm kiếm đầy đủ hơn | Tăng chi phí thời gian, bộ nhớ, số lần đánh giá |
| \`b\` lớn | Mỗi ứng viên có nhiều bước tiếp theo | Tập ứng viên trước khi cắt có thể tăng đến \`B × b\` mỗi tầng |
| Heuristic tốt | Xếp phương án hứa hẹn lên cao | Giảm khả năng loại nhầm lời giải tốt |
| Heuristic yếu hoặc lệch | Chọn sai nhánh ở tầng sớm | Tăng nguy cơ bỏ qua đường đi tối ưu bất kể cách lưu kết quả |

**Beam width \(B\) là giới hạn số trạng thái được giữ**, không phải “số bước” hay “số trạng thái từng được sinh ra”. Trong một vòng, chương trình vẫn có thể phải tạo, chấm điểm và tạm giữ đến \(B\,b\) ứng viên **trước khi cắt**. Nếu sinh lần lượt kết hợp cấu trúc top-\(B\), bộ nhớ tạm có thể giảm nhưng phải triển khai cẩn thận.

## 3. Chọn heuristic và hàm chấm điểm

Trong bài toán tìm đường có chi phí không âm, một lựa chọn là:

\[
\boxed{f(n)=g(n)+h(n)}
\]

trong đó:

- \(g(n)\): chi phí **đã trả** từ điểm xuất phát đến \(n\).
- \(h(n)\): ước lượng chi phí **còn lại** từ \(n\) đến đích.
- \(f(n)\): điểm ước lượng tổng chi phí; chọn điểm **nhỏ**.

Ví dụ, trong bản đồ đường đi, \(g\) là tổng thời gian đã di chuyển và \(h\) có thể là một cận dưới dựa trên khoảng cách và vận tốc tối đa. Nếu dùng \(h(n)=0\) cho mọi \(n\), thuật toán vẫn chạy được nhưng chỉ xếp theo chi phí đã đi.

Không phải bài toán nào cũng dùng \(g+h\). Trong sinh chuỗi, điểm có thể là **tổng log-xác suất** của các token; trong lập kế hoạch, điểm có thể kết hợp chi phí, mức vi phạm ràng buộc, độ phù hợp và rủi ro. Một cách phổ biến khi sinh chuỗi là tối đa hóa:

\[
\operatorname{score}(y_{1:t})
=\sum_{i=1}^{t}\log P(y_i\mid y_{1:i-1},x).
\]

Tổng log-xác suất thường thiên về chuỗi ngắn do mỗi hạng log-xác suất không dương. Có thể cân nhắc **chuẩn hóa theo độ dài** hoặc điểm phạt/phần thưởng khác, nhưng phải xác định quy tắc và kiểm chứng trên dữ liệu phù hợp. Cách chấm điểm không tương đương mặc định giữa hai ứng dụng.

**Heuristic admissible** nghĩa là không ước lượng chi phí còn lại lớn hơn chi phí tối ưu thực sự, khi bài toán đang tối thiểu hóa chi phí. Tính chất này có vai trò trong điều kiện đảm bảo của một số thuật toán như A*, nhưng **không làm beam search trở thành thuật toán tối ưu**: cắt nhánh theo beam width vẫn có thể loại mất lời giải tốt nhất.

## 4. Quy trình beam search theo từng tầng

Giả sử ta dùng điểm nhỏ là tốt, beam width cố định \`B\` và giới hạn độ sâu \`D\`.

1. **Khởi tạo:** beam chứa đường đi từ trạng thái đầu; chi phí đã đi bằng 0.
2. **Kiểm tra đích:** nếu gặp đường đi hoàn chỉnh thỏa mục tiêu, lưu vào một tập kết quả (tùy biến thể) và không nhất thiết mở rộng thêm.
3. **Mở rộng:** từ từng đường đi chưa đạt đích trong beam, sinh các bước tiếp theo hợp lệ.
4. **Loại ứng viên không hợp lệ:** kiểm tra ràng buộc, trạng thái lặp trên đường đi, đường dẫn không thể hoàn thành hoặc quy tắc chuyên môn.
5. **Chấm điểm:** tính \`g\`, \`h\` (hoặc điểm khác) cho từng ứng viên; dùng quy tắc phá hòa điểm cố định để tái lập.
6. **Cắt beam:** giữ tối đa \`B\` đường đi được chấm tốt nhất làm beam của tầng tiếp theo.
7. **Dừng:** khi hết ứng viên, hết độ sâu/ngân sách, hoặc đạt tiêu chí dừng đã thiết kế; trả lời giải tốt nhất được tìm thấy hoặc thông báo chưa tìm thấy.

~~~text
beam = {đường đi bắt đầu tại S}
best_goal = không có

for t = 1..D:
    candidates = []
    for mỗi đường đi chưa hoàn thành trong beam:
        for bước hợp lệ kế tiếp:
            extended = đường đi sau khi thêm bước mới
            if extended là lời giải:
                cập nhật best_goal nếu tốt hơn
            else:
                candidates.append(extended)

    beam = B ứng viên tốt nhất trong candidates
    if beam rỗng: break

return best_goal hoặc "không tìm thấy trong ngân sách"
~~~

Đây là biến thể **lưu riêng lời giải hoàn chỉnh** để một lời giải đã tìm thấy không bị mất khi cắt beam ở vòng sau. Một số hiện thực khác giữ chuỗi đã hoàn tất trong beam hoặc dùng điều kiện dừng sớm; cần mô tả rõ vì chúng có thể cho kết quả khác nhau trên cùng một dữ liệu. Việc gặp **một** đích chưa chứng minh đó là đích có chi phí thấp nhất nếu vẫn còn nhánh chưa khảo sát.

## 5. Ví dụ tính tay: beam nhỏ bỏ lỡ phương án tối ưu

Xét đồ thị có hướng sau, các số trên cạnh là **chi phí không âm**:

~~~mermaid
flowchart TD
    S(("S")) -->|"1"| A(("A"))
    S -->|"2"| B(("B"))
    S -->|"3"| C(("C"))
    A -->|"9"| GA(("GA - đích"))
    B -->|"5"| GB(("GB - đích"))
    C -->|"1"| GC(("GC - đích"))
~~~

Ba đích \`GA\`, \`GB\`, \`GC\` đều hợp lệ. Mỗi đường đi gồm hai cạnh, không có vòng lặp. Dùng \(\,h(n)=0\,\) tại mọi trạng thái nên \(\,f(n)=g(n)\) và chọn điểm **nhỏ nhất**. Đây còn là heuristic admissible khi mọi chi phí cạnh không âm.

**Tầng 1:** Mở rộng S:

| Ứng viên | \(g\) | \(h\) | \(f=g+h\) |
|---|---:|---:|---:|
| S → A | 1 | 0 | 1 |
| S → B | 2 | 0 | 2 |
| S → C | 3 | 0 | 3 |

- \`B=1\`: giữ S → A; loại B, C.
- \`B=2\`: giữ S → A và S → B; loại C.
- \`B=3\`: giữ cả A, B, C.

**Tầng 2:** Mở rộng các nhánh đã giữ. Mỗi nhánh đi đến một đích:

| Đường đi hoàn chỉnh | Tổng chi phí \(g\) |
|---|---:|
| S → A → GA | \(1+9=10\) |
| S → B → GB | \(2+5=7\) |
| S → C → GC | \(3+1=4\) |

Kết quả phụ thuộc vào độ rộng đã chọn:

| Beam width | Nhánh còn sống sau tầng 1 | Chi phí tốt nhất tìm được |
|---|---|---:|
| 1 | A | 10 |
| 2 | A, B | 7 |
| 3 | A, B, C | **4** |

**Lời giải tối ưu toàn cục là S → C → GC với chi phí 4.** Mặc dù C có chi phí tạm thời cao hơn ở tầng 1, tổng chi phí cuối cùng lại thấp nhất. Khi \`B=2\`, thuật toán không bao giờ mở rộng C nên không thể tìm ra lời giải này.

Điều cần rút ra:

- Cắt một nhánh ở độ sâu hiện tại **không chứng minh** nhánh ấy dẫn đến đích kém hơn.
- Tăng \`B\` trong ví dụ này cải thiện kết quả; **không có định lý nói rằng mọi bài toán và mọi quy tắc dừng đều cải thiện đơn điệu** khi tăng \`B\`.
- Dù \(h=0\) là admissible, beam search vẫn có thể mất tối ưu vì cắt nhánh. A* hoặc Dijkstra với những giả định và cách triển khai phù hợp có các đảm bảo khác vì không giới hạn frontier theo \`B\` như thế.

## 6. Cài đặt Python tối giản, có thể chạy độc lập

Ví dụ sử dụng thư viện chuẩn Python để dễ quan sát ảnh hưởng của beam width, giới hạn độ sâu và số đường đi đã mở rộng. Đây là **tìm kiếm trong cây đường đi** trên một đồ thị nhỏ; với đồ thị lớn, cần chiến lược xử lý trạng thái trùng lặp riêng.

~~~python
from dataclasses import dataclass

GRAPH = {
    "S": [("A", 1), ("B", 2), ("C", 3)],
    "A": [("GA", 9)],
    "B": [("GB", 5)],
    "C": [("GC", 1)],
    "GA": [],
    "GB": [],
    "GC": [],
}
GOALS = {"GA", "GB", "GC"}
HEURISTIC = {state: 0.0 for state in GRAPH}  # h=0, tối thiểu hóa


@dataclass(frozen=True)
class Path:
    states: tuple[str, ...]
    cost: float

    @property
    def last(self):
        return self.states[-1]


def beam_search(graph, start, goals, heuristic, width, max_depth):
    if width < 1 or max_depth < 0:
        raise ValueError("width >= 1 và max_depth >= 0")
    beam = [Path((start,), 0.0)]
    best_goal = beam[0] if start in goals else None
    generated = 0
    expanded = 0
    max_candidates = 0

    # Mỗi vòng mở rộng tối đa một cạnh.
    for depth in range(1, max_depth + 1):
        candidates = []
        for path in beam:
            if path.last in goals:
                continue
            expanded += 1
            for next_state, edge_cost in graph.get(path.last, []):
                if edge_cost < 0:
                    raise ValueError("Ví dụ chỉ dùng chi phí cạnh không âm")
                if next_state in path.states:
                    continue  # tránh vòng trên chính đường đang xét
                new_path = Path(path.states + (next_state,),
                                path.cost + edge_cost)
                generated += 1
                if next_state in goals:
                    if best_goal is None or new_path.cost < best_goal.cost:
                        best_goal = new_path
                else:
                    candidates.append(new_path)

        max_candidates = max(max_candidates, len(candidates))
        # Với bài toán minimization: f = g + h; phá hòa theo đường đi.
        candidates.sort(
            key=lambda path: (
                path.cost + heuristic[path.last],
                path.cost,
                path.states,
            )
        )
        beam = candidates[:width]
        print(
            f"depth={depth}, beam="
            f"{[(p.states, p.cost) for p in beam]}"
        )
        if not beam:
            break

    return best_goal, {
        "generated": generated,
        "expanded": expanded,
        "max_candidates": max_candidates,
    }


for width in (1, 2, 3):
    print(f"\nBEAM WIDTH={width}")
    best, stats = beam_search(
        GRAPH, "S", GOALS, HEURISTIC,
        width=width,
        max_depth=2,
    )
    print("best:", None if best is None else (best.states, best.cost))
    print("stats:", stats)
~~~

Các kết quả \`best\` theo thứ tự \`width=1,2,3\` là:

~~~text
(('S', 'A', 'GA'), 10.0)
(('S', 'B', 'GB'), 7.0)
(('S', 'C', 'GC'), 4.0)
~~~

Chương trình giữ riêng lời giải đích tốt nhất nên **không tiếp tục mở rộng đích**. Nếu tất cả ứng viên mở rộng tại một tầng đều là đích, beam chưa hoàn thành trở thành rỗng và vòng lặp dừng; kết quả vẫn được trả về từ \`best_goal\`. Cách đếm \`generated\` bao gồm cả đích đã sinh, trong khi \`max_candidates\` chỉ đếm ứng viên chưa hoàn thành trước khi cắt.

Đây là minh họa thuật toán, chưa phải hệ thống tìm đường hoàn chỉnh: chưa kiểm tra tập đóng toàn cục, chi phí cạnh động, ngưỡng thời gian thực hay chiến lược chọn heuristic tối ưu cho dữ liệu ngoài ví dụ.

## 7. Chi phí thời gian và bộ nhớ

Gọi:

- \(B\): beam width tối đa.
- \(b\): hệ số phân nhánh tối đa của mỗi trạng thái.
- \(d\): số tầng được mở rộng.
- \(C_{\mathrm{score}}\): chi phí tính điểm một ứng viên.

Sau tầng đầu, mỗi vòng mở rộng tối đa \(B\) trạng thái và có tối đa \(B b\) ứng viên mới. Với cách triển khai **sinh tất cả rồi sắp xếp đầy đủ**, ước lượng chi phí ở mỗi tầng là:

\[
O\bigl(Bb\,C_{\mathrm{score}}+Bb\log(Bb)\bigr).
\]

Vì vậy, qua \(d\) tầng:

\[
\boxed{T=O\bigl(d\,[Bb\,C_{\mathrm{score}}+Bb\log(Bb)]\bigr)}
\]

nếu mỗi vòng có thể xử lý đầy đủ số ứng viên và chi phí thao tác trên đường đi được tính riêng hoặc xem là hằng số. Nếu dùng heap chỉ giữ top-\(B\), chi phí chọn có thể giảm so với sắp xếp toàn bộ khi số ứng viên lớn; nếu gọi mô hình lớn để chấm điểm, chính \(C_{\mathrm{score}}\) có thể áp đảo.

Về bộ nhớ:

- Beam đang giữ tối đa \(B\) ứng viên chưa hoàn chỉnh.
- **Danh sách ứng viên tạm** có thể lên tới \(B b\); do đó bộ nhớ trạng thái cốt lõi là \(O(Bb)\) trong cách sinh toàn bộ.
- Nếu **sao chép toàn bộ đường đi** dài đến \(d\) như mã minh họa, từng ứng viên còn mang một tuple độ dài \(O(d)\): bộ nhớ thực tế có thể lên tới \(O(Bbd)\) đơn vị lưu trạng thái cho pool tạm, chưa tính đồ thị đầu vào.
- Nếu lưu **con trỏ cha** hoặc cấu trúc đường đi chia sẻ phần chung, và dùng phương pháp chọn top-\(B\) thích hợp, bộ nhớ cho đại diện đường đi có thể giảm; còn bảng visited toàn cục có thể tăng theo **tổng số trạng thái đã gặp**, không bị giới hạn đơn thuần bởi \(B\).

Không nên quảng bá “beam search chỉ tốn \(O(B)\) bộ nhớ” như một định luật chung: nhận định ấy chỉ phản ánh số ứng viên **được giữ sau mỗi lần cắt** và bỏ qua các cấu trúc phụ.

### Ví dụ kích thước

Giả sử \(B=20\), \(b=50\), cần mở rộng \(d=10\) tầng. Mỗi tầng có thể sinh khoảng \(20\times50=1.000\) ứng viên trước khi chọn tối đa 20 đường đi. Nếu cùng bài toán mà tăng \`B\` từ 20 lên 100, lượng mở rộng có thể tăng xấp xỉ năm lần, **nếu** hệ số phân nhánh và chi phí chấm điểm không thay đổi. Đây là ước lượng theo giới hạn tối đa, không phải số đo thời gian chạy thực tế.

## 8. Chọn và kiểm soát beam width trong thực tế

### A. Bề rộng cố định và ngân sách tài nguyên

Bắt đầu từ một \`B\` nhỏ để tạo baseline, ví dụ \`B=1, 2, 4, 8, 16\`. Với mỗi giá trị, ghi:

| Đại lượng | Cách đo | Ý nghĩa |
|---|---|---|
| Chất lượng lời giải | Tổng chi phí tốt nhất, mức vi phạm ràng buộc hoặc chất lượng chuỗi | Beam rộng hơn có giúp kết quả hữu ích hơn không? |
| Tỷ lệ tìm thấy đích | Phần trăm tác vụ có lời giải hợp lệ trong giới hạn | Beam nhỏ có cắt mất mọi đường hợp lệ không? |
| Độ trễ | Median và p95 thời gian cho mỗi truy vấn | Có đáp ứng giới hạn của sản phẩm không? |
| Số trạng thái sinh/mở rộng | \`generated\`, \`expanded\` | Công tìm kiếm thực tế |
| Bộ nhớ cực đại | Số ứng viên tạm, RAM nếu có đo | Hệ thống có đủ tài nguyên không? |
| Tính ổn định | So sánh nhiều bộ đề, nhiều seed nếu có yếu tố ngẫu nhiên | Có phụ thuộc quá mức vào một tình huống không? |

Chọn \`B\` dựa trên **đường đánh đổi chất lượng–chi phí**, không chỉ lấy giá trị lớn nhất phần cứng cho phép. Nếu tăng beam gấp đôi mà chất lượng hầu như không đổi, ngân sách thêm có thể phù hợp hơn với việc cải thiện heuristic hoặc ràng buộc.

### B. Beam width thay đổi theo tầng

Có thể đặt \(B_t\) theo tầng, ví dụ:

- Giữ beam lớn hơn ở các tầng đầu nếu nhánh sai rất khó khôi phục.
- Giảm beam khi gần giới hạn thời gian hoặc độ sâu.
- Tăng beam tạm thời khi nhiều ứng viên có điểm gần bằng nhau và còn đủ ngân sách.

**Không có lịch \(B_t\) đúng cho mọi bài toán.** Giảm beam ở tầng sớm có thể loại nhánh chưa bộc lộ tiềm năng; tăng beam muộn không khôi phục được đường đi đã bị loại. Mọi biến thể cần đo trên tập bài toán đại diện.

Một công thức kiểm soát cứng cho ứng dụng bị giới hạn bộ nhớ có thể là:

\[
B_t\le
\min\left(B_{\max},
\left\lfloor\frac{M_{\mathrm{budget}}}{\widehat m_{\mathrm{candidate}}}\right\rfloor\right),
\]

trong đó \(M_{\mathrm{budget}}\) là bộ nhớ được phân bổ cho các trạng thái được giữ, còn \(\widehat m_{\mathrm{candidate}}\) là ước lượng bộ nhớ **cho một trạng thái được giữ**. Cách này mới kiểm soát phần beam sau khi cắt; muốn không vượt trần bộ nhớ tổng cần tính **pool \(B_tb\)**, cấu trúc đường đi, bộ đệm chấm điểm và bộ nhớ mô hình.

### C. Chọn theo ngưỡng điểm, kèm trần cứng

Giả sử điểm nhỏ là tốt, ứng viên tốt nhất ở tầng có điểm \(f_{\min}\). Ta có thể xét giữ thêm những ứng viên thỏa:

\[
f(n)\le f_{\min}+\delta,\qquad
|\mathcal B_t|\le B_{\max}.
\]

Đây là **beam theo khoảng điểm**. \(\delta\) phải phù hợp với đơn vị của hàm điểm, có thể thay đổi nếu đổi bài toán hoặc độ dài đường đi. Tại các tầng có nhiều ứng viên gần bằng nhau, số lượng vẫn phải bị chặn bởi \(B_{\max}\); tại tầng có điểm số phân tán mạnh, beam có thể rất hẹp.

### D. Duy trì đa dạng thay vì giữ nhiều bản sao gần giống

Một beam rộng nhưng các ứng viên gần giống nhau có thể khám phá **ít phương án thực sự khác biệt**. Các cách giảm vấn đề này:

- Chuẩn hóa trạng thái và khử ứng viên trùng khi hai đường đi biểu diễn cùng một trạng thái có điều kiện tương đương.
- Giữ quota cho các nhóm chiến lược/hướng đi khác nhau, rồi phân bổ phần beam còn lại theo điểm.
- Phạt những ứng viên quá giống nhau hoặc dùng **diverse beam search** trong bài toán sinh chuỗi.

Cần thận trọng: hai đường đi đến cùng trạng thái không luôn tương đương nếu chi phí đã đi, thời gian, tài nguyên còn lại hay lịch sử hành động ảnh hưởng khả năng mở rộng. Nếu chỉ giữ một đường, quy tắc loại trùng phải bảo đảm đường được giữ **không kém** đường bị loại theo các đại lượng quan trọng.

### E. Kết hợp beam width với các giới hạn khác

Độ rộng không phải nút điều khiển duy nhất:

- Giới hạn **độ sâu tối đa** hoặc số bước lập kế hoạch.
- Giới hạn số trạng thái **được sinh và mở rộng**.
- Giới hạn thời gian thực thi và bộ nhớ.
- Cắt các bước vi phạm **ràng buộc cứng** trước khi chấm heuristic.
- Giới hạn số hành động đầu ra từ mỗi trạng thái nếu có quy tắc sàng lọc có cơ sở.

Giới hạn quá chặt có thể khiến thuật toán trả “chưa tìm thấy” dù đường đi hợp lệ có tồn tại. Kết quả đó phải được trình bày là **không tìm thấy trong ngân sách**, không kết luận bài toán vô nghiệm.

## 9. So sánh beam search với các chiến lược quen thuộc

| Chiến lược | Duy trì trạng thái như thế nào? | Điểm mạnh | Giới hạn tiêu biểu |
|---|---|---|---|
| **Greedy theo heuristic** | Đi theo lựa chọn cục bộ tốt nhất, ít hoặc không giữ phương án thay thế | Đơn giản, thường nhanh | Dễ bỏ lỡ nhánh tốt hơn |
| **Beam search, \(B=1\)** | Giữ một đường đi ưu tiên tại mỗi tầng | Tương tự greedy trong cơ chế cắt theo tầng | Không quay lại nhánh đã loại |
| **Beam search, \(B>1\)** | Giữ tối đa \(B\) đường đi tốt nhất mỗi tầng | Kiểm soát ngân sách, mở rộng nhiều hướng | Không đảm bảo đầy đủ/tối ưu nói chung |
| **Breadth-first search (BFS)** | Duyệt lần lượt tất cả trạng thái theo độ sâu | Đầy đủ với không gian phân nhánh hữu hạn và có lời giải ở độ sâu hữu hạn; tối ưu số bước khi mỗi cạnh có cùng chi phí | Tốn bộ nhớ khi độ sâu/nhánh lớn |
| **Uniform-cost search / Dijkstra** | Lấy trạng thái có chi phí \(g\) nhỏ nhất từ hàng đợi ưu tiên | Tìm chi phí thấp nhất dưới các giả định phù hợp, đặc biệt chi phí cạnh không âm | Có thể mở rộng nhiều trạng thái |
| **A*** | Ưu tiên \(g+h\) trên frontier, không giới hạn cố định \(B\) trạng thái mỗi tầng | Có thể đầy đủ và tối ưu khi đáp ứng điều kiện về heuristic, chi phí và cách thực hiện | Frontier có thể tốn bộ nhớ |

Với \`B=1\`, beam search giống greedy **theo quy tắc chấm điểm đã chọn**, nhưng không đồng nhất với mọi cách gọi “greedy best-first search”: một số thuật toán greedy có hàng đợi ưu tiên toàn cục và vẫn giữ các nhánh để quay lại. Hãy so sánh theo **quy tắc chọn frontier** chứ không chỉ theo tên.

**Điểm khác biệt quyết định với A*:** A* không loại một nút chỉ vì có hơn \(B\) nút khác có điểm tốt hơn trên cùng tầng. Vì vậy, heuristic admissible trong một mô hình tìm kiếm thích hợp có thể góp phần đảm bảo tối ưu của A*, còn beam search đã **hy sinh đảm bảo** đó để đổi lấy giới hạn tài nguyên. Không được nói A* luôn chạy nhanh hơn hoặc “tốt hơn trên mọi bài toán”; lựa chọn tùy yêu cầu chất lượng và ngân sách.

## 10. Các rủi ro khi triển khai

### Heuristic lệch mục tiêu

Nếu mục tiêu là tổng thời gian hoàn thành kế hoạch nhưng heuristic chỉ ưu tiên **số bước ít**, beam có thể chọn phương án ít bước nhưng rất tốn thời gian. Hãy đưa đơn vị vào định nghĩa điểm; nếu nhiều mục tiêu, ghi rõ cách quy đổi hoặc dùng lựa chọn đa mục tiêu.

### Quá tự tin ở tầng đầu

Điểm của một đường đi ngắn có thể chưa phản ánh ràng buộc sẽ xuất hiện về sau. Khi beam nhỏ, lựa chọn cục bộ sai có thể loại toàn bộ nhánh tối ưu. Có thể cải thiện heuristic bằng ước lượng chi phí còn lại, kiểm tra ràng buộc sớm, hoặc giữ nhiều hướng đi.

### Lặp trạng thái và chu trình

Đồ thị có chu trình tạo nguy cơ lặp tìm kiếm. Có thể kiểm tra một trạng thái đã xuất hiện **trên đường đi hiện tại** để tránh chu trình đơn giản. Kiểm tra \`visited\` toàn cục cần thận trọng khi cùng trạng thái được đến bằng các đường có chi phí hoặc tài nguyên khác nhau; trong trường hợp cần, lưu chi phí tốt nhất hoặc biểu diễn trạng thái đầy đủ hơn.

### Heuristic không so sánh được giữa các độ sâu

Beam search chuẩn so ứng viên **trong cùng một tầng**, nên phần lớn ứng viên có độ dài đường đi giống nhau. Nếu giải bài sinh chuỗi với kết thúc sớm, đường đi đã hoàn tất có độ dài khác; so tổng log-xác suất một cách trực tiếp có thể thiên lệch độ dài. Phải định nghĩa rõ kho lưu kết quả, cách chuẩn hóa độ dài và điều kiện dừng.

### Kết quả nhạy với quy tắc phá hòa

Nếu nhiều ứng viên có điểm bằng nhau và \`B\` quá nhỏ để giữ tất cả, thứ tự duyệt có thể quyết định nhánh sống sót. Với bộ dữ liệu cố định, dùng tie-break ổn định hoặc ghi seed nếu có ngẫu nhiên; khi đánh giá, kiểm tra mức dao động giữa các lần chạy.

### So sánh chất lượng thiếu đối chứng

Một giá trị \`B=32\` không có ý nghĩa riêng lẻ. Cần so với baseline \`B=1\`, nhiều độ rộng khác, và nếu có thể thì một thuật toán đầy đủ trên **bộ bài toán nhỏ** để đo khoảng cách đến tối ưu. Khi triển khai, đo cả tỷ lệ có lời giải, p95 latency và bộ nhớ.

## 11. Thí nghiệm kiểm soát độ rộng có thể lặp lại

Sử dụng mã Python ở phần 6, hãy thực hiện thí nghiệm nhỏ với \`B\` bằng 1, 2, 3 và giữ nguyên đồ thị, heuristic, max depth bằng 2. Ghi lại:

| \(B\) | Chi phí tìm được | Số nút không-đích được mở rộng | Số cạnh/đường ứng viên đã sinh |
|---:|---:|---:|---:|
| 1 | 10 | 2 (S, A) | 4 |
| 2 | 7 | 3 (S, A, B) | 5 |
| 3 | 4 | 4 (S, A, B, C) | 6 |

Giải thích: từ S luôn sinh ba đường S→A, S→B, S→C. Mỗi nhánh còn sống ở tầng sau sinh thêm đúng một đường đến đích. Vì vậy \`generated=3+B\` trong ba lần chạy minh họa này, còn \`expanded=1+B\`. Giá trị tăng tuyến tính ở ví dụ không đại diện cho mọi đồ thị.

Sau đó thử đổi \`HEURISTIC\` thành một hàm ước lượng chi phí tương lai hợp lý hơn, chẳng hạn:

~~~python
HEURISTIC = {
    "S": 0,
    "A": 9,
    "B": 5,
    "C": 1,
    "GA": 0,
    "GB": 0,
    "GC": 0,
}
~~~

Đây là **chi phí còn lại chính xác** trên đồ thị nhỏ. Ở tầng 1, điểm \`f=g+h\` lần lượt là 10, 7, 4, nên ngay cả \`B=1\` cũng giữ nhánh C và tìm được đường có chi phí 4. Điều này minh họa tác động của **chất lượng heuristic**: một beam nhỏ nhưng chấm điểm tốt có thể hơn một beam lớn với điểm yếu, dù không có đảm bảo chung.

Không dùng chi phí còn lại chính xác từ các lời giải đã biết làm heuristic khi tuyên bố đánh giá một bài toán mới mà đáp án chưa biết; trong thực hành, heuristic phải được tính từ thông tin sẵn có tại thời điểm tìm kiếm.

## 12. Bài tập vận dụng

### Bài 1 — Tính tay hai tầng

Từ S có ba lựa chọn A, B, C với chi phí đến lần lượt 2, 1, 3. Heuristic tại A, B, C lần lượt là 4, 7, 1. Dùng điểm \`f=g+h\` (nhỏ hơn tốt hơn), \`B=2\`. Hãy xác định hai nhánh được giữ sau tầng đầu và nhánh nào bị loại.

### Bài 2 — Tính chi phí

Một bài toán có \(B=16\), mỗi trạng thái sinh tối đa \(b=25\) ứng viên, tìm tối đa \(d=12\) tầng. Bỏ qua các ràng buộc và trạng thái trùng:

1. Có thể sinh tối đa bao nhiêu ứng viên ở **một tầng** sau tầng đầu?
2. Beam giữ tối đa bao nhiêu ứng viên **sau khi cắt**?
3. Vì sao không được nói bộ nhớ tuyệt đối là \(O(B)\) trong cách triển khai lưu toàn bộ đường đi?

### Bài 3 — Đánh giá phát biểu

Đúng hay sai, giải thích ngắn:

1. “Heuristic admissible đủ để beam search tìm lời giải tối ưu.”
2. “Nếu beam search không trả lời giải trong ngân sách, bài toán chắc chắn không có lời giải.”
3. “Beam width càng lớn thì chắc chắn chất lượng luôn tốt hơn và độ trễ luôn thấp hơn.”
4. “Có thể dùng beam search cho chuỗi hành động hoặc chuỗi token, miễn quy tắc sinh ứng viên và chấm điểm được xác định rõ.”

### Bài 4 — Thiết kế thực nghiệm thực tế

Một hệ thống lập kế hoạch học có các bước đề xuất bài tiếp theo; mỗi bước có tối đa 30 lựa chọn, và kế hoạch dài tối đa 8 bước. Mỗi yêu cầu phải hoàn thành trong giới hạn độ trễ do sản phẩm đặt ra. Hãy đề xuất:

- Cách biểu diễn trạng thái, ràng buộc tiên quyết, điều kiện đích.
- Heuristic ưu tiên kế hoạch hữu ích mà không vi phạm ràng buộc.
- Các giá trị \`B\` để thử, cùng chỉ số chất lượng và tài nguyên.
- Cách so sánh với baseline và cách xử lý trường hợp không tìm thấy lời giải.

### Gợi ý tự đối chiếu

1. \`f(A)=2+4=6\`, \`f(B)=1+7=8\`, \`f(C)=3+1=4\`. Giữ **C và A**, loại B.
2. Tối đa \(16\times25=400\) ứng viên/tầng; giữ tối đa 16 sau cắt. Bộ nhớ pool tạm có thể chứa 400 ứng viên và mỗi ứng viên có thể lưu đường đi đến độ sâu 12, cộng thêm heuristic/visited/đồ thị.
3. Cả (1), (2), (3) **sai** vì beam cắt nhánh, ngân sách có hạn và chất lượng–độ trễ không nhất thiết đơn điệu trong mọi cách triển khai; (4) **đúng**, với điều kiện xác định rõ mục tiêu, cách xếp và dừng.
4. Một phương án hợp lý: trạng thái gồm các bài đã chọn, năng lực tiên quyết đã đạt và ngân sách thời gian; sinh các bài hợp lệ; heuristic ước lượng độ phù hợp, lợi ích học tập và chi phí thời gian; thử \`B=1,2,4,8,16\`; đo tỷ lệ có kế hoạch hợp lệ, mức độ phù hợp, thời gian p95, trạng thái đã mở rộng và RAM; đối chiếu với quy tắc chọn tham lam và nghiệm tối ưu trên tập đề nhỏ. Nếu không có nghiệm trong giới hạn, trả **không tìm thấy trong ngân sách**, kèm phương án fallback đã thiết kế.

## 13. Phiếu kiểm tra khi sử dụng beam search

Trước khi kết luận một hệ thống tìm kiếm đã hoạt động đúng, hãy xác nhận:

| Cần xác nhận | Câu hỏi |
|---|---|
| Định nghĩa bài toán | Trạng thái, hành động hợp lệ, chi phí, điều kiện đích có đầy đủ không? |
| Hàm điểm | Tối thiểu hay tối đa? Điểm có phản ánh mục tiêu và cùng thang đo giữa ứng viên không? |
| Chính sách beam | \`B\` cố định hay động? Có trần số ứng viên, độ sâu, thời gian/bộ nhớ không? |
| Cắt và trùng lặp | Ứng viên bị loại khi nào? Có bỏ nhầm đường đi vẫn hợp lệ không? |
| Kết thúc | Gặp đích đầu tiên có dừng không? Có lưu lời giải tốt nhất đã gặp? |
| Tính kiểm chứng | Có thể tái lập kết quả với quy tắc phá hòa và tham số đã ghi không? |
| Đánh giá | Có so chất lượng–tài nguyên trên bộ bài toán đại diện và baseline không? |
| Thông báo kết quả | “Không tìm thấy trong ngân sách” có được phân biệt với “đã chứng minh vô nghiệm” không? |

**Ghi nhớ:** Beam search giới hạn **số nhánh được giữ ở mỗi tầng**, nhờ đó có thể xử lý những không gian tìm kiếm quá lớn để duyệt đầy đủ. Beam width điều khiển trực tiếp chi phí khám phá nhưng không thay thế được một hàm điểm tốt và cách đánh giá đúng mục tiêu. Khi tăng hoặc giảm độ rộng, cần đo **chất lượng lời giải, tỷ lệ tìm được đích, thời gian và bộ nhớ**, đồng thời nhớ rằng cắt nhánh có thể làm mất lời giải tối ưu dù heuristic hợp lệ.
