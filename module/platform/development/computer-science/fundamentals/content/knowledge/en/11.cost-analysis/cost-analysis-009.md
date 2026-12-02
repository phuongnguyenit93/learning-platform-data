# Đánh đổi thời gian, bộ nhớ và độ chính xác

> **Chương:** Phân tích chi phí  
> **Phạm vi học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một hệ thống có thể trả lời nhanh hơn bằng cách **giữ thêm dữ liệu trong RAM**. Một hệ thống khác có thể tiết kiệm bộ nhớ bằng cách **tính lại kết quả mỗi khi cần**. Có bài toán, muốn phản hồi trong vài mili giây thì phải **chấp nhận kết quả gần đúng**; nhưng cũng có bài toán như chuyển tiền, kiểm tra quyền truy cập hoặc cập nhật tồn kho, kết quả sai không thể được coi là một kiểu “tối ưu tốc độ”.

Đó là lý do phân tích chi phí không nên dừng ở câu hỏi “thuật toán có độ phức tạp \(O(n)\) hay \(O(n\log n)\)?”. Người thiết kế cần trả lời đồng thời: **mất bao lâu**, **dùng bao nhiêu tài nguyên để giữ/truy cập trạng thái**, và **đáp án có đáp ứng đúng mức bảo đảm của bài toán hay không**. Đánh đổi ba chiều này là một trong những năng lực cốt lõi khi lựa chọn thuật toán, cấu trúc dữ liệu và kiến trúc hệ thống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **thời gian tính toán**, **bộ nhớ phụ**, **dung lượng dữ liệu**, **chi phí I/O** và **độ chính xác/đúng đắn** của kết quả.
2. Đọc và so sánh \(T(n)\), \(S(n)\), chi phí tiền xử lý, truy vấn, cập nhật; biết khi nào cần xem **trường hợp xấu nhất**, **trung bình**, **kỳ vọng** hoặc **phân vị độ trễ**.
3. Giải thích vì sao bảng băm, chỉ mục, cache và memoization thường dùng thêm bộ nhớ để giảm công việc tính lại.
4. Chứng minh cách **nén bộ nhớ của quy hoạch động** từ bảng hai chiều xuống mảng một chiều mà vẫn giữ kết quả chính xác.
5. Phân biệt **thuật toán chính xác**, **thuật toán xấp xỉ có bảo đảm**, **heuristic** và **thuật toán ngẫu nhiên**.
6. Ước lượng dung lượng bộ lọc Bloom và hiểu chính xác ý nghĩa **false positive**, **false negative** và xác suất lỗi.
7. Phân tích sai số lấy mẫu, sai số số học dấu phẩy động và ảnh hưởng của nén có mất dữ liệu đối với chất lượng.
8. Đặt bài toán lựa chọn như một quyết định **đa mục tiêu có ràng buộc**, thiết kế phép đo và kiểm thử để không đánh đổi tính đúng âm thầm.

## 2. Ba trục cần định nghĩa trước khi so sánh

### 2.1. Thời gian: “nhanh” đối với thao tác nào?

Trong lý thuyết thuật toán, \(T(n)\) thường mô tả số bước tính toán theo kích thước đầu vào \(n\). Trên máy thật, thời gian quan sát được còn phụ thuộc CPU, cấp phát bộ nhớ, cache, đọc đĩa, mạng, cơ sở dữ liệu, số tác vụ chạy đồng thời và các giới hạn tài nguyên.

Một chức năng có thể gồm nhiều giai đoạn:

\[
T_{\mathrm{total}}
=T_{\mathrm{prepare}}
+Q\,T_{\mathrm{query}}
+U\,T_{\mathrm{update}}
+T_{\mathrm{maintenance}},
\]

với \(Q\) là số truy vấn, \(U\) là số lần cập nhật. Đây là **mô hình tổng cộng đơn giản**, chỉ phù hợp khi chi phí có thể cộng theo cách đã định; nếu có đồng thời, hàng đợi hoặc cache phụ thuộc thời gian thì phải mở rộng mô hình.

Ví dụ: tạo bảng băm từ một triệu bản ghi có thể tốn thời gian ban đầu, nhưng nếu sau đó phục vụ hàng trăm nghìn truy vấn thì tổng chi phí có thể thấp hơn nhiều so với quét danh sách mỗi lần. Nếu chỉ truy vấn **một lần**, tiền xử lý có thể không đáng.

Một số thước đo cần tách biệt:

| Thước đo | Ý nghĩa | Khi cần chú ý |
| --- | --- | --- |
| Thời gian mỗi lời gọi | Một thao tác hoàn thành mất bao lâu | CLI, hàm xử lý dữ liệu |
| Thông lượng (*throughput*) | Bao nhiêu yêu cầu mỗi giây | Dịch vụ có tải cao |
| Độ trễ P95/P99 | Phân vị 95%/99% của thời gian yêu cầu | Trải nghiệm và SLO |
| Thời gian tiền xử lý | Xây bảng, sắp xếp, tạo chỉ mục | Batch và dữ liệu ít thay đổi |
| Thời gian cập nhật | Thêm/xóa/sửa dữ liệu tốn bao nhiêu | Hệ thống nhiều ghi |
| Trường hợp xấu nhất | Giới hạn chi phí trên mọi đầu vào thuộc mô hình | Tính đáp ứng, chống đầu vào đối kháng |
| Thời gian kỳ vọng | Trung bình theo mô hình ngẫu nhiên được công bố | Băm, thuật toán ngẫu nhiên |

**Big-O không phải đơn vị mili giây.** Phát biểu \(O(n)\) cho biết một cận tăng trưởng theo mô hình; nó không cho biết hằng số ẩn, mức sử dụng bộ nhớ hoặc độ trễ thực tế của một hệ thống.

### 2.2. Bộ nhớ: lưu gì và lưu trong bao lâu?

**Bộ nhớ phụ (auxiliary space)** là dung lượng dùng thêm ngoài dữ liệu đầu vào theo quy ước phân tích. **Tổng bộ nhớ đang chiếm** còn gồm đầu vào, đầu ra, cấu trúc đối tượng và những vùng đệm khác.

Cần hỏi:

- Có cần giữ **toàn bộ dữ liệu** hay chỉ một **trạng thái đủ dùng**?
- Dùng RAM, cache CPU, bộ nhớ GPU, đĩa hay lưu trữ ngoài?
- Có phải trả giá cho **bản sao**, con trỏ, header của object, hash table, metadata và garbage collector không?
- Bộ nhớ được cấp một lần, tăng theo n, hay chỉ là đỉnh sử dụng tại một thời điểm?
- Có cần lưu dữ liệu để hỗ trợ **truy vấn tiếp theo** hoặc **khôi phục sau lỗi** không?

Ví dụ, dùng một `set` Python để tra cứu nhanh có bộ nhớ **theo bậc \(O(n)\)**, nhưng không có nghĩa chỉ tốn đúng \(n\) byte. Mỗi phần tử và bảng chứa nó có overhead phụ thuộc cách triển khai. Ngược lại, một `bytearray` dùng ít byte trên mỗi phần tử nhưng có thể không phục vụ cùng tập phép toán.

Khi một thuật toán giảm RAM nhưng phải đọc đĩa nhiều lần, đó không hẳn là “tiết kiệm tài nguyên” theo nghĩa tổng thể: **độ trễ, năng lượng và chi phí lưu trữ** có thể tăng.

### 2.3. “Độ chính xác” có ít nhất bốn nghĩa

Trong khoa học máy tính, không nên dùng chữ **chính xác** như một đại lượng duy nhất cho mọi hệ thống.

| Nghĩa cần phân biệt | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tính đúng (correctness)** | Kết quả có thỏa đặc tả không? | Chuyển 100.000 đồng phải ghi đúng 100.000 đồng |
| **Sai số số học (numerical error)** | Giá trị tính lệch bao nhiêu so với đại lượng cần tính? | `0.1 + 0.2` theo float không khớp chính xác `0.3` |
| **Chất lượng nghiệm xấp xỉ** | Nghiệm hợp lệ cách nghiệm tối ưu bao xa? | Chi phí đường đi được tìm lớn hơn tối ưu bao nhiêu |
| **Sai số xác suất/thống kê** | Kết quả có thể sai trong những trường hợp nào và với xác suất nào? | Bloom filter có false positive; ước lượng tỷ lệ bằng lấy mẫu |

Một thuật toán có thể **đúng theo đặc tả xấp xỉ** mà không cho nghiệm tối ưu. Ví dụ đặc tả cho phép chi phí không quá 1,1 lần chi phí tối ưu thì kết quả đáp ứng cận ấy là **đúng theo hợp đồng**, dù không tối ưu tuyệt đối. Ngược lại, trả số tiền sai một đồng khi đặc tả yêu cầu số nguyên chính xác là **sai**, không thể tự gọi đó là “xấp xỉ chấp nhận được”.

Điểm then chốt: **mọi đánh đổi về độ chính xác phải được đặc tả và chấp thuận trước**. Tăng tốc bằng cách âm thầm bỏ kiểm tra đầu vào hoặc không ghi đủ dữ liệu không phải tối ưu đúng đắn.

### 2.4. Bài toán so sánh không chỉ có một trục

Một lời giải có thể được biểu diễn bởi bộ đại lượng:

\[
\bigl(T(n),\ S(n),\ E(n),\ C_{\mathrm{I/O}}(n)\bigr),
\]

với \(E(n)\) là thước đo lỗi **được định nghĩa cụ thể**, không nhất thiết là một con số đơn giản. Với lỗi xác suất, phải kèm mô hình xác suất; với sai số tối ưu, phải kèm hàm mục tiêu; với bài toán bắt buộc đúng tuyệt đối, có thể đặt ràng buộc \(E=0\).

Không được so hai phương pháp nếu **bài toán, đầu ra hoặc điều kiện lỗi khác nhau**: một truy vấn trả mọi bản ghi phù hợp không thể so tính đúng với bản chỉ trả 100 dòng đầu nếu hợp đồng không cho phép giới hạn ấy.

## 3. Đánh đổi là bài toán đa mục tiêu có ràng buộc

### 3.1. Không có “nhanh nhất” trong mọi bối cảnh

Hãy xét ba phương pháp giả định đã được đo trên **cùng khối lượng công việc**, trong cùng môi trường:

| Phương pháp | Thời gian trung vị/yêu cầu | RAM bổ sung | Bảo đảm đầu ra |
| --- | ---: | ---: | --- |
| A: quét dữ liệu | 50 ms | 2 MiB | Chính xác |
| B: tạo chỉ mục và cache | 3 ms | 120 MiB | Chính xác |
| C: phác họa thống kê | 1 ms | 12 MiB | Ước lượng, có sai số đã định |

**Những con số trong bảng chỉ là tình huống minh họa**, không phải benchmark của một phần mềm cụ thể. Nếu RAM giới hạn 16 MiB và cần kết quả chính xác, B và C đều không phù hợp, nên A có thể là lựa chọn duy nhất. Nếu cần trả kết quả chính xác dưới 10 ms và có 256 MiB RAM, B có thể đáng giá. Nếu chỉ cần hiển thị tỷ lệ ước lượng và sai số cho phép, C đáng cân nhắc — sau khi xác minh bảo đảm chất lượng.

Lựa chọn tốt nhất vì vậy phụ thuộc **ràng buộc nghiệp vụ** và **mức tải**, không thể chỉ đọc một dòng Big-O.

### 3.2. Miền khả thi và tối ưu có ràng buộc

Một cách viết bài toán lựa chọn:

\[
\begin{aligned}
\text{Minimize} \quad & T_{\mathrm{P95}}\\
\text{subject to}\quad
& S_{\mathrm{peak}}\le M,\\
& \Pr\bigl(|\widehat{x}-x|>\varepsilon\bigr)\le\delta,\\
& \text{các ràng buộc đúng đắn/bảo mật luôn thỏa}.
\end{aligned}
\]

Ở đây \(M\) là ngân sách bộ nhớ; \(\varepsilon,\delta\) chỉ áp dụng **khi kết quả được phép ước lượng** và mô hình lấy mẫu có cơ sở. Nếu bài toán yêu cầu đúng tuyệt đối, thay điều kiện xác suất bằng **ràng buộc tính đúng bắt buộc**, không tự chọn \(\delta>0\).

Trong vận hành, có thể thêm giới hạn CPU, I/O, chi phí điện toán, thời gian tiền xử lý và khả năng mở rộng. Đôi khi tối ưu **thông lượng** thay vì P95; cũng có khi tối ưu **RAM** với điều kiện thời gian không vượt deadline.

### 3.3. Tập Pareto: phương án nào bị lấn át?

Một phương án A **lấn át (dominates)** phương án B nếu A **không tệ hơn** B trên mọi tiêu chí đang xét và **tốt hơn nghiêm ngặt** trên ít nhất một tiêu chí; các tiêu chí phải được so theo cùng hướng và điều kiện.

Ví dụ, nếu hai hiện thực đều chính xác và chạy trên cùng môi trường, hiện thực dùng **ít RAM hơn và cũng nhanh hơn** sẽ lấn át hiện thực còn lại. Nhưng một cách nhanh hơn mà dùng thêm RAM thường **không lấn át** cách chậm hơn và tiết kiệm RAM. Cả hai có thể thuộc **biên Pareto**, và việc chọn giữa chúng đòi hỏi ưu tiên/ngân sách.

**Đánh đổi không phải định luật bắt buộc rằng cải thiện một trục luôn làm xấu trục khác.** Một thuật toán mới tốt hơn có thể dùng **ít thời gian và ít bộ nhớ hơn** thuật toán cũ. Tư duy Pareto giúp nhận ra phương án kém trên mọi mặt trước khi phải chọn cách cân bằng.

### 3.4. Sơ đồ quyết định sơ bộ

~~~mermaid
flowchart TD
    A["Đặc tả bài toán và ràng buộc"] --> B{"Kết quả phải chính xác tuyệt đối?"}
    B -->|"Có"| C["Chỉ xét các giải pháp bảo đảm đúng"]
    B -->|"Không"| D["Định nghĩa sai số/chất lượng và mức rủi ro"]
    C --> E["Ước lượng thời gian, RAM, I/O và cập nhật"]
    D --> E
    E --> F{"Giải pháp có nằm trong ngân sách?"}
    F -->|"Không"| G["Đổi thuật toán/cấu trúc, điều chỉnh phạm vi hoặc ngân sách"]
    F -->|"Có"| H["Kiểm chứng tính đúng và benchmark"]
    G --> E
    H --> I["Chọn phương án khả thi phù hợp mục tiêu"]
~~~

Không nên biến sơ đồ này thành thủ tục máy móc. Ví dụ có ứng dụng được phép trả ước lượng cho **dashboard**, nhưng lại yêu cầu kết quả chính xác trong **báo cáo thanh toán**. Cùng nguồn dữ liệu có thể cần **hai đường xử lý** với bảo đảm khác nhau.

## 4. Đổi bộ nhớ lấy tốc độ: quét danh sách hay dùng bảng băm?

### 4.1. Đặc tả bài toán tra cứu

Cho danh sách hữu hạn các mã định danh `ids` và một tập truy vấn, mỗi truy vấn hỏi **mã x có xuất hiện trong danh sách không?** Trả `True` hay `False` chính xác; không cho false positive hoặc false negative. Giả định `ids` và truy vấn dùng cùng quy tắc so sánh/chuẩn hóa.

**Cách 1 — quét danh sách**:

~~~python
def contains_scan(ids: list[str], candidate: str) -> bool:
    for item in ids:
        if item == candidate:
            return True
    return False


assert contains_scan(["a", "b", "b"], "b")
assert not contains_scan(["a", "b", "b"], "x")
~~~

Mỗi truy vấn mất **\(O(n)\)** trong trường hợp xấu nhất; nếu danh sách đã được giữ làm đầu vào, vòng quét dùng thêm **\(O(1)\)** bộ nhớ phụ. Nếu tìm được phần tử sớm, thời gian thực tế có thể ngắn hơn, nhưng điều đó không làm biến mất cận xấu nhất.

**Cách 2 — xây bảng băm rồi tra cứu**:

~~~python
def build_exact_index(ids: list[str]) -> set[str]:
    return set(ids)


ids = ["a", "b", "b"]
index = build_exact_index(ids)
assert ("b" in index) is True
assert ("x" in index) is False
~~~

Xây `set` tốn thời gian **trung bình/kỳ vọng \(O(n)\)** và bộ nhớ **\(O(u)\)** với u là số mã **phân biệt**; bộ nhớ thực tế còn có overhead. Mỗi truy vấn thành viên trên bảng băm thường **trung bình/kỳ vọng \(O(1)\)** trong mô hình băm phù hợp. Không nên coi \(O(1)\) là bảo đảm độc lập với va chạm, cách cài đặt, chất lượng hàm băm hoặc đầu vào đối kháng.

### 4.2. Khi có Q truy vấn, giá phải trả khác nhau

Trong mô hình đơn giản coi phép so sánh và băm là thao tác chi phí hằng số:

\[
\begin{aligned}
T_{\mathrm{scan}}(n,Q)&=O(Qn),\\
T_{\mathrm{index}}(n,Q)&=O(n+Q)\quad\text{(trung bình/kỳ vọng)},\\
S_{\mathrm{index}}(n)&=O(u).
\end{aligned}
\]

Đây là cận tiệm cận, không phải kết luận rằng xây `set` **luôn nhanh hơn** quét. Với n rất nhỏ, Q ít hoặc truy vấn thường trúng vị trí đầu, chi phí cấp phát/khởi tạo bảng có thể lớn hơn phần việc tiết kiệm.

Muốn tìm **điểm hòa vốn**, nên dùng mô hình hằng số đo được:

\[
\begin{aligned}
T_{\mathrm{scan}}&\approx Q\,c_s n,\\
T_{\mathrm{index}}&\approx c_b n + Q\,c_h,
\end{aligned}
\]

với \(c_s\) là chi phí bình quân mỗi phần tử quét, \(c_b\) chi phí xây chỉ mục trên mỗi phần tử và \(c_h\) chi phí một phép tra bảng. Khi \(c_s n>c_h\), điều kiện để bảng băm tiết kiệm thời gian ước lượng là:

\[
Q>\frac{c_b n}{c_s n-c_h}.
\]

Các hằng số còn phụ thuộc **tỉ lệ truy vấn thành công**, **độ dài khóa**, cache, CPU và cách đo; cần dùng benchmark để chọn thay vì đoán rằng `Q>1` chắc chắn đủ.

### 4.3. Đổi lại phải quản lý vòng đời dữ liệu

Nếu danh sách ID thay đổi sau khi xây `set`, chỉ mục có thể **cũ**:

~~~python
ids = ["a", "b"]
index = set(ids)
ids.append("c")

assert ("c" in ids) is True
assert ("c" in index) is False  # Chỉ mục chưa được cập nhật.
~~~

Đây là lỗi **tính nhất quán dữ liệu**, không phải một “sai số xấp xỉ hợp lệ”. Phải xác định cách cập nhật chỉ mục, xây lại, hoặc truy vấn theo một snapshot cố định. Trong cơ sở dữ liệu, hệ quản trị có thể tự duy trì chỉ mục, nhưng thao tác ghi phải trả chi phí cập nhật cấu trúc ấy.

### 4.4. Nếu danh sách đã sắp xếp?

Với dữ liệu tĩnh đã sắp xếp, **tìm kiếm nhị phân** cho chi phí \(O(\log n)\) trên một dãy hỗ trợ truy cập ngẫu nhiên, và có thể không cần thêm \(O(n)\) RAM cho một bảng băm. Tuy nhiên:

- Nếu phải **tạo bản sao rồi sắp xếp**, tiền xử lý thông thường tốn \(O(n\log n)\) thời gian và có thể thêm \(O(n)\) bộ nhớ tùy hiện thực.
- Nếu đầu vào đã sắp xếp theo đúng khóa, không cần trả chi phí đó lần nữa.
- Tìm kiếm nhị phân đòi hỏi so sánh có thứ tự phù hợp; bảng băm đòi hỏi hash và quan hệ bằng nhau nhất quán.
- Dữ liệu cập nhật thường xuyên làm thay đổi chi phí giữ thứ tự hoặc tái cân bằng cấu trúc.

**Cùng trả kết quả chính xác**, ba chiến lược quét, tìm nhị phân và băm nằm ở những điểm khác nhau của không gian thời gian–bộ nhớ–cập nhật.

## 5. Cache và memoization: không tính lại nhưng phải giữ trạng thái

### 5.1. Tính lại hay lưu kết quả?

**Memoization** lưu kết quả của một phép tính theo đầu vào để các lần gọi sau có thể lấy lại nhanh hơn. **Cache** thường là khái niệm rộng hơn: có thể lưu kết quả truy vấn, đối tượng từ đĩa, phản hồi mạng hoặc sản phẩm tính toán khác.

Giả sử một hàm thuần `f(x)` mất 10 ms để tính và có 1.000 lần gọi với những giá trị `x` lặp lại nhiều lần. Lưu kết quả theo khóa `x` có thể giảm số lần tính, nhưng phải trả giá:

- Dung lượng để giữ khóa, kết quả và metadata.
- Thời gian tra cache, ghi cache và quản lý loại bỏ phần tử.
- Rủi ro **cache stale** khi dữ liệu nền thay đổi.
- Khả năng nhiều tiến trình cùng tính một khóa chưa được cache (*cache stampede*).
- Thời gian khởi động nguội (*cold start*), khi cache chưa có dữ liệu.

Không được coi “trả từ cache” luôn tương đương “tính lại” nếu hàm phụ thuộc **đồng hồ, ngẫu nhiên, phiên đăng nhập, tồn kho hiện tại hoặc cấu hình vừa đổi**.

### 5.2. Fibonacci: một ví dụ cho việc tính trùng bài toán con

Định nghĩa \(F_0=0\), \(F_1=1\), \(F_n=F_{n-1}+F_{n-2}\) khi \(n\ge2\). Cách đệ quy trực tiếp:

~~~python
def fib_naive(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n < 2:
        return n
    return fib_naive(n - 1) + fib_naive(n - 2)
~~~

Nó tính `fib_naive(n-2)` nhiều lần qua những nhánh đệ quy khác nhau. Số lời gọi tăng theo hàm mũ, cụ thể là \(\Theta(\varphi^n)\) trong mô hình phép cộng hằng số, với \(\varphi=(1+\sqrt5)/2\). Độ sâu ngăn xếp là \(O(n)\), nhưng chi phí tổng có thể rất lớn ngay với n vừa phải.

Thêm ghi nhớ:

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fib_memo(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n < 2:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)


assert fib_memo(10) == 55
assert fib_memo(30) == 832040
~~~

Mỗi giá trị `fib_memo(k)` chỉ cần tính một lần rồi được lưu. Trong mô hình phép cộng số nguyên hằng số, phần tính mới là \(O(n)\); cache giữ \(O(n)\) kết quả và đệ quy có độ sâu \(O(n)\). Với n rất lớn, giới hạn độ sâu đệ quy của Python vẫn có thể gây `RecursionError`; số Fibonacci lớn cũng cần nhiều bit, nên chi phí thực tế không chỉ là số phép cộng.

**Lưu ý:** `lru_cache(maxsize=None)` không có giới hạn số mục theo kiểu LRU hữu hạn; trong dịch vụ chạy lâu với nhiều khóa khác nhau, cache có thể tăng liên tục. Không nên dùng một cache không giới hạn nếu không biết miền khóa và ngân sách RAM.

### 5.3. Không nhất thiết cần cache nếu tìm được trạng thái gọn hơn

Với chính Fibonacci, một vòng lặp chỉ cần giữ hai giá trị liền kề:

~~~python
def fib_iter(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


for n in range(20):
    assert fib_iter(n) == fib_memo(n)
~~~

Trong mô hình phép cộng hằng số, `fib_iter` dùng \(O(n)\) thời gian và **\(O(1)\) ô lưu các giá trị trung gian**, không tính kích thước bit của hai số Fibonacci lớn. Đây là ví dụ **có thể vừa nhanh vừa dùng ít bộ nhớ hơn** một phương án memoization — nhờ thay đổi biểu diễn trạng thái, không phải vì một định luật “thêm RAM là luôn nhanh hơn”.

Nếu phải trả lời **rất nhiều truy vấn Fibonacci** cho những n đã từng tính, cache có thể có ích; nếu chỉ cần một \(F_n\), phiên bản lặp gọn thường thích hợp hơn.

### 5.4. Ngân sách cache và chính sách loại bỏ

Với cache có dung lượng cố định, thường phải chọn chính sách loại mục:

| Chính sách | Ý tưởng | Đánh đổi cần xem |
| --- | --- | --- |
| LRU | Ưu tiên giữ những mục mới được truy cập gần đây | Tốn metadata và thao tác cập nhật thứ tự |
| LFU | Ưu tiên giữ mục được truy cập nhiều | Tốn bộ đếm và cần xử lý xu hướng thay đổi |
| TTL | Mục hết hạn sau một khoảng thời gian | Có thể stale trước TTL hoặc tải lại không cần thiết |
| Không cache | Luôn lấy nguồn dữ liệu | Đúng theo nguồn hiện thời hơn nhưng tốn I/O/tính toán |

**Cache hit rate** cao không tự động nghĩa là hệ thống nhanh nhất: một cache quá lớn có thể tạo áp lực bộ nhớ, garbage collection hoặc cạnh tranh tài nguyên với bộ đệm khác. Phải đo **thời gian yêu cầu**, **RAM đỉnh**, **tần suất truy cập nguồn** và **độ tươi dữ liệu**.

### 5.5. Cache có thể làm kết quả “sai theo thời gian”

Với dữ liệu tĩnh và hàm thuần, cache thường bảo toàn kết quả. Với dữ liệu biến đổi, một bản ghi từng đúng **không còn là đúng hiện tại**. Cần lựa chọn:

- **Invalidate** khi nguồn thay đổi.
- **Versioned keys** hoặc cache theo phiên bản dữ liệu.
- **TTL** với mức chậm trễ có thể chấp nhận.
- **Read-through/write-through** hoặc cơ chế nhất quán tương ứng.
- **Không cache** đối với thao tác nhạy cảm nếu không có cách bảo đảm hợp đồng.

Đây là đánh đổi **thời gian phản hồi – RAM – tính nhất quán/độ tươi**, không hoàn toàn giống sai số số học. Chọn TTL là một chính sách về dữ liệu cũ, cần định nghĩa được nó có hợp lệ trong nghiệp vụ hay không.

## 6. Nén bộ nhớ quy hoạch động mà vẫn giữ chính xác

### 6.1. Bài toán ba lô 0/1

Có n vật phẩm, mỗi vật i có **khối lượng nguyên dương** \(w_i\) và **giá trị nguyên không âm** \(v_i\). Ba lô có sức chứa nguyên không âm \(W\). Mỗi vật được chọn **tối đa một lần**. Hãy tìm **tổng giá trị lớn nhất** sao cho tổng khối lượng không vượt W.

Đặc tả chỉ cần **giá trị tối ưu**, chưa yêu cầu khôi phục danh sách vật đã chọn. Điều này quyết định ta có thể tối ưu bộ nhớ đến đâu.

### 6.2. Bảng hai chiều: rõ ràng để chứng minh

Đặt:

\[
DP[i][c]
=\text{giá trị tối ưu dùng chỉ }i\text{ vật đầu, với sức chứa tối đa }c.
\]

Các trạng thái \(\;0\le i\le n\), \(\;0\le c\le W\). Truy hồi:

\[
DP[i][c]=
\begin{cases}
DP[i-1][c], & w_i>c,\\
\max\bigl(DP[i-1][c],\ v_i+DP[i-1][c-w_i]\bigr),
  & w_i\le c.
\end{cases}
\]

Công thức dùng chỉ số vật từ 1 đến n. Hàng 0 có toàn số 0 vì không dùng vật nào; vật i được chọn hoặc không chọn, và **cả hai lựa chọn đều dựa trên hàng i−1** để không dùng vật i hai lần.

~~~python
def knapsack_2d(items: list[tuple[int, int]], capacity: int) -> int:
    if capacity < 0 or any(w <= 0 or v < 0 for w, v in items):
        raise ValueError("Yêu cầu capacity >= 0, weight > 0, value >= 0")

    n = len(items)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]

    for i, (w, v) in enumerate(items, start=1):
        for c in range(capacity + 1):
            dp[i][c] = dp[i - 1][c]
            if w <= c:
                dp[i][c] = max(
                    dp[i][c],
                    v + dp[i - 1][c - w],
                )
    return dp[n][capacity]


items = [(2, 3), (3, 4), (4, 5), (5, 8)]
assert knapsack_2d(items, 5) == 8
~~~

Có \((n+1)(W+1)\) trạng thái, mỗi trạng thái cập nhật số lần thao tác hằng số: **\(O(n(W+1))\)** thời gian và **\(O(n(W+1))\)** ô lưu giá trị. Nếu n hoặc W rất lớn, bảng hai chiều có thể vượt ngân sách RAM.

### 6.3. Mảng một chiều: chỉ giữ thông tin còn cần thiết

Vì hàng i chỉ phụ thuộc hàng i−1, ta có thể giữ một mảng `dp[c]` và cập nhật **c từ W xuống w**:

~~~python
def knapsack_1d(items: list[tuple[int, int]], capacity: int) -> int:
    if capacity < 0 or any(w <= 0 or v < 0 for w, v in items):
        raise ValueError("Yêu cầu capacity >= 0, weight > 0, value >= 0")

    dp = [0] * (capacity + 1)
    for w, v in items:
        for c in range(capacity, w - 1, -1):
            dp[c] = max(dp[c], v + dp[c - w])
    return dp[capacity]


assert knapsack_1d(items, 5) == knapsack_2d(items, 5) == 8
assert knapsack_1d([], 10) == 0
assert knapsack_1d([(3, 7)], 2) == 0
~~~

Thời gian vẫn là **\(O(n(W+1))\)** trong trường hợp xấu nhất, nhưng bộ nhớ phụ chỉ **\(O(W+1)\)** ô. Đó là đánh đổi dựa trên **cấu trúc phụ thuộc**, không phải chấp nhận một kết quả gần đúng.

### 6.4. Vì sao phải đi ngược chiều?

Sau khi xử lý i vật, bất biến của `dp[c]` là **giá trị tối ưu với i vật đầu và sức chứa c**. Khi xử lý vật thứ i+1, việc tính `dp[c]` cần `dp[c-w]` của **vòng vật trước**, không được dùng một giá trị vừa cập nhật bởi chính vật đang xét.

Khi \(w>0\) và duyệt c **giảm dần**, chỉ số \(c-w<c\) chưa được cập nhật trong lượt vật hiện tại, nên vẫn đại diện cho trạng thái **không dùng vật này**. Nếu duyệt tăng dần, `dp[c-w]` có thể đã chứa vật hiện tại và cho phép dùng **nhiều lần**, chuyển ý nghĩa sang biến thể **unbounded knapsack**.

Phản ví dụ một vật có \(w=2\), \(v=3\), W=4:

~~~text
0/1 knapsack: chỉ có một vật → tối ưu = 3.
Nếu cập nhật c từ 2 đến 4:
  dp[2] = 3
  dp[4] = dp[2] + 3 = 6  ← đã dùng cùng vật hai lần, sai.
Nếu cập nhật c từ 4 xuống 2:
  dp[4] đọc dp[2] của lượt trước = 0 → dp[4] = 3.
~~~

**Tiết kiệm bộ nhớ chỉ an toàn khi thứ tự cập nhật bảo toàn bất biến**. Ngoài ra, nếu yêu cầu trả **danh sách vật đã chọn**, một mảng giá trị đơn thuần chưa tự cho đủ thông tin để truy hồi danh sách; có thể phải lưu thêm quyết định, thực hiện lại tính toán có kiểm soát hoặc chọn thuật toán khôi phục khác.

### 6.5. Cảnh báo về kích thước số W

Cận \(O(nW)\) của bài toán 0/1 knapsack là **giả đa thức (pseudo-polynomial)**. Khi W được ghi ở dạng nhị phân, số bit để biểu diễn nó chỉ cỡ \(\log_2(W+1)\). Ví dụ W rất lớn có thể khiến cấp phát `W+1` ô không khả thi dù số vật n nhỏ.

Vì vậy không nên nhầm “có thuật toán \(O(nW)\)” với “luôn đa thức theo số byte đầu vào”. Khi W lớn mà n nhỏ, vét cạn \(2^n\), meet-in-the-middle hoặc phương pháp khác có thể phù hợp hơn, tùy ràng buộc.

## 7. Không phải mọi dữ liệu đều cần giữ nguyên: streaming và bộ nhớ

### 7.1. Tính tổng chính xác từ một luồng

Nếu một nguồn gửi lần lượt các số nguyên và chỉ cần **tổng**, chương trình có thể cộng ngay khi đọc:

~~~python
def stream_sum(values) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert stream_sum(iter([2, -5, 8])) == 5
~~~

Với số nguyên lý tưởng, phép tính có thể chính xác; chỉ cần **một biến tổng** và một phần tử đang đọc, nên dùng **\(O(1)\) ô lưu trạng thái** theo mô hình đơn vị từ. Không cần lưu toàn bộ n phần tử. Nếu tổng có giá trị rất lớn, độ dài bit của số tổng vẫn tăng và chi phí phép cộng không hoàn toàn hằng số.

Điều này minh họa một nguyên tắc quan trọng: **dữ liệu đầu vào dài không đồng nghĩa thuật toán phải dùng \(O(n)\) RAM**, và **streaming không đồng nghĩa xấp xỉ**. Một số đại lượng có trạng thái gọn đủ để tính hoàn toàn chính xác.

### 7.2. Những tác vụ cần nhiều thông tin hơn

Đếm **số phần tử phân biệt chính xác** trong một luồng với miền khóa có thể tăng tùy ý thường cần ghi nhớ đủ thông tin để phân biệt những lịch sử đầu vào khác nhau; trong bài toán tổng quát, không thể luôn làm chính xác bằng một lượng bộ nhớ hằng số cố định độc lập với kích thước miền và số giá trị đã thấy.

Chẳng hạn, duy trì `set` các khóa đã gặp cần \(O(u)\) phần tử lưu trữ khi có u khóa phân biệt:

~~~python
def exact_distinct_count(values) -> int:
    seen = set()
    for x in values:
        seen.add(x)
    return len(seen)
~~~

Nếu luồng có hàng tỷ mã phân biệt, `seen` có thể vượt RAM. Những cấu trúc **sketch** như HyperLogLog ước lượng độ phân biệt bằng lượng bộ nhớ nhỏ hơn nhiều, nhưng **không phải kết quả chính xác trên từng luồng**. Sai số của chúng cần được hiểu theo mô hình xác suất và cấu hình cụ thể.

### 7.3. Đọc toàn bộ khác với lưu toàn bộ

Một thuật toán streaming vẫn có thể phải **đọc qua mọi phần tử**, nên thời gian đọc đầu vào thường là **\(\Omega(n)\)** nếu cần quan sát từng phần tử và không có chỉ mục hoặc thông tin tổng hợp được bảo đảm. Tiết kiệm RAM không tự động giảm lưu lượng I/O; nếu vẫn phải quét toàn bộ log một lần, tổng byte đọc không giảm vì chỉ chuyển từ mảng sang generator.

Để giảm cả thời gian, cần khai thác **chỉ mục**, **tiền xử lý**, **lấy mẫu có khả năng truy cập ngẫu nhiên**, hoặc **thay đổi đặc tả về chất lượng/độ đầy đủ**. Mỗi lựa chọn có điều kiện áp dụng riêng.

## 8. Khi được phép gần đúng: cần định nghĩa chất lượng trước

### 8.1. Sai số tuyệt đối và tương đối

Giả sử giá trị thật là \(x\), kết quả ước lượng là \(\widehat{x}\). Hai cách đo:

\[
E_{\mathrm{abs}}=|\widehat{x}-x|,
\]

\[
E_{\mathrm{rel}}=\frac{|\widehat{x}-x|}{|x|}\quad(x\ne0).
\]

**Sai số tuyệt đối** dùng cùng đơn vị với x; **sai số tương đối** chia cho độ lớn giá trị thật, không xác định khi x = 0. Nếu giá trị thật rất gần 0, sai số tương đối có thể cực lớn dù sai số tuyệt đối nhỏ. Vì vậy cần chọn chuẩn đo theo bài toán:

- Nhiệt độ cảm biến: có thể dùng độ C sai lệch tuyệt đối.
- Dự báo doanh thu: có thể dùng sai số tương đối, nhưng phải xử lý tháng doanh thu bằng 0.
- Tỷ lệ lỗi: sai số **điểm phần trăm** khác với phần trăm tương đối của tỷ lệ.
- So sánh thời gian: cần biết độ lệch đến từ phép đo hay từ kết quả tính toán.

Một chương trình cho kết quả \(\widehat{x}=100.5\) khi x = 100 có sai số tuyệt đối 0,5 và tương đối 0,005 = 0,5%. Nhưng nếu x = 0,001 mà lệch 0,5, sai số tương đối rất lớn. **Không thể chọn một thước đo rồi áp dụng cho mọi đại lượng mà không xét miền.**

### 8.2. Thuật toán xấp xỉ có bảo đảm và heuristic

Với bài toán **tối thiểu hóa** có chi phí tối ưu \(\operatorname{OPT}>0\), một thuật toán xấp xỉ có **tỷ số \(\alpha\ge1\)** nếu bảo đảm:

\[
\operatorname{OPT}
\le\operatorname{cost}(\text{solution})
\le\alpha\operatorname{OPT}
\]

trên các đầu vào thuộc miền bảo đảm. Ví dụ \(\alpha=2\) nghĩa là chi phí trả về **không vượt 2 lần tối ưu**, không có nghĩa thuật toán luôn sai đúng 100%. Với bài toán **tối đa hóa**, quy ước tỷ số và bất đẳng thức cần đặt khác cho phù hợp; không dùng máy móc công thức cực tiểu cho cực đại.

**Heuristic** là quy tắc tìm nghiệm thường nhanh và hữu dụng nhưng **không tự có bảo đảm xấp xỉ trên mọi đầu vào**. Một heuristic có thể trả kết quả rất tốt trong benchmark, nhưng việc “trung bình tốt” không thay thế chứng minh cận trong trường hợp xấu nhất.

| Phương pháp | Mức bảo đảm | Điều cần đánh giá |
| --- | --- | --- |
| Chính xác (exact) | Thỏa toàn bộ đặc tả chính xác | Thời gian và bộ nhớ |
| Xấp xỉ có cận | Thỏa ràng buộc và mức gần tối ưu được chứng minh | Cận \(\alpha\), tiền điều kiện, thời gian |
| Heuristic | Có thể trả nghiệm tốt nhưng thường không có cận phổ quát | Chất lượng thực nghiệm, trường hợp đối kháng |
| Randomized algorithm | Hành vi hoặc kết quả phụ thuộc ngẫu nhiên | Kiểu sai số, xác suất, thời gian kỳ vọng |
| Statistical estimator | Ước lượng tham số từ dữ liệu/mẫu | Độ chệch, phương sai, khoảng tin cậy, giả định mẫu |

### 8.3. Randomized không đồng nghĩa gần đúng

Một **thuật toán Las Vegas** dùng ngẫu nhiên nhưng **nếu kết thúc thì kết quả luôn đúng**, với thời gian chạy là đại lượng ngẫu nhiên; ví dụ một số biến thể sắp xếp có pivot ngẫu nhiên. Một **thuật toán Monte Carlo** có thời gian chạy bị chặn theo cách xây dựng nhưng **có thể trả sai** với xác suất được phân tích. Tên gọi phụ thuộc định nghĩa/bối cảnh cụ thể, nhưng điểm quan trọng là **loại bảo đảm khác nhau**.

Không thể chỉ nghe “có random” mà kết luận thuật toán không chính xác. Cũng không thể kết luận một thuật toán dùng random là an toàn chỉ vì xác suất lỗi ở từng bước nhỏ; cần biết **xác suất lỗi đầu ra của toàn bộ quy trình** và mức rủi ro chấp nhận được.

### 8.4. Sai số xác suất và đầu ra của một lần chạy

Một bảo đảm dạng:

\[
\Pr\bigl(|\widehat{x}-x|>\varepsilon\bigr)\le\delta
\]

nghĩa là, **dưới mô hình lấy mẫu/nguồn ngẫu nhiên đã nêu**, xác suất kết quả vượt sai số \(\varepsilon\) không lớn hơn \(\delta\). Nó **không** có nghĩa kết quả cụ thể của một lần chạy đã được chứng minh nằm trong sai số; càng không có nghĩa mỗi lần chạy có một giá trị sai số đúng bằng \(\delta\).

Khi dùng thuật toán gần đúng, cần ghi rõ **miền đầu vào**, **nguồn ngẫu nhiên**, **thước đo sai số**, **mức bảo đảm**, **cách cấu hình** và cách xử lý khi dữ liệu phá giả định.

## 9. Bloom filter: dùng ít bộ nhớ đổi lấy xác suất báo có nhầm

### 9.1. Vấn đề thành viên trong tập

Giả sử một dịch vụ lưu nhiều triệu khóa trong kho dữ liệu chậm. Trước khi đọc đĩa, nó muốn nhanh chóng biết một khóa **chắc chắn không tồn tại** để bỏ qua truy vấn tốn kém.

Một **Bloom filter** thông thường hỗ trợ hai thao tác:

1. **Insert:** đặt các bit tương ứng với khóa đã thêm thành 1.
2. **Might contain:** nếu một trong các bit cần thiết là 0, kết luận **chắc chắn chưa được thêm**; nếu tất cả đều là 1, trả lời **có thể đã thêm**.

Với cấu trúc **chỉ thêm**, không xóa, không có lỗi dữ liệu và dùng cùng quy tắc hash, Bloom filter **không tạo false negative** cho một khóa đã thêm. Nhưng nó có thể tạo **false positive**: khóa chưa thêm vẫn có tất cả bit liên quan bằng 1 do những khóa khác đã đặt bit đó.

| Kết quả của Bloom | Thực tế khóa đã được thêm | Thực tế khóa chưa được thêm |
| --- | --- | --- |
| **Might contain = False** | Không xảy ra dưới giả định chuẩn | Đúng: có thể bỏ truy vấn nguồn |
| **Might contain = True** | Đúng: khóa đã được thêm | **False positive:** phải xác minh tại nguồn |

Bloom filter **không lưu giá trị liên kết với khóa** và không tự cho biết khóa có còn tồn tại trong nguồn dữ liệu nếu nguồn thay đổi sau khi xây filter. Xóa một khóa bằng cách đặt bit về 0 có thể làm biến mất bằng chứng của các khóa khác, gây false negative; muốn hỗ trợ xóa cần cấu trúc phù hợp như **counting Bloom filter** và quy tắc cập nhật đúng.

### 9.2. Bộ nhớ, số hàm băm và false-positive rate

Giả sử muốn lưu khoảng n khóa trong m bit, mỗi khóa dùng k vị trí băm. Dưới các giả định phân bố băm lý tưởng và mô hình xấp xỉ thông dụng:

\[
p_{\mathrm{FP}}\approx
\left(1-e^{-kn/m}\right)^k.
\]

Giữ m và n, số hàm băm gần tối ưu là:

\[
k_{\mathrm{opt}}\approx\frac{m}{n}\ln2.
\]

Nếu chọn mục tiêu false-positive rate p, công thức dung lượng xấp xỉ:

\[
m\approx-\frac{n\ln p}{(\ln2)^2}.
\]

Các công thức này **không phải bảo đảm xác suất chính xác tuyệt đối cho mọi cách cài đặt hoặc tập khóa**. Chúng mô hình hóa hành vi theo giả định hash và số lượng phần tử. Khi số khóa thực tế vượt n dự kiến, tỷ lệ false positive có thể tăng.

### 9.3. Tính ngân sách một trường hợp cụ thể

Với **100.000 khóa** và false-positive rate mục tiêu **1%** trong mô hình lý tưởng:

\[
\frac{m}{n}\approx
-\frac{\ln0.01}{(\ln2)^2}
\approx9.585\ \text{bit/khóa}.
\]

Do đó cần khoảng **958.506 bit**, tức khoảng **119.814 byte ≈ 117 KiB**, chưa kể metadata và overhead triển khai. Số vị trí băm nên chọn gần:

\[
k\approx9.585\ln2\approx6.64,
\]

nên k = 7 là lựa chọn gần tối ưu.

So với lưu một trăm nghìn chuỗi đầy đủ trong một cấu trúc hash table, bộ lọc có thể rất tiết kiệm RAM. Nhưng đổi lại nó **không cung cấp câu trả lời “khóa có tồn tại chắc chắn”**; trường hợp `True` vẫn phải kiểm tra nguồn.

### 9.4. Minh họa một Bloom filter đơn giản bằng Python

Mã sau minh họa bit array và k hàm băm dẫn xuất. Nó **không phải thư viện sản xuất** hoặc một chứng minh hash độc lập hoàn hảo; các công thức xác suất phía trên cần được kiểm nghiệm với cách sinh hash và dữ liệu thật.

~~~python
import hashlib
import math


class BloomFilter:
    def __init__(self, expected_items: int, false_positive_rate: float):
        if expected_items <= 0:
            raise ValueError("expected_items phải dương")
        if not 0.0 < false_positive_rate < 1.0:
            raise ValueError("false_positive_rate phải thuộc (0, 1)")

        m_float = (
            -expected_items * math.log(false_positive_rate)
            / (math.log(2.0) ** 2)
        )
        self.m = max(1, math.ceil(m_float))
        self.k = max(1, round(self.m / expected_items * math.log(2.0)))
        self.bits = bytearray((self.m + 7) // 8)

    def _positions(self, key: str):
        raw = key.encode("utf-8")
        for i in range(self.k):
            digest = hashlib.blake2b(
                i.to_bytes(4, "big") + raw, digest_size=8
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, key: str) -> None:
        for pos in self._positions(key):
            self.bits[pos // 8] |= 1 << (pos % 8)

    def might_contain(self, key: str) -> bool:
        return all(
            (self.bits[pos // 8] & (1 << (pos % 8))) != 0
            for pos in self._positions(key)
        )


bloom = BloomFilter(expected_items=100_000, false_positive_rate=0.01)
for key in ("alice", "bob", "carol"):
    bloom.add(key)

assert bloom.might_contain("alice")
assert bloom.might_contain("bob")
assert bloom.might_contain("carol")
print(len(bloom.bits), bloom.k)
~~~

Không viết `assert not bloom.might_contain("not_inserted")` như một **bảo đảm thuật toán**, vì khóa chưa thêm vẫn có thể nhận `True`. Tương tự, kết quả `True` **không thể thay thế kiểm tra quyền truy cập**, đăng nhập, giao dịch hoặc bất kỳ quyết định nào đòi hỏi không có false positive.

### 9.5. Giá trị của Bloom filter nằm ở chỗ lọc âm

Trong hệ thống lưu trữ, Bloom filter hữu ích khi phần lớn truy vấn nhằm vào khóa **không có trong tập**, vì kết quả âm có thể tiết kiệm đọc đĩa hoặc gọi dịch vụ khác. Nếu hầu như mọi truy vấn đều có khóa tồn tại, filter ít tiết kiệm I/O mà vẫn tốn CPU và bộ nhớ. Thậm chí nếu false-positive rate thấp nhưng việc xác minh phía sau rất rẻ, lợi ích có thể không đủ bù chi phí filter.

Để đánh giá, cần đo **tỷ lệ truy vấn âm**, **tỷ lệ false positive thực tế**, **chi phí xác minh tại nguồn**, **thời gian hash** và **RAM bộ lọc**. Bloom filter là ví dụ điển hình của đánh đổi bộ nhớ–thời gian–xác suất, nhưng không phải lựa chọn mặc định cho mọi bài toán tra cứu.

## 10. Lấy mẫu thống kê: giảm công việc xử lý với sai số được lượng hóa

### 10.1. Bài toán ước lượng tỷ lệ

Giả sử một tập dữ liệu có N bản ghi, mỗi bản ghi có thuộc tính nhị phân \(x_i\in\{0,1\}\): 1 nếu giao dịch thuộc loại cần quan tâm, 0 nếu không. Tỷ lệ thật trong toàn bộ tập là:

\[
\mu=\frac{1}{N}\sum_{i=1}^{N}x_i.
\]

Tính chính xác tỷ lệ bằng cách duyệt mọi bản ghi cần \(O(N)\) phép cộng và **\(O(1)\)** bộ nhớ cộng dồn, nhưng phải **đọc được toàn bộ dữ liệu**. Nếu có khả năng lấy **mẫu độc lập ngẫu nhiên đều với phép chọn có hoàn lại** từ tập, ta có thể dùng k mẫu để ước lượng:

\[
\widehat{\mu}=\frac{1}{k}\sum_{j=1}^{k}X_j,
\]

trong đó \(X_j\) là giá trị bản ghi được chọn lần j. Khi lấy mẫu đúng mô hình, \(\widehat{\mu}\) là ước lượng **không chệch** của \(\mu\).

### 10.2. Ràng buộc xác suất theo Hoeffding

Với k biến độc lập, cùng phân phối, nằm trong \([0,1]\), bất đẳng thức Hoeffding cho:

\[
\Pr\left(|\widehat{\mu}-\mu|\ge\varepsilon\right)
\le2e^{-2k\varepsilon^2}.
\]

Muốn xác suất lệch ít nhất \(\varepsilon\) không quá \(\delta\), có thể chọn:

\[
k\ge\frac{\ln(2/\delta)}{2\varepsilon^2}.
\]

Ví dụ cần sai số tuyệt đối **không quá khoảng 5 điểm phần trăm** với mức xác suất vượt ngưỡng **không quá 5%** theo mô hình đã nêu, chọn \(\varepsilon=0.05\), \(\delta=0.05\):

\[
k\ge\frac{\ln40}{2(0.05)^2}
\approx737.78,
\]

nên chọn **k ≥ 738**. Đây là **cận bảo thủ** dựa trên giả định lấy mẫu; nó không phụ thuộc trực tiếp N trong mô hình rút mẫu độc lập có hoàn lại, nhưng chỉ hữu ích khi thực sự có cách lấy mẫu đúng phân phối.

### 10.3. Mã Python ước lượng từ dữ liệu truy cập ngẫu nhiên

~~~python
import math
import random


def sample_binary_rate(
    labels: list[int], epsilon: float, delta: float,
    seed: int = 2026
) -> tuple[float, int]:
    if not labels or any(x not in (0, 1) for x in labels):
        raise ValueError("Cần danh sách không rỗng gồm 0 và 1")
    if not (0.0 < epsilon < 1.0 and 0.0 < delta < 1.0):
        raise ValueError("epsilon và delta phải thuộc (0, 1)")

    k = math.ceil(math.log(2.0 / delta) / (2.0 * epsilon ** 2))
    rng = random.Random(seed)
    selected_sum = 0

    for _ in range(k):
        index = rng.randrange(len(labels))  # Lấy mẫu có hoàn lại.
        selected_sum += labels[index]

    return selected_sum / k, k


example = [1, 0, 0, 1, 1, 0, 1, 0, 0, 0]
estimate, sample_count = sample_binary_rate(
    example, epsilon=0.05, delta=0.05
)
assert sample_count == 738
assert 0.0 <= estimate <= 1.0
~~~

Trong hàm này, dữ liệu `labels` **đã nằm trong bộ nhớ và hỗ trợ truy cập ngẫu nhiên**. Nếu phải đọc toàn bộ tệp từ đĩa chỉ để tạo danh sách `labels`, chi phí \(O(N)\) đọc dữ liệu **không biến mất**. Lợi ích \(O(k)\) phép chọn và xử lý chỉ thực sự có ý nghĩa khi có khả năng chọn mẫu trực tiếp hoặc chi phí xử lý chuyên sâu từng bản ghi lớn hơn chi phí truy cập mẫu.

**Seed cố định giúp tái lập phép thử**, không khiến một lần ước lượng trở thành chính xác. Việc công bố “95%” trong mô hình này có nghĩa rủi ro sai lệch theo xác suất lấy mẫu, **không phải xác suất 95% rằng một kết quả cố định đã thấy chắc chắn đúng**.

### 10.4. Streaming và reservoir sampling

Nếu chỉ có thể đọc một luồng **một lần từ đầu tới cuối**, reservoir sampling có thể giữ một mẫu đều gồm k phần tử mà không lưu toàn bộ luồng. Với k = 1, thuật toán đơn giản:

~~~python
import random


def reservoir_one(values, seed: int = 2026):
    rng = random.Random(seed)
    selected = None
    seen = 0

    for item in values:
        seen += 1
        if rng.randrange(seen) == 0:
            selected = item

    if seen == 0:
        raise ValueError("Luồng phải không rỗng")
    return selected
~~~

Sau khi đọc n phần tử, **mỗi vị trí đầu vào có xác suất \(1/n\) được chọn**, giả sử bộ sinh ngẫu nhiên tạo các lựa chọn đều theo yêu cầu. Chứng minh quy nạp: phần tử mới ở vị trí n được chọn với xác suất 1/n; mỗi phần tử cũ đã có xác suất 1/(n−1) rồi được giữ với xác suất (n−1)/n, tổng là 1/n.

Reservoir sampling k mẫu dùng \(O(k)\) **ô lưu mẫu** nhưng vẫn phải **đọc đủ n phần tử**, tốn \(O(n)\) thời gian duyệt. Nó giúp **giảm bộ nhớ** chứ không nhất thiết giảm thời gian I/O. Nếu cần k mẫu **không hoàn lại**, không được áp dụng trực tiếp công thức Hoeffding cho mẫu độc lập có hoàn lại mà bỏ qua những giả định; có thể dùng phân tích xác suất phù hợp cho lấy mẫu không hoàn lại.

### 10.5. Những trường hợp ước lượng không được phép thay thế đáp án

Một dashboard muốn **ước lượng tỷ lệ truy cập theo quốc gia** có thể dùng mẫu nếu có nhãn và sai số cho phép. Nhưng việc tính **số tiền phải thanh toán**, **số vé còn lại**, **quyền truy cập của một tài khoản** hoặc **tính đúng một giao dịch** thường cần kết quả được xác minh chính xác.

Đừng dùng các khẩu hiệu “chỉ sai 5%” nếu 5% đó có thể là **5% giao dịch bị ghi sai**. Sai số thống kê trên một đại lượng tổng hợp và lỗi trên từng quyết định nghiệp vụ có hậu quả rất khác nhau.

## 11. Độ chính xác số học: nhanh hơn không nhất thiết là đủ đúng

### 11.1. Số thực toán học khác số dấu phẩy động trên máy

Trong toán học, số thực có thể có vô hạn chữ số. Trong nhiều ngôn ngữ, kiểu `float` phổ biến theo **IEEE 754 binary64** chỉ có số lượng bit hữu hạn. Nhiều giá trị thập phân như 0,1 không có biểu diễn nhị phân hữu hạn, nên phải làm tròn.

~~~python
import math

print(0.1 + 0.2 == 0.3)    # False trong float Python thông thường.
print(math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9))
~~~

Điều này không có nghĩa phép cộng toán học sai, mà là **biểu diễn và phép toán máy không trùng hoàn toàn với số thực lý tưởng**. Tùy cách tính, sai số có thể tích lũy và ảnh hưởng quyết định.

Ví dụ thứ tự cộng có thể thay đổi kết quả float:

~~~python
a = [1e16, 1.0, -1e16]
left_to_right = sum(a)
more_stable = math.fsum(a)

print(left_to_right)  # Thường là 0.0 với float Python.
print(more_stable)    # 1.0.
~~~

`math.fsum` sử dụng kỹ thuật cộng chính xác hơn cho tổng các float, nhưng không thể tự phục hồi thông tin đã bị làm tròn trước khi truyền vào hàm. Hơn nữa, **kết quả được tính với độ chính xác cao hơn** có thể cần nhiều CPU hoặc thao tác hơn `sum`; cần đo chênh lệch thay vì suy từ tên hàm.

### 11.2. Sai số làm tròn và độ ổn định số

Giả sử cần tính \(f(x)\). Có ít nhất ba nguồn sai:

1. **Sai số đầu vào:** cảm biến, nhập liệu hoặc kết quả bước trước đã không chính xác.
2. **Sai số biểu diễn/làm tròn:** số được lưu trong số bit hữu hạn.
3. **Sai số thuật toán:** phép biến đổi làm khuếch đại sai số hoặc bỏ chi tiết số học.

Một **thuật toán ổn định số (numerically stable)** hạn chế mức khuếch đại sai số do phép toán trong phạm vi điều kiện của bài toán. Độ ổn định của thuật toán và **điều kiện của bài toán (conditioning)** là hai khái niệm khác nhau: có bài toán mà một thay đổi nhỏ ở đầu vào đã gây thay đổi lớn ở đầu ra, nên ngay cả thuật toán được triển khai tốt cũng phải báo giới hạn độ tin cậy.

Ví dụ với phép trừ hai số gần bằng nhau, kết quả có thể mất nhiều chữ số có nghĩa (*catastrophic cancellation*). Khi so sánh các thuật toán số học, chỉ số “thời gian nhanh” cần đi cùng thước đo như **sai số tuyệt đối, tương đối, residual** và tập kiểm thử bao gồm dữ liệu khó.

### 11.3. Mức chính xác khác với số chữ số được in

In `round(x, 2)` hoặc hiển thị hai chữ số thập phân **không làm phép tính trung gian chính xác hơn**. Việc chỉ định định dạng đầu ra khác với việc lựa chọn **kiểu số**, **quy tắc làm tròn** và **cách tính**.

Với tiền tệ, có thể dùng số nguyên đơn vị nhỏ nhất (ví dụ đồng hoặc xu tùy loại tiền) hoặc kiểu thập phân có quy tắc rõ ràng:

~~~python
from decimal import Decimal, ROUND_HALF_UP

price = Decimal("19.90")
tax_rate = Decimal("0.10")
tax = (price * tax_rate).quantize(
    Decimal("0.01"), rounding=ROUND_HALF_UP
)
total = price + tax

assert total == Decimal("21.89")
~~~

`Decimal("19.90")` lấy trực tiếp chuỗi thập phân để tránh việc nhập trước một float đã làm tròn. Đây chỉ là **ví dụ về cách biểu diễn và làm tròn**, không phải quy tắc tính thuế áp dụng cho mọi hệ thống; tiền tệ, pháp luật và nghiệp vụ có chính sách làm tròn cụ thể.

Trong bài toán yêu cầu **chính xác từng đơn vị**, không nên chủ động đổi sang float kém chính xác hơn chỉ để cải thiện tốc độ nếu điều đó vi phạm hợp đồng.

### 11.4. Giảm bit để tiết kiệm RAM và băng thông

Một hệ thống học máy hoặc xử lý tín hiệu có thể đổi từ lưu giá trị `float32` sang `float16`, `bfloat16` hoặc dữ liệu **quantized integer** để giảm dung lượng, tăng thông lượng trên phần cứng hỗ trợ và giảm băng thông bộ nhớ. Nhưng:

- **Dải số**, **độ phân giải** và **khả năng biểu diễn** thay đổi.
- Một phép toán có thể nhanh hơn trên phần cứng này nhưng chậm hơn trên phần cứng khác.
- Giá trị trung gian và tổng có thể cần kiểu có độ chính xác cao hơn để tránh lỗi tích lũy.
- Chất lượng đầu ra phải được đánh giá bằng thước đo phù hợp: sai số, độ chính xác mô hình, recall hoặc tiêu chí ngành.

Nếu mô hình dự báo mất 0,2 điểm phần trăm chất lượng sau quantization thì cần hỏi **0,2 điểm phần trăm của thước đo nào**, trên tập dữ liệu nào, có đáng đổi lấy lượng RAM và độ trễ tiết kiệm được không. Không thể chỉ so kích thước tệp mô hình rồi tuyên bố giải pháp tối ưu.

## 12. Nén dữ liệu: kích thước, CPU và chất lượng

### 12.1. Nén không mất dữ liệu

Với **lossless compression** như gzip hoặc PNG trong dạng sử dụng thông thường, dữ liệu được giải nén đúng bằng dữ liệu trước nén ở mức tương ứng của định dạng. Nén có thể giảm **lưu trữ** và **byte truyền**, nhưng tốn **CPU để nén/giải nén** và có thể cần bộ nhớ đệm.

~~~python
import gzip

raw = ("Computer science — dữ liệu, thuật toán, hệ thống. " * 500).encode(
    "utf-8"
)
packed = gzip.compress(raw, mtime=0)
restored = gzip.decompress(packed)
assert restored == raw

print("Raw bytes:", len(raw))
print("Compressed bytes:", len(packed))
~~~

Một dữ liệu có nhiều mẫu lặp thường dễ nén; dữ liệu đã được nén tốt hoặc bản mã gần ngẫu nhiên thường khó nén thêm. **Không có thuật toán nén lossless nào bảo đảm mọi đầu vào đều ngắn hơn**, vì số chuỗi bit ngắn hơn n bit không đủ biểu diễn duy nhất tất cả \(2^n\) chuỗi độ dài n.

Nếu đường truyền chậm, chi phí CPU nén có thể nhỏ hơn thời gian truyền tiết kiệm được. Nếu CPU đang quá tải hoặc nén không giảm được bao nhiêu byte, bật nén có thể làm tăng độ trễ.

### 12.2. Nén có mất dữ liệu

Với ảnh, âm thanh và video, **lossy compression** chấp nhận bỏ bớt thông tin để giảm kích thước. Mục tiêu không phải bảo toàn từng byte mà là đạt **chất lượng cảm nhận hoặc chất lượng sử dụng** đã được quy định.

| Dạng dữ liệu | Phương pháp ví dụ | Chi phí được giảm | Rủi ro chất lượng |
| --- | --- | --- | --- |
| Ảnh chụp | JPEG, AVIF/HEIC ở cấu hình có mất dữ liệu | Dung lượng lưu và truyền | Mờ, mất chi tiết, artifact |
| Âm thanh | AAC, Opus ở chế độ lossy | Bitrate | Mất chi tiết âm hoặc méo trong tình huống khó |
| Video | H.264/AVC, AV1, HEVC ở cấu hình lossy | Bitrate và lưu trữ | Chất lượng hình phụ thuộc bitrate và nội dung |
| Dữ liệu cảm biến | Lượng tử hóa hoặc giảm tần suất lấy mẫu | Số byte, băng thông và xử lý | Mất đỉnh tín hiệu hoặc sai thời gian |

Một ảnh được người xem đánh giá “vẫn rõ” chưa chắc còn phù hợp cho **OCR, nhận dạng vật thể hoặc đo đạc khoa học**. **Chất lượng cần giữ là thuộc tính của ứng dụng**, không phải một khái niệm chung cho mọi tệp ảnh.

### 12.3. Một pipeline có thể có nhiều lớp đánh đổi

Giả sử ứng dụng camera muốn gửi ảnh:

~~~mermaid
flowchart LR
    A["Ảnh gốc"] --> B["Chọn độ phân giải"]
    B --> C["Chọn codec và mức nén"]
    C --> D["Truyền qua mạng"]
    D --> E["Giải nén và xử lý"]
    E --> F["Đánh giá chất lượng đích"]
~~~

Giảm độ phân giải có thể tiết kiệm **RAM, CPU và băng thông**, nhưng cũng làm mất thông tin trước bước nén. Chọn codec mới có thể giảm bitrate nhưng tăng thời gian giải mã hoặc đòi thiết bị tương thích. Mỗi bước phải được đo trên **pipeline hoàn chỉnh**: không tối ưu từng công đoạn riêng rồi mặc định tổng thể cũng tối ưu.

**Lưu ý an toàn tài nguyên:** một tệp nén nhỏ có thể nở thành dữ liệu rất lớn khi giải nén. Với nguồn không tin cậy cần giới hạn **dung lượng sau giải nén**, thời gian và bộ nhớ, tránh trường hợp *decompression bomb*.

## 13. Mô hình chi phí hệ thống: bộ nhớ, I/O, cache và thời gian thực

### 13.1. Bài toán tồn tại khóa: lợi ích kỳ vọng của Bloom filter

Gọi:

- \(q\) là tỷ lệ truy vấn có khóa **thực sự tồn tại**.
- \(p\) là false-positive rate của Bloom cho khóa không tồn tại.
- \(t_f\) là thời gian kiểm tra Bloom.
- \(t_d\) là chi phí xác minh tại nguồn dữ liệu.

Nếu **mọi truy vấn trước đây đều phải đọc nguồn**, thời gian xấp xỉ mỗi truy vấn là \(t_d\). Dùng Bloom, các truy vấn có khóa tồn tại và những truy vấn âm bị false positive mới phải đọc nguồn. Tỷ lệ cần xác minh là:

\[
q+(1-q)p.
\]

Vậy kỳ vọng chi phí mô hình hóa:

\[
T_{\mathrm{with\ Bloom}}
\approx t_f+[q+(1-q)p]\,t_d.
\]

Lợi ích kỳ vọng nếu:

\[
t_f < (1-q)(1-p)\,t_d.
\]

Đây là một **điều kiện có giả định**: chi phí xác minh tại nguồn được coi là xấp xỉ như nhau và phép thử Bloom không gây tác động khác. Khi tỷ lệ truy vấn không tồn tại \(1-q\) cao và đọc nguồn đắt, khả năng có lợi tăng. Khi dữ liệu rất nhỏ trong cache, \(t_d\) thấp, filter có thể không đáng.

**Đặc biệt:** trong mô hình này, Bloom không làm thay đổi đáp án cuối cùng vì kết quả dương **vẫn được xác minh**. Xác suất false positive chỉ ảnh hưởng **số lần phải làm việc thêm**, không nhất thiết làm giảm độ chính xác đầu ra. Đây là ví dụ cần phân biệt **sai số của bộ lọc trung gian** với **sai số cuối cùng của hệ thống**.

### 13.2. Chỉ mục cơ sở dữ liệu: đọc nhanh nhưng ghi tốn hơn

Một chỉ mục B-tree, hash index hoặc cấu trúc tương ứng có thể giúp truy vấn chọn lọc tránh quét toàn bảng. Tuy vậy:

- Chỉ mục cần **dung lượng lưu trữ** và có thể chiếm cache/RAM khi sử dụng.
- Lệnh **INSERT/UPDATE/DELETE** có thể phải cập nhật thêm chỉ mục, tăng I/O và thời gian ghi.
- Khi dữ liệu và tỷ lệ truy vấn thay đổi, một chỉ mục từng hữu ích có thể ít giá trị.
- Trình tối ưu SQL có thể dùng **thống kê ước lượng** để chọn kế hoạch; việc ước lượng cardinality không có nghĩa **kết quả SQL trả về được phép gần đúng**.

Do đó không nên đánh giá index chỉ bằng một câu `SELECT` nhanh nhất. Phải đo **tổng phân bố đọc/ghi**, kích thước dữ liệu, chi phí tái xây và độ ổn định của truy vấn theo tải.

### 13.3. Bộ nhớ và bộ nhớ đệm nhiều tầng

Máy tính hiện đại có nhiều tầng: **thanh ghi và cache CPU**, RAM, SSD/HDD và hệ thống lưu trữ từ xa. Chúng khác nhau đáng kể về độ trễ, băng thông, dung lượng và chi phí.

Một thuật toán dùng \(O(n)\) bộ nhớ với truy cập tuần tự có thể chạy nhanh hơn một cấu trúc cũng \(O(n)\) bộ nhớ nhưng truy cập con trỏ phân tán, do **tính cục bộ cache (cache locality)**. Hai cận Big-O giống nhau **không nói hết** hiệu năng phần cứng.

Khi dữ liệu không vừa RAM, một thuật toán được thiết kế theo **số lần đọc/ghi khối (external-memory model)** có thể phù hợp hơn thuật toán tốt về số phép toán CPU nhưng liên tục truy cập ngẫu nhiên trên đĩa.

### 13.4. Tăng bộ nhớ đôi khi làm thời gian xấu hơn

Thêm cache, map hoặc bảng DP rất lớn có thể:

- Làm giảm cache hit ở các tầng phần cứng.
- Tăng số lần cấp phát và gánh nặng garbage collection.
- Dẫn đến **paging/swap**, gây độ trễ cực lớn.
- Làm tăng đồng bộ/khóa khi nhiều luồng truy cập chung.
- Gây nguy cơ hết RAM và bị hệ điều hành hủy tiến trình.

Vì vậy quan hệ “nhiều RAM hơn → nhanh hơn” là **xu hướng có điều kiện**, không phải một định luật. Một mảng nhỏ xử lý tuần tự đôi khi nhanh hơn một hash table lớn dù số phép kiểm tra lý thuyết nhiều hơn.

### 13.5. Độ trễ trung bình, P95 và tải đỉnh

Hai hệ thống có cùng độ trễ trung bình có thể khác nhau ở **đuôi phân bố (tail latency)**. Một cache làm phần lớn truy vấn rất nhanh nhưng đôi khi phải tải lại dữ liệu lớn, khiến P99 tăng. Trong ứng dụng tương tác, cần đo:

- P50, P95, P99 và thời gian tối đa theo khung đo phù hợp.
- Thông lượng khi số người dùng đồng thời tăng.
- Hàng đợi, retry, timeout và tỷ lệ lỗi.
- RAM đỉnh, GC, I/O đĩa và mạng.

Một thuật toán xấp xỉ đôi khi có độ trễ tốt hơn nhưng không đáp ứng tính đúng; một thuật toán chính xác có thể cần phân bố tải hoặc kiến trúc cache để đạt SLO. **Bài toán kiến trúc cần đồng thời thỏa yêu cầu tính đúng và hiệu năng**, không chỉ tối ưu một con số.

## 14. Đánh giá bằng benchmark và kiểm thử chất lượng

### 14.1. Chứng minh, đo hiệu năng và đo sai số là ba việc khác nhau

Một kết quả đáng tin cần tách rõ:

1. **Chứng minh/đặc tả:** thuật toán giữ những tính chất nào và dưới giả định gì?
2. **Benchmark:** thời gian và tài nguyên quan sát trên môi trường xác định là bao nhiêu?
3. **Đánh giá chất lượng:** với thuật toán xấp xỉ, kết quả gần đáp án chuẩn đến mức nào trên những đầu vào nào?

Không được lấy tốc độ xử lý của chương trình **đang cho đáp án sai** làm bằng chứng nó vượt trội so với phiên bản chính xác. Cũng không được lấy một benchmark đúng trên mười mẫu rồi suy ra bảo đảm xác suất cho mọi đầu vào.

### 14.2. Thiết kế tập dữ liệu đại diện

Một báo cáo hiệu năng tối thiểu nên mô tả:

| Yếu tố | Cần nêu | Ví dụ |
| --- | --- | --- |
| Kích thước n | Đơn vị của n và phạm vi | Số phần tử, số byte, số khóa phân biệt |
| Số thao tác Q/U | Tần suất truy vấn và cập nhật | 10.000 tra cứu, 100 cập nhật |
| Phân bố đầu vào | Ngẫu nhiên, có cấu trúc, đối kháng | 90% truy vấn âm, khóa trùng nhau |
| Tiền xử lý | Có tính thời gian xây chỉ mục không? | Xây `set`, đọc cache, khởi tạo thư viện |
| Môi trường | Runtime, CPU, RAM, hệ điều hành | Phiên bản Python, RAM khả dụng |
| Điều kiện tải | Một luồng hay nhiều luồng, có I/O không? | Thử trên máy rảnh và có tải |
| Số lần đo | Có warm-up, lặp và phân vị không? | Trung vị qua nhiều lần chạy |
| Chất lượng | Tiêu chí chính xác hoặc sai số | So kết quả với oracle, precision/recall |
| Trạng thái lỗi | Timeout, OOM, dữ liệu không hợp lệ | Không đổi lỗi thành giá trị 0 |

Với bài toán membership, nên đo cả truy vấn **có khóa**, **không có khóa**, **khóa trùng** và **độ dài khóa khác nhau**. Với bộ lọc Bloom, cần phân biệt tỷ lệ false positive **được yêu cầu** và tỷ lệ **đo trên tập truy vấn âm đại diện**.

### 14.3. Ví dụ benchmark thời gian trong Python

Đo riêng cách quét và cách dùng chỉ mục sau khi đã xây chỉ mục:

~~~python
from statistics import median
from time import perf_counter


def median_runtime(operation, repetitions: int = 9) -> float:
    if repetitions <= 0:
        raise ValueError("repetitions phải dương")

    operation()  # Warm-up; không tính vào thời gian báo cáo.
    times = []
    for _ in range(repetitions):
        start = perf_counter()
        operation()
        times.append(perf_counter() - start)
    return median(times)


for n in (100, 1_000, 10_000):
    ids = [f"id-{i}" for i in range(n)]
    query = "id-not-present"

    build_time = median_runtime(lambda: set(ids))
    index = set(ids)

    scan_time = median_runtime(lambda: contains_scan(ids, query))
    index_time = median_runtime(lambda: query in index)

    assert contains_scan(ids, query) == (query in index)
    print(n, build_time, scan_time, index_time)
~~~

Đoạn mã **đề xuất thí nghiệm**, không cung cấp kết quả cố định. Nó đo thời gian một số thao tác, nhưng với thao tác rất nhanh như `query in index`, sai số đo và overhead lời gọi có thể lớn so với thời gian thật. Để đo chính xác hơn, có thể dùng phép đo lặp nhiều thao tác trong một lần chạy, công cụ benchmark chuyên dụng và nhiều đợt độc lập.

Nếu muốn so **tổng chi phí cho Q truy vấn**, phải cộng thời gian xây chỉ mục theo đúng số lần thực tế nó được xây; chỉ so `scan_time` với `index_time` sẽ thiên vị chiến lược đã tiền xử lý.

### 14.4. Đo bộ nhớ: không đồng nhất kích thước object với RAM đỉnh

Trong Python, `sys.getsizeof(x)` thường cho biết **kích thước nông** của một object, không bao gồm toàn bộ đối tượng được tham chiếu. `tracemalloc` có thể theo dõi **cấp phát bộ nhớ được công cụ hỗ trợ trong môi trường Python**, nhưng không nên coi mọi giá trị đó tương đương với **RSS của tiến trình** hoặc tổng bộ nhớ native, GPU và thư viện ngoài.

Với bộ nhớ, cần định nghĩa:

- **Peak RSS** của tiến trình hay lượng bộ nhớ tăng thêm khi thực hiện một thao tác?
- Đầu vào đã có sẵn trong RAM hay phải tính chi phí tải vào?
- Có bao gồm bộ nhớ cache được chia sẻ, bộ đệm đĩa và cấu trúc dữ liệu trung gian?
- Dữ liệu có giải phóng sau khi xử lý không?

Nếu thuật toán một mảng giúp tiết kiệm 100 MiB theo phân tích nhưng lại tạo bản sao khác trong giao diện API, tổng RAM thực tế có thể không giảm tương ứng. **Đo tại ranh giới hệ thống cần tối ưu** mới đánh giá được tác động.

### 14.5. Đo độ chính xác một cách đúng nghĩa

Với một thuật toán có kết quả gần đúng, cần chuẩn bị:

1. **Đáp án tham chiếu** đáng tin trên tập kiểm thử; có thể là thuật toán chính xác chạy trên đầu vào nhỏ hoặc dữ liệu đã được xác minh.
2. **Thước đo phù hợp**: sai số tuyệt đối, tương đối, RMSE, recall@k, tỷ số xấp xỉ, false-positive rate...
3. **Phân bố ca thử**: dữ liệu thông thường, hiếm, đầu vào đối kháng và các trường hợp biên.
4. **Khoảng bất định** khi kết quả/thuật toán có ngẫu nhiên; không chỉ báo một con số từ một seed.
5. **Các ràng buộc không được vi phạm**: hợp lệ, nhất quán, không bỏ quyền kiểm tra, không làm sai giao dịch.

Nếu bộ lọc Bloom có **false positive** cho một khóa chưa thêm, đó là hành vi **được thiết kế có chủ đích**. Nếu bộ lọc tạo **false negative** cho khóa đã thêm trong mô hình chỉ thêm bình thường, đó là dấu hiệu vi phạm điều kiện bảo đảm hoặc lỗi triển khai. Hai loại kiểm thử không thể gộp thành “độ chính xác 99%” rồi bỏ qua hướng lỗi.

### 14.6. Phân tích tốc độ tăng và giới hạn benchmark

Giả sử thời gian chạy với n và 2n đo được lần lượt t và 2t. Điều đó **có thể gợi ý** hành vi gần tuyến tính trên phạm vi ấy, nhưng chưa chứng minh \(T(n)\in O(n)\). Cache, GC, độ dài khóa và phân phối đầu vào có thể che tốc độ tăng về lâu dài.

Hãy phối hợp **phân tích bước toán học** với **đồ thị thời gian theo n**, **độ lệch các lần đo** và **giới hạn bộ nhớ**. Cần tránh phép đo quá ngắn, cùng lúc có nhiều chương trình tranh chấp tài nguyên hoặc dữ liệu chỉ toàn trường hợp dễ.

## 15. Ngân sách sai số và rủi ro của một pipeline

### 15.1. Sai số có thể lan truyền qua nhiều bước

Giả sử pipeline có các công đoạn: **đọc dữ liệu → xử lý → lưu → tổng hợp → hiển thị**. Một bước làm tròn, một bước lấy mẫu và một bước nén có mất dữ liệu có thể tạo những dạng sai khác nhau. Không thể chỉ đặt “sai số toàn hệ thống ≤ 1%” nếu chưa nói **sai số áp dụng lên đại lượng nào** và **các bước tương tác thế nào**.

Với một số phép cộng kết quả xấp xỉ:

\[
\widehat{x}=\widehat{x}_1+\widehat{x}_2,\qquad
x=x_1+x_2,
\]

nếu \(|\widehat{x}_1-x_1|\le\varepsilon_1\) và \(|\widehat{x}_2-x_2|\le\varepsilon_2\), bất đẳng thức tam giác cho:

\[
|\widehat{x}-x|\le\varepsilon_1+\varepsilon_2.
\]

Đó là ví dụ sai số tuyệt đối cộng được **vì dạng phép toán là cộng**. Với phép nhân, chia, các phép biến đổi phi tuyến hoặc một mô hình rất nhạy với dữ liệu đầu vào, không thể tự cộng sai số theo cùng công thức mà không phân tích điều kiện số học.

### 15.2. Gộp nhiều xác suất lỗi

Giả sử bước A có biến cố lỗi \(E_A\) với xác suất không quá \(\delta_A\), bước B có biến cố lỗi \(E_B\) không quá \(\delta_B\). Dù hai biến cố **không độc lập**, bất đẳng thức hợp (*union bound*) vẫn cho:

\[
\Pr(E_A\cup E_B)
\le\Pr(E_A)+\Pr(E_B)
\le\delta_A+\delta_B.
\]

Vì vậy nếu ngân sách lỗi tổng là 1%, có thể phân bổ cho hai bước mỗi bước một mức nhỏ hơn, rồi chứng minh mức tổng theo cách phù hợp. Nhưng cần phân biệt **lỗi xác suất** với **vi phạm ràng buộc an toàn**: trong thao tác có hậu quả không thể chấp nhận, không nên chỉ định một tỷ lệ vi phạm dương nếu yêu cầu quy định không được sai.

### 15.3. Độ tươi dữ liệu là một chiều chất lượng khác

Một cache trả dữ liệu chính xác **cách đây năm phút** có thể là hợp lệ cho dự báo xu hướng theo giờ nhưng sai cho hiển thị **số ghế còn lại ngay lúc mua**. Mức sai không nằm ở phép cộng hoặc mô hình thống kê mà nằm ở **thời điểm dữ liệu**.

Hợp đồng hệ thống nên định nghĩa **freshness**, chẳng hạn “bản tổng hợp không cũ quá 60 giây” nếu nghiệp vụ chấp nhận, và cơ chế khi không lấy được dữ liệu mới. Trong hệ thống phân tán, tốc độ và tính nhất quán có thể có những ràng buộc bổ sung do trễ mạng và lỗi kết nối.

### 15.4. Phân biệt lỗi xử lý dữ liệu với lỗi nguồn

Nếu dữ liệu đầu vào bị thiếu hoặc sai, một thuật toán tính toán **chính xác tuyệt đối trên các byte đã nhận** vẫn có thể trả kết quả sai với thực tế. Vì thế chất lượng còn phụ thuộc:

- Quy tắc thu thập và làm sạch dữ liệu.
- Định dạng và mã hóa biểu diễn.
- Xử lý giá trị thiếu, ngoại lai, trùng bản ghi.
- Bảo đảm cập nhật nhất quán giữa nguồn và cache.
- Đối chiếu/hạch toán sau xử lý khi cần.

Không nên gọi một hệ thống “chính xác” chỉ vì thuật toán số học không có sai số, nếu **dữ liệu nguồn không đáp ứng tiền điều kiện**.

## 16. Bốn tình huống chọn đánh đổi trong thực tế

### 16.1. Tìm kiếm sản phẩm trên một dịch vụ thương mại

**Yêu cầu:** người dùng gõ từ khóa, hệ thống trả những sản phẩm liên quan với độ trễ thấp.

Các lựa chọn:

- **Quét toàn bộ danh mục** rồi tính mức liên quan: dễ xây baseline và kiểm tra, nhưng thời gian theo số sản phẩm có thể cao.
- **Inverted index** và cấu trúc chỉ mục: dùng thêm đĩa/RAM, tiền xử lý và chi phí cập nhật để tra cứu nhanh hơn; vẫn có thể tính kết quả chính xác theo một định nghĩa truy vấn nhất định.
- **Approximate nearest-neighbor search (ANN)** trên vector embedding: giảm thời gian hoặc bộ nhớ cho tìm ứng viên gần nhau, nhưng có thể **bỏ sót hàng xóm thật**. Cần đo **recall@k** so với tìm kiếm vector chính xác, không nói chung chung “độ chính xác 95%” nếu không định nghĩa k và khoảng cách.

Nếu thêm một bước xếp hạng học máy sau khi ANN lấy ứng viên, kết quả cuối cùng còn phụ thuộc **chất lượng embedding, recall ứng viên và mô hình xếp hạng**. Một thuật toán ANN tốt về recall chưa chắc đem lại kết quả tìm kiếm tốt nếu thước đo liên quan sản phẩm không trùng khoảng cách vector.

### 16.2. Bảng điều khiển giám sát hệ thống

**Yêu cầu:** hiển thị tỷ lệ lỗi, số lượng người dùng và độ trễ gần thời gian thực.

- Tính **tổng số yêu cầu** bằng bộ đếm nguyên có thể chính xác trong phạm vi một tiến trình, nhưng khi có nhiều tiến trình cần cơ chế **tổng hợp nhất quán**.
- Ước lượng **số người dùng phân biệt** có thể dùng sketch để giảm RAM; kết quả cần gắn với sai số.
- Ước lượng **phân vị độ trễ** có thể dùng histogram hoặc quantile sketch; chất lượng phụ thuộc cách chia bucket/cấu hình thuật toán.
- Lấy mẫu các sự kiện có thể giảm tải ghi/đọc nhưng cần tránh **thiên lệch mẫu**, chẳng hạn chỉ lấy dữ liệu của các yêu cầu thành công.

Một dashboard phục vụ quan sát có thể cho phép ước lượng; một **báo cáo hóa đơn** dùng số lượng giao dịch tính tiền thường không được phép kế thừa cùng cách ước lượng. Nên tách **luồng phân tích gần đúng** khỏi **nguồn dữ liệu giao dịch chính xác**.

### 16.3. Thiết bị có RAM thấp và mạng yếu

**Yêu cầu:** ứng dụng trên thiết bị nhỏ phải phản hồi đủ nhanh, lưu được dữ liệu và không vượt giới hạn pin/RAM.

Các phương án:

- Streaming từng khối thay vì tải toàn bộ tệp vào RAM.
- Chọn biểu diễn dữ liệu gọn, giảm overhead object và bản sao.
- Cache những mục dùng nhiều nếu bộ nhớ cho phép; đặt giới hạn và loại cache khi cần.
- Nén dữ liệu truyền nếu phần thời gian mạng tiết kiệm vượt CPU/điện năng nén.
- Quantization mô hình nếu chất lượng đầu ra vẫn đạt ngưỡng đã thử trên đúng thiết bị.

Cần đo **độ trễ toàn pipeline, RAM đỉnh, byte truyền, nhiệt/điện năng** nếu chúng là yêu cầu, chứ không chỉ đo thời gian CPU thuần. Một codec giảm 30% dung lượng nhưng làm thời gian giải mã tăng quá mức có thể **không phù hợp** trên phần cứng yếu.

### 16.4. Hệ thống thanh toán: những điều không được đem đánh đổi

Với số dư, quyền giao dịch và lịch sử thanh toán, những ràng buộc cứng thường bao gồm:

- Số tiền phải biểu diễn và làm tròn đúng quy tắc.
- Giao dịch không bị **ghi trùng** khi retry.
- Không được chấp nhận giao dịch khi quyền truy cập chưa được kiểm tra.
- Các phép cập nhật số dư phải thỏa ràng buộc về **tính nguyên tử và tính nhất quán**.

Có thể tăng tốc bằng **chỉ mục**, **batch**, **quản lý giao dịch**, **cấu trúc dữ liệu** và **phân bố tải** mà vẫn giữ đúng đắn. Không nên thay kiểm tra số dư bằng một cấu trúc có false positive như Bloom filter hay dùng số float xấp xỉ không theo chính sách. Nếu hệ thống có phần dashboard báo cáo, phần ấy có thể được phép ước lượng **tách biệt** với ledger thực tế.

## 17. Bài tập thực hành và đáp án định hướng

### Bài 1 — Tìm điểm hòa vốn của một chỉ mục

**Đề:** Đo trong cùng môi trường được kết quả minh họa:

- Xây chỉ mục mất 15 ms.
- Một lần quét danh sách tìm ID mất 2 ms.
- Một lần tra trên chỉ mục đã xây mất 0,01 ms.
- Chỉ mục cần thêm 40 MiB RAM.

Với Q truy vấn trên **dữ liệu không thay đổi**, số truy vấn nguyên tối thiểu bao nhiêu để tổng thời gian dùng chỉ mục **nhỏ hơn** quét?

**Gợi ý giải:**

\[
T_{\mathrm{scan}}=2Q,\qquad
T_{\mathrm{index}}=15+0.01Q.
\]

Yêu cầu \(15+0.01Q<2Q\), tức \(Q>15/1.99\approx7.54\). Vì Q nguyên nên **Q ≥ 8**. Tuy nhiên, nếu môi trường chỉ có 20 MiB RAM còn trống, cách dùng chỉ mục **không nằm trong miền khả thi** dù nhanh hơn về tổng thời gian. Nếu dữ liệu thay đổi giữa các truy vấn, phải cộng thêm chi phí cập nhật và bảo đảm nhất quán.

### Bài 2 — Cắt một bảng DP từ hai chiều xuống một chiều

**Đề:** Bài toán ba lô 0/1 có duy nhất một vật trọng lượng 2, giá trị 3, sức chứa W = 4. Hãy tính giá trị tối ưu và giải thích tại sao duyệt c từ thấp lên cao trong mảng một chiều có thể sai.

**Đáp án:** tối ưu là **3**, vì mỗi vật chỉ được chọn tối đa một lần. Nếu cập nhật `dp[2]=3` rồi `dp[4]=dp[2]+3=6` trong cùng lượt, đã dùng vật hai lần. Phải duyệt c **từ cao xuống thấp**, để `dp[c-w]` vẫn là trạng thái trước khi thêm vật hiện tại.

**Mở rộng:** nếu bài toán cho phép dùng mỗi loại vật không giới hạn lần, thứ tự tăng có thể phù hợp với một công thức khác. Cần chứng minh bất biến theo đúng **biến thể bài toán**, không chuyển code máy móc.

### Bài 3 — Kích thước bộ lọc Bloom

**Đề:** Dự kiến n = 100.000 khóa; false-positive rate p = 1%. Theo mô hình lý tưởng, cần bao nhiêu bit mỗi khóa, bao nhiêu KiB và khoảng bao nhiêu hàm băm?

**Gợi ý:** dùng \(m/n\approx-\ln p/(\ln2)^2\approx9.585\) bit/khóa; tổng khoảng **958.506 bit**, tương đương **117 KiB** trước overhead. \(k\approx(m/n)\ln2\approx6.64\), chọn **k = 7** gần tối ưu.

**Câu hỏi:** khi số khóa thật tăng lên gấp đôi nhưng m,k không đổi, false-positive rate còn được bảo đảm quanh 1% không? **Không**; xác suất bit đã bị đặt tăng, nên phải phân tích lại cấu hình và có thể cần xây lại filter.

### Bài 4 — Phân biệt “âm chắc chắn” và “dương cần xác minh”

**Đề:** Một dịch vụ có Bloom filter trước cơ sở dữ liệu. Hãy thiết kế quy trình trả lời truy vấn membership **chính xác**, dù Bloom có false positive.

**Gợi ý:**

~~~text
if bloom.might_contain(key) == False:
    return False   # Chắc chắn không có, nếu bộ lọc được đồng bộ đúng.
else:
    return query_database_exactly(key)
~~~

Điều kiện quan trọng: filter phải phản ánh **mọi khóa cần xét**, không được bỏ qua cập nhật thêm/xóa hoặc thay đổi thời điểm dữ liệu. Nếu Bloom là một snapshot cũ có thể thiếu khóa mới, nhánh âm không còn chắc chắn. Đây là chỗ đánh đổi tốc độ và bảo đảm **độ tươi dữ liệu**.

### Bài 5 — Tính chi phí kỳ vọng của Bloom

**Đề:** Có 20% truy vấn thực sự chứa khóa (q = 0,2); Bloom false-positive rate p = 0,01; kiểm tra Bloom mất \(t_f=0,1\) ms; tra nguồn chính xác mất \(t_d=5\) ms. Theo mô hình ở mục 13, thời gian kỳ vọng xấp xỉ bao nhiêu?

**Giải:**

\[
T_{\mathrm{Bloom}}
\approx0.1+[0.2+0.8(0.01)]\,5
=0.1+0.208(5)
=1.14\ \text{ms}.
\]

Không dùng Bloom: khoảng **5 ms**. Trong mô hình này, filter có lợi vì phần lớn truy vấn âm và chi phí đọc nguồn lớn. Đây chỉ là **phép tính theo giả định**, không thay cho benchmark độ trễ thực tế và chi phí cập nhật filter.

### Bài 6 — Số mẫu cần thiết với ràng buộc xác suất

**Đề:** Ước lượng tỷ lệ nhị phân bằng mẫu độc lập có hoàn lại. Muốn \(\varepsilon=0.02\) và \(\delta=0.01\), dùng cận Hoeffding thì cần ít nhất bao nhiêu mẫu?

**Gợi ý giải:**

\[
k\ge\frac{\ln(2/0.01)}{2(0.02)^2}
=\frac{\ln200}{0.0008}
\approx6622.90.
\]

Vì k nguyên, chọn **k ≥ 6623**. Hãy giải thích vì sao giảm ngưỡng sai số từ 0,05 xuống 0,02 làm số mẫu tăng mạnh theo \(1/\varepsilon^2\), ngay cả khi \(\delta\) giữ nguyên.

### Bài 7 — Chọn thước đo sai số phù hợp

**Đề:** Một thuật toán ước lượng số bản ghi cho kết quả 1.001 khi giá trị thật là 1.000; thuật toán khác cho kết quả 2 khi giá trị thật là 1. Hãy tính sai số tuyệt đối và tương đối.

**Đáp án:** trường hợp thứ nhất sai số tuyệt đối 1, tương đối 0,1%. Trường hợp thứ hai sai số tuyệt đối cũng 1 nhưng tương đối 100%. Chỉ nhìn sai số tuyệt đối có thể không phản ánh mức độ quan trọng của lỗi, đặc biệt gần 0. Với mục tiêu có thể bằng 0 cần định nghĩa riêng cách đánh giá.

### Bài 8 — Nhận diện phương án bị lấn át

**Đề:** Ba hiện thực có cùng đặc tả và được đo trên cùng workload:

| Phương án | Độ trễ | RAM phụ | Kết quả |
| --- | ---: | ---: | --- |
| A | 10 ms | 30 MiB | Chính xác |
| B | 7 ms | 20 MiB | Chính xác |
| C | 3 ms | 50 MiB | Gần đúng, có thể sai |

Phương án nào bị lấn át? Nếu yêu cầu kết quả chính xác và RAM ≤ 25 MiB, nên chọn gì?

**Gợi ý:** B **lấn át A** vì nhanh hơn và ít RAM hơn trong khi cùng tính đúng. C nhanh nhất nhưng không đáp ứng yêu cầu chính xác. Với ràng buộc đã nêu, **B** là lựa chọn khả thi trong ba phương án. Nếu yêu cầu chất lượng cho phép gần đúng và có RAM cao hơn, cần so C theo **thước đo sai số** trước khi quyết định.

### Bài 9 — Cache có TTL và tính đúng nghiệp vụ

**Đề:** Một hệ thống cache số ghế còn trống trong 60 giây; giá trị cache cho biết còn 2 ghế, nhưng hai người vừa mua hết chỗ. Có nên dùng dữ liệu cache ấy để **xác nhận bán thêm vé**?

**Gợi ý:** không. Dữ liệu cũ có thể chấp nhận để **hiển thị ước lượng trạng thái**, nhưng thao tác bán cần kiểm tra và cập nhật số lượng thật trong giao dịch phù hợp. Nếu hệ thống chỉ hiển thị “có thể còn chỗ” thì phải thông báo rõ đó là trạng thái không bảo đảm cho đến khi xác nhận.

### Bài 10 — Thiết kế một thử nghiệm có thể tái lập

**Đề:** Muốn chọn giữa quét tuyến tính, bảng băm và Bloom filter trước cơ sở dữ liệu, hãy lập kế hoạch benchmark.

**Gợi ý:** ghi n, số khóa phân biệt, tỷ lệ truy vấn tồn tại/không tồn tại, số lần cập nhật, dung lượng RAM, dữ liệu tĩnh hay động, thời gian xây index/filter, P50/P95/P99, chi phí truy vấn nguồn, số lần false positive. Chỉ được dùng Bloom làm **bộ lọc trước** rồi xác minh dương nếu hợp đồng yêu cầu trả lời chính xác. Tăng n, thay tỷ lệ truy vấn âm và thử cả đầu vào đối kháng thay vì chỉ đo một tập dữ liệu có lợi nhất cho một phương án.

## 18. Những nhầm lẫn cần tránh và quy trình lựa chọn

### 18.1. Các ngộ nhận phổ biến

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| “Thuật toán \(O(1)\) chắc chắn nhanh hơn \(O(n)\) với mọi n.” | Hằng số, tiền xử lý, cache và môi trường có thể khiến \(O(n)\) nhanh hơn khi n nhỏ. |
| “Dùng nhiều RAM luôn làm chương trình nhanh hơn.” | RAM lớn có thể tăng cache miss, GC, paging và cạnh tranh tài nguyên. |
| “Streaming nghĩa là phải ước lượng.” | Tính tổng và nhiều đại lượng khác có thể xử lý **chính xác** với bộ nhớ nhỏ. |
| “Giảm một chiều của bảng DP nghĩa là kết quả bị xấp xỉ.” | Có thể giữ **đúng tuyệt đối** nếu phụ thuộc và thứ tự cập nhật được bảo toàn. |
| “Bloom filter nói có là chắc chắn có.” | Dương chỉ là **có thể có**; âm mới chắc chắn không có trong mô hình chỉ thêm và đồng bộ đúng. |
| “Bloom 1% false positive nghĩa là 1% khóa đã thêm sẽ bị báo mất.” | False positive là **khóa không có nhưng bị báo có**, khác false negative. |
| “95% confidence nghĩa là một lần chạy có chứng chỉ chắc chắn nằm trong sai số.” | Bảo đảm xác suất dựa trên mô hình lấy mẫu qua các lần chạy ngẫu nhiên, không phải xác minh tuyệt đối cho một lần. |
| “Kết quả gần tối ưu được chứng minh và heuristic là một.” | Heuristic không tự có cận xấp xỉ trong trường hợp xấu nhất. |
| “Một sai số 1% có thể chấp nhận trong mọi nghiệp vụ.” | Mức sai số và hậu quả phụ thuộc đại lượng, giao dịch và chính sách. |
| “Float luôn đủ chính xác cho tiền tệ vì có nhiều chữ số.” | Phải chọn biểu diễn và chính sách làm tròn thỏa hợp đồng. |
| “Nén xong nhỏ hơn nên chắc chắn hệ thống nhanh hơn.” | Phải cộng thời gian nén/giải nén, CPU, RAM và ảnh hưởng chất lượng. |
| “Kết quả cache cũ là sai số thuật toán bình thường.” | Cần phân biệt **tính mới của dữ liệu** với sai số thống kê/số học và yêu cầu nhất quán. |
| “Benchmark một lần là đủ xác nhận Big-O.” | Big-O là lập luận về cận tăng trưởng; số đo chịu nhiễu và phạm vi máy/dữ liệu. |
| “Chỉ cần tối ưu thời gian, phần còn lại tính sau.” | RAM, tính đúng, lỗi, I/O, chi phí và khả năng mở rộng đều có thể là ràng buộc cứng. |

### 18.2. Checklist ra quyết định

Trước khi đưa một phương pháp mới vào chương trình, hãy trả lời theo thứ tự:

1. **Đặc tả:** đầu vào hợp lệ và đầu ra cần bảo đảm điều gì? Kết quả phải chính xác hay được phép ước lượng?
2. **Thước đo:** dùng thời gian tổng, P95/P99, thông lượng, RAM đỉnh, byte truyền hay năng lượng? Sai số được định nghĩa bằng công thức nào?
3. **Đầu vào và tải:** n là gì, có bao nhiêu truy vấn/cập nhật, dữ liệu có thay đổi và cần độ tươi thế nào?
4. **Chi phí vòng đời:** đã tính tiền xử lý, tạo chỉ mục, bảo trì cache, lỗi và khôi phục chưa?
5. **Ứng viên khả thi:** phương án nào đáp ứng **mọi ràng buộc cứng**, không chỉ có số benchmark đẹp?
6. **Bằng chứng đúng:** có chứng minh, đối chiếu với lời giải chuẩn hoặc kiểm tra độc lập cho các giả định quan trọng?
7. **Đánh giá lỗi:** với phương pháp xác suất, có mô hình, ngưỡng \(\varepsilon,\delta\), tập kiểm thử và đường xử lý khi kết quả không chắc chắn?
8. **Đo đạc:** đã đo trên nhiều n, nhiều dạng dữ liệu, ca xấu, cache nguội/nóng và trạng thái có tải?
9. **Vận hành:** có ngân sách RAM, CPU, giới hạn thời gian, xử lý timeout/OOM, theo dõi chất lượng và cơ chế quay lui không?

Khi các lựa chọn không lấn át nhau, hãy chọn dựa trên **ràng buộc được ưu tiên**, không có công thức chung rằng “thêm 10 MiB RAM phải đổi lấy 5 ms” hoặc “giảm độ chính xác 1% đáng đổi mọi lúc”. Một đánh đổi phù hợp với bài toán thống kê có thể không được phép với bài toán phân quyền hoặc thanh toán.

### 18.3. Kết luận của bài

**Thời gian, bộ nhớ và độ chính xác** là ba chiều quan trọng nhưng không độc lập hoàn toàn. Dùng chỉ mục hoặc cache thường lấy thêm dung lượng để tiết kiệm công việc lặp lại; thay đổi trạng thái quy hoạch động đôi khi giảm bộ nhớ **mà không mất chính xác**; bộ lọc Bloom và lấy mẫu có thể giảm tài nguyên khi **chấp nhận đúng kiểu sai số được đặc tả**; nén và số học hữu hạn yêu cầu phân tích chất lượng và độ ổn định.

Một lựa chọn tốt luôn bắt đầu từ **tính đúng**, sau đó xác định **giới hạn tài nguyên**, tìm các phương án **không bị lấn át** và đo trên **dữ liệu, số lần truy vấn và môi trường vận hành thực tế**. Nếu cần gần đúng, phải công bố **thước đo sai số, giả định và xác suất bảo đảm**; nếu cần tuyệt đối chính xác, nên tối ưu bằng thuật toán, cấu trúc dữ liệu, tổ chức bộ nhớ và kiến trúc thay vì lặng lẽ làm sai kết quả.

Tư duy ấy nối phân tích chi phí với **logic và tính đúng chương trình**, **biểu diễn thông tin**, **thuật toán và cấu trúc dữ liệu**, đồng thời giải thích những lựa chọn thực tế trong **hệ điều hành, mạng, cơ sở dữ liệu và dịch vụ xử lý dữ liệu**. Mục tiêu không phải tìm một thuật toán “tốt nhất” cho mọi hoàn cảnh, mà là tìm **lời giải đúng với yêu cầu và đáng giá trong ngân sách cụ thể**.
