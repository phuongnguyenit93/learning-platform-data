# Thu hẹp cặp ứng viên để giảm chi phí so sánh

Khi đối sánh hồ sơ khách hàng giữa hệ thống CRM và nền tảng bán hàng, hai dòng có tên, địa chỉ hoặc số điện thoại gần giống nhau **có thể** là cùng một người. Nhưng nếu đem **mọi dòng của nguồn A** so với **mọi dòng của nguồn B**, chi phí tính điểm sẽ tăng cực nhanh. Với 100.000 hồ sơ ở A và 200.000 ở B, ta có **20 tỷ cặp** có thể so sánh. Ngay cả khi một phép so tên và địa chỉ chỉ tốn một phần nhỏ mili-giây, việc xử lý hàng tỷ cặp cũng không phải một phương án dễ vận hành.

Bước **thu hẹp cặp ứng viên (candidate generation / blocking)** giúp chỉ đưa những cặp **có dấu hiệu đáng xem xét** vào giai đoạn tính độ tương đồng và ra quyết định. Ví dụ, có thể đề xuất cặp hồ sơ có cùng **thành phố + năm sinh**, hoặc cùng **bốn số cuối của điện thoại**. Các quy tắc này giảm khối lượng tính toán, nhưng đi kèm một rủi ro: **cặp thực sự cùng người có thể bị bỏ sót ngay từ bước chặn** nếu thành phố đã thay đổi, năm sinh thiếu hoặc số điện thoại được cập nhật.

Trong chương **Đối sánh thực thể** của module **DATA_QUALITY**, bài này hướng dẫn cân bằng **giảm chi phí** với **giữ khả năng tìm ra cặp đúng**. Người học thực hành thiết kế nhiều lượt blocking, hợp nhất và khử trùng cặp, tính **pair completeness**, **reduction ratio** và **candidate precision** trên dữ liệu có nhãn, lập trình **PostgreSQL/Java 17**, giám sát drift và xây quy trình kiểm soát chất lượng mà không tự động gộp nhầm hai thực thể.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **candidate generation** trong pipeline entity matching, phân biệt bước tạo cặp với bước **scoring** và **quyết định cùng thực thể**.
2. Xác định chính xác số cặp tiềm năng cho **cross-source matching** và **deduplication nội bộ một nguồn**.
3. Thiết kế quy tắc blocking theo **khóa chuẩn hóa, nhiều lượt (multi-pass), sorted neighborhood** hoặc phương pháp gần đúng, hiểu điều kiện áp dụng của từng cách.
4. Phân biệt **true match bị bỏ sót do blocking** với **false positive sinh ra ở bước đánh giá độ tương đồng**.
5. Tính đúng **pair completeness/recall ở tầng candidate**, **reduction ratio**, **candidate precision** và số cặp theo từng block.
6. Dùng PostgreSQL sinh, hợp nhất, lưu nguyên nhân và đo lường cặp ứng viên mà **không so toàn bộ tích Descartes trong triển khai lớn**.
7. Dùng Java 17 xây **chỉ mục ngược (inverted index)** theo blocking key và khử trùng cặp qua nhiều lượt.
8. Thiết kế các quy tắc bảo vệ quyền riêng tư, phiên bản hóa normalization, giám sát **hot blocks**, kiểm thử hồi quy và xử lý cặp thiếu bằng chứng.

## 2. Vấn đề hiệu năng: không thể so mọi cặp

Giả sử có hai bộ hồ sơ:

- Nguồn **A** có `n` bản ghi.
- Nguồn **B** có `m` bản ghi.

Nếu mỗi bản ghi A được đem so với mọi bản ghi B, số cặp là:

\[
P_{\text{cross}} = n \times m
\]

Với `n = 100.000`, `m = 200.000`:

\[
P_{\text{cross}} = 100000 \times 200000
= 20.000.000.000\text{ cặp}
\]

Nếu chỉ giữ **2 triệu cặp ứng viên**, tỷ lệ giảm số phép so so với toàn bộ tập cặp là:

\[
RR = 1-\frac{2.000.000}{20.000.000.000}
=99{,}99\%
\]

Mức giảm rất lớn nhưng **chưa đủ** để khẳng định chất lượng đối sánh tốt: có thể hệ thống đã loại cả những cặp thực sự cùng người. Phải đo song song **bao nhiêu true match được giữ lại**.

### 2.1. Đối sánh giữa hai nguồn và khử trùng trong một nguồn

| Bài toán | Không gian cặp cần xét | Công thức |
|---|---|---|
| **Cross-source** A ↔ B | Mọi A với mọi B | `n × m` |
| **Dedup nội bộ** một nguồn, không so một dòng với chính nó và không đếm hai chiều | Cặp bản ghi không thứ tự | `n(n−1)/2` |
| **Matching nhiều nguồn** | Các cặp giữa những nguồn được phép đối chiếu | Tổng các tích kích thước nguồn tương ứng, theo policy |
| **Giữa các phiên bản của cùng ID** | Có thể phải loại cặp lịch sử cùng phiên bản hoặc cặp không áp dụng | Phụ thuộc grain và mục đích |

**Đừng lấy số cặp nội bộ là `n²`** rồi tuyên bố tiết kiệm quá mức; phải loại `(x,x)` và cặp đối xứng `(a,b)/(b,a)` nếu kết quả chỉ cần cặp không thứ tự.

Với cross-source, cùng một chuỗi `customer_id` ở hai nguồn **không mặc định** là cùng người. ID có thể được cấp riêng từng nguồn; cần phạm vi `source_system`, `tenant` hoặc **định danh đã được quản trị** để tránh ghép sai.

## 3. Candidate generation nằm ở đâu trong quy trình?

Một quy trình điển hình:

~~~mermaid
flowchart TD
    A["Nguồn A và nguồn B"] --> B["Data profiling + xác nhận grain"]
    B --> C["Chuẩn hóa trường để tạo blocking key"]
    C --> D["Nhiều lượt candidate generation"]
    D --> E["UNION cặp và loại trùng cặp ứng viên"]
    E --> F["So sánh chi tiết: tên, địa chỉ, thời gian, ID"]
    F --> G["Tính điểm và mức tin cậy"]
    G --> H{"Chính sách quyết định"}
    H -- "Chắc chắn" --> I["Match theo quy tắc được duyệt"]
    H -- "Không khớp" --> J["Non-match"]
    H -- "Chưa chắc" --> K["Human review / UNKNOWN"]
    I --> L["Linkage, cluster, audit"]
    J --> L
    K --> L
    D --> M["Metrics: reduction và pair completeness"]
    L --> N["Giám sát / feedback / cải thiện rule"]
~~~

**Candidate generation** chỉ trả lời câu hỏi:

> “Cặp bản ghi này có đáng chi phí để đem so sánh chi tiết không?”

Nó **không trả lời**:

> “Hai bản ghi này chắc chắn là cùng một người?”

Một cặp có cùng năm sinh, thành phố và một phần số điện thoại vẫn có thể là **hai người khác nhau**. Ngược lại, một người có thể đổi số điện thoại, chuyển nơi ở hoặc bị nhập sai năm sinh. Bước chặn phải có **nhiều đường tìm ra cặp đúng**, còn bước scoring phải có **bằng chứng độc lập đủ mạnh** trước khi gộp.

### 3.1. Ba cấp kết quả khác nhau

| Tầng | Kết quả | Lỗi thường gặp |
|---|---|---|
| **Blocking** | Cặp có/không nằm trong tập ứng viên | **False negative ở candidate stage**: true match bị loại, scorer không bao giờ thấy |
| **Comparison/scoring** | Điểm tương đồng, đặc trưng và độ tin cậy | Gán điểm cao cho hai người có tên giống, hoặc điểm thấp cho một người đổi địa chỉ |
| **Decision/entity resolution** | MATCH / NON_MATCH / REVIEW, hoặc liên kết/cluster | Gộp nhầm người, tách một người thành nhiều hồ sơ, lan truyền lỗi qua clustering |

Một **candidate pair** có thể có điểm thấp sau khi so chi tiết; đó **không phải** là hệ thống blocking “sai” theo nghĩa phải không bao giờ tạo false candidate. Ngược lại, blocking càng gắt có thể làm ít cặp rác hơn nhưng bỏ sót người thật.

## 4. Chốt grain, phạm vi và nguồn nhãn trước khi thu hẹp

Trước khi tối ưu thuật toán, cần thống nhất:

| Câu hỏi | Ví dụ |
|---|---|
| Đang đối sánh thực thể gì? | **Một cá nhân khách hàng**, không phải một giao dịch |
| Một nguồn có thể có bao nhiêu dòng/người? | CRM có thể nhiều tài khoản trên một người |
| Cross-source hay dedup trong cùng nguồn? | CRM A so với checkout B |
| Tenant/source namespace? | Không đối sánh chéo tenant nếu contract không cho phép |
| Cặp giống nhau có cần kiểm tra không? | Hai người cùng họ tên và năm sinh vẫn là hai người |
| Cho phép nhiều-to-một không? | Tùy bài toán; không ép one-to-one nếu một người có nhiều hồ sơ hợp lệ |
| Nhãn đúng lấy từ đâu? | Tập đối chiếu được xác minh bởi dữ liệu có thẩm quyền/người kiểm duyệt |
| Dữ liệu được quan sát lúc nào? | `evaluated_at`, `snapshot_id`, rule/normalization version |
| Các thuộc tính có hợp pháp để dùng? | Kiểm soát quyền truy cập, mục đích sử dụng và lưu giữ dữ liệu cá nhân |

**Identity matching là một giả thuyết cần bằng chứng**, không phải thao tác xóa các dòng giống tên. Trong DATA_QUALITY, tính duy nhất của **bản ghi** và tính duy nhất của **thực thể thật** là hai vấn đề liên quan nhưng không hoàn toàn đồng nhất.

Nếu nguồn có ID đáng tin được cấp bởi một cơ quan/hệ thống thẩm quyền, có thể dùng để tạo blocking key mạnh. Tuy nhiên, lỗi nhập, định danh tái sử dụng, nguồn cấp sai hoặc quyền riêng tư vẫn phải được tính đến. Không coi mọi ID giống nhau là bằng chứng tuyệt đối trong mọi ngữ cảnh.

## 5. Bộ dữ liệu mẫu: sáu hồ sơ A và bảy hồ sơ B

Dùng một ví dụ nhỏ để **tính mọi cặp bằng tay và kiểm chứng bằng code**. Các giá trị `name_norm`, `city_norm` là kết quả của **một quy tắc chuẩn hóa đã được thử nghiệm**; ví dụ viết không dấu cho thuận tiện, nhưng không ngụ ý có thể xóa dấu tên tiếng Việt tùy ý trong production.

Hai nguồn dùng khóa bản ghi độc lập `A1..A6` và `B1..B7`. Cột `phone_last4` là **bốn chữ số cuối được cho phép dùng trong bài minh họa**, không phải định danh duy nhất.

### 5.1. Hồ sơ nguồn A

| a_id | name_norm | city_norm | birth_year | phone_last4 |
|---|---|---|---:|---|
| **A1** | Nguyen Minh Anh | HCM | 1990 | 1234 |
| **A2** | Tran Thi Binh | HN | 1988 | 2345 |
| **A3** | Le Quoc Cuong | DN | 1992 | 3456 |
| **A4** | Pham Gia Dung | HCM | 1985 | 4567 |
| **A5** | Hoang Ngoc Em | HN | 1995 | 5678 |
| **A6** | Vo Van Phuc | HCM | 1979 | 6789 |

### 5.2. Hồ sơ nguồn B

| b_id | name_norm | city_norm | birth_year | phone_last4 |
|---|---|---|---:|---|
| **B1** | Nguyen Minh Anh | HCM | 1990 | 1234 |
| **B2** | Tran Thi Binh | HN | 1988 | 2345 |
| **B3** | Le Quoc Cuong | **HUE** | 1992 | 3456 |
| **B4** | Pham Gia Dung | HCM | 1985 | **8888** |
| **B5** | Hoang Ngoc Em | HN | **NULL** | 5678 |
| **B6** | Nguyen Minh Anh | HCM | 1990 | **9000** |
| **B7** | Vo Van Phuc | HCM | **1980** | 6789 |

**Tập nhãn đúng (ground truth) của ví dụ**, giả định đã được xác minh độc lập:

| True match | Nguyên nhân quy tắc đơn lẻ có thể bỏ sót |
|---|---|
| **A1–B1** | Các trường mẫu đều khớp |
| **A2–B2** | Các trường mẫu đều khớp |
| **A3–B3** | Người thật đã đổi thành phố DN → HUE |
| **A4–B4** | Người thật đổi số điện thoại |
| **A5–B5** | Nguồn B thiếu năm sinh |

**A6 không có đối tác đúng ở B. B6 và B7 không có đối tác đúng ở A.** Trong **bộ dữ liệu mô phỏng này**, toàn bộ 42 cặp đã được gán đúng nhãn, nên có thể tính candidate precision mà không cần suy đoán rằng cặp “chưa được đánh nhãn” là sai. Trong dữ liệu thực, nhãn thường **không đầy đủ**, nên cần phương pháp đánh giá riêng.

Không phải người trùng tên là cùng người: **B6 có cùng họ tên, thành phố và năm sinh với A1 nhưng là người khác** theo bộ nhãn đã xác minh. **B7 chia sẻ bốn chữ số cuối với A6** nhưng cũng là người khác. Hai trường hợp này được đưa vào để kiểm tra khả năng phân biệt **candidate** với **verified match**.

Có `6 × 7 = 42` cặp cross-source, trong đó **5 cặp thật** và **37 cặp không cùng thực thể**.

## 6. Hai lượt blocking bổ sung cho nhau

Định nghĩa hai quy tắc tạo cặp. Chỉ dùng trường có giá trị đủ điều kiện; nếu thiếu, **bỏ qua lượt đó** cho bản ghi, không được ghép mọi giá trị NULL với nhau.

### 6.1. Lượt P1: cùng thành phố và năm sinh

\[
P_1(a,b)
=(a.city=b.city)\land(a.birth\_year=b.birth\_year)
\]

Chỉ dùng nếu cả **thành phố chuẩn hóa** và **năm sinh** đã có giá trị.

Các cặp sinh ra:

| Candidate | Lý do P1 | Có phải true match? |
|---|---|---|
| A1–B1 | HCM + 1990 | **Có** |
| A1–B6 | HCM + 1990 | **Không** |
| A2–B2 | HN + 1988 | **Có** |
| A4–B4 | HCM + 1985 | **Có** |

P1 tạo **4 cặp**, giữ **3/5 true match = 60,00%**. Nó **bỏ sót A3–B3** vì đổi thành phố và **A5–B5** vì B5 thiếu năm sinh.

**Lưu ý:** thành phố và năm sinh chỉ là blocking key tương đối rộng. Trong dữ liệu thật, một block `HCM + 1990` có thể chứa hàng chục nghìn người, nên cần đo **kích thước block** trước khi quyết định sử dụng.

### 6.2. Lượt P2: cùng bốn chữ số cuối điện thoại

\[
P_2(a,b)=(a.phone4=b.phone4)
\]

Chỉ dùng khi `phone_last4` có **đúng bốn chữ số** và được khai thác theo chính sách cho phép.

| Candidate | Lý do P2 | Có phải true match? |
|---|---|---|
| A1–B1 | 1234 | **Có** |
| A2–B2 | 2345 | **Có** |
| A3–B3 | 3456 | **Có** |
| A5–B5 | 5678 | **Có** |
| A6–B7 | 6789 | **Không** |

P2 tạo **5 cặp**, giữ **4/5 true match = 80,00%**. Nó phục hồi **A3–B3** và **A5–B5** mà P1 bỏ lỡ, nhưng **bỏ A4–B4** vì số điện thoại đã đổi.

**Bốn chữ số cuối không phải khóa định danh mạnh**, dễ đụng nhau trong dữ liệu lớn. Nó chỉ là một **tín hiệu tạo ứng viên** trong ví dụ, không được dùng một mình để quyết định cùng người. Với dữ liệu cá nhân thật, phải có thẩm quyền, phân quyền và quy tắc lưu trữ phù hợp; không đưa số điện thoại gốc lên log không cần thiết.

### 6.3. Hợp nhất P1 và P2

Dùng **UNION theo cặp ID**:

\[
C=C_{P1}\cup C_{P2}
\]

Hai cặp **A1–B1 và A2–B2** được cả P1 lẫn P2 sinh ra, nhưng chỉ cần **so chi tiết một lần** cho mỗi cặp.

\[
|C|=4+5-2=\boxed{7\text{ cặp}}
\]

Danh sách cuối:

| Cặp ứng viên | Nguồn tạo cặp | Nhãn thật trong ví dụ |
|---|---|---|
| **A1–B1** | P1 và P2 | MATCH |
| **A1–B6** | P1 | NON_MATCH |
| **A2–B2** | P1 và P2 | MATCH |
| **A3–B3** | P2 | MATCH |
| **A4–B4** | P1 | MATCH |
| **A5–B5** | P2 | MATCH |
| **A6–B7** | P2 | NON_MATCH |

**Kết quả:** **5 true match đều nằm trong 7 cặp ứng viên**, nhưng 2 cặp ứng viên không phải cùng người. Đây là kết quả tốt cho **bước thu hẹp**: không bỏ sót cặp đúng trong bộ ví dụ và giảm từ 42 xuống 7 cặp cần so chi tiết.

## 7. Đo chất lượng blocking bằng ba chỉ số chính

Đặt:

- \(\mathcal{U}\): tập **tất cả cặp có thể so** trong phạm vi áp dụng, kích thước \(|\mathcal{U}|\).
- \(\mathcal{T}\): tập cặp **thực sự cùng thực thể**, được xác minh.
- \(\mathcal{C}\): tập **cặp ứng viên** đã khử trùng sau mọi lượt blocking.

### 7.1. Pair completeness (PC): giữ được bao nhiêu true match?

Tên khác thường gặp: **blocking recall**.

\[
PC=\frac{|\mathcal{C}\cap\mathcal{T}|}{|\mathcal{T}|}
\]

Với P1: \(\,PC=3/5=60,00\%\).

Với P2: \(\,PC=4/5=80,00\%\).

Với UNION P1+P2: \(\,PC=5/5=\boxed{100,00\%}\).

**Rủi ro quan trọng nhất:** cặp true match bị loại **trước scorer** sẽ không bao giờ có cơ hội được phát hiện bằng điểm tương đồng, dù mô hình scoring có tốt đến đâu.

Nếu **không có true match** trong tập nhãn, mẫu số PC bằng 0 và phải báo **N/A**, không tự đặt 100%.

### 7.2. Reduction ratio (RR): đã giảm được bao nhiêu cặp?

\[
RR=1-\frac{|\mathcal{C}|}{|\mathcal{U}|}
\]

Với P1: \(RR=1-4/42=\boxed{90,48\%}\).

Với P2: \(RR=1-5/42=\boxed{88,10\%}\).

Với UNION: \(RR=1-7/42=\boxed{83,33\%}\).

**RR cao có thể là dấu hiệu xấu** nếu tương ứng với PC thấp. P1 “tiết kiệm” hơn UNION, nhưng bỏ mất hai trong năm true match. Không tối ưu giảm số cặp mà bỏ qua chi phí **false negative**.

### 7.3. Candidate precision / pair quality (PQ)

Nếu **tất cả cặp trong tập đánh giá đã có nhãn đáng tin**, có thể tính:

\[
PQ=\frac{|\mathcal{C}\cap\mathcal{T}|}{|\mathcal{C}|}
\]

P1: \(PQ=3/4=\boxed{75,00\%}\).

P2: \(PQ=4/5=\boxed{80,00\%}\).

UNION: \(PQ=5/7=\boxed{71,43\%}\).

Đây là **độ tinh sạch của tập candidate trong bộ ví dụ có nhãn đầy đủ**; nó **không phải precision của kết quả MATCH cuối**. Sau scoring, nhiều candidate bị loại và precision của **verified matches** có thể khác.

Trong production, khi **chỉ một phần cặp được gán nhãn**, không được coi mọi cặp không có nhãn là NON_MATCH để tính PQ. Có thể sử dụng **mẫu được kiểm duyệt với thiết kế lấy mẫu rõ ràng**, rồi công bố phạm vi/cỡ mẫu và độ bất định. Những true match **nằm ngoài candidate set** thường khó phát hiện; cần đánh giá hồi quy bằng bộ nhãn độc lập hoặc sampling từ vùng bị loại.

### 7.4. Bảng so sánh P1, P2, UNION

| Phương án | Số ứng viên | True match giữ lại | Pair completeness | Reduction ratio | Candidate precision trên mẫu |
|---|---:|---:|---:|---:|---:|
| **P1: city + birth_year** | 4 | 3/5 | **60,00%** | **90,48%** | **75,00%** |
| **P2: phone_last4** | 5 | 4/5 | **80,00%** | **88,10%** | **80,00%** |
| **P1 ∪ P2** | 7 | 5/5 | **100,00%** | **83,33%** | **71,43%** |
| **Không blocking** | 42 | 5/5 | 100,00% | 0,00% | 5/42 ≈ 11,90% |

**Tỷ lệ giảm mạnh không đồng nghĩa tổng thời gian hệ thống giảm đúng cùng tỷ lệ.** Cần tính chi phí **chuẩn hóa, tạo/chuyển chỉ mục, shuffle/partition, sinh cặp, loại trùng, scoring và IO**. Nhưng \(|\mathcal{C}|\) vẫn là một chỉ số đầu tiên rất hữu ích để kiểm soát quy mô.

### 7.5. Tác động của thêm lượt blocking

Nếu dùng **UNION** và các lượt mới chỉ **bổ sung cặp**, thì:

- Số ứng viên **không giảm**.
- Pair completeness trên **cùng tập nhãn** **không giảm**.
- Reduction ratio **không tăng**, vì tập cặp lớn hơn.
- Candidate precision **có thể tăng hoặc giảm**, tùy các cặp bổ sung có bao nhiêu true match.

Đây là tính chất toán học của hợp tập. Trong hệ thống thật, nếu có **cap mỗi block, top-K hoặc quota toàn cục**, quy tắc bổ sung có thể khiến một số cặp cũ bị đẩy ra. Khi đó không còn bảo đảm PC đơn điệu; cần đo lại kết quả cuối sau cap.

## 8. Chuẩn hóa khóa blocking mà không gộp nhầm thực thể

Trước khi tạo block, phải **chuẩn hóa từng trường theo contract**:

| Trường | Có thể làm | Cần tránh |
|---|---|---|
| **Thành phố** | Ánh xạ alias đã duyệt: `TP.HCM`, `Hồ Chí Minh` → `HCM` | Gộp `Đà Nẵng` và `Huế` vì gần nhau |
| **Năm sinh** | Parse năm hợp lệ từ dữ liệu đáng tin | Suy từ tuổi mơ hồ hoặc mặc định 1900 khi NULL |
| **Số điện thoại** | Chuẩn hóa định dạng quốc gia theo tiêu chuẩn và quyền sử dụng | Bỏ mã vùng/mã quốc gia tùy ý hoặc xem bốn số cuối là duy nhất |
| **Họ tên** | NFC, whitespace, xử lý viết tắt theo policy; lưu raw | Xóa dấu/chuyển âm tùy ý rồi coi tên giống là cùng người |
| **Email** | Chuẩn hóa domain, cách viết được provider cho phép | Tự xóa dấu chấm hoặc `+tag` trên mọi nhà cung cấp |
| **Mã định danh** | Giữ leading zero, namespace và version | Convert thành số làm mất `"00123"` |
| **Địa chỉ** | Thành phần địa lý có reference chuẩn | Xem chuyển nhà là bằng chứng không cùng người |

Nếu khóa của một lượt thiếu, có thể **bỏ lượt đó** nhưng vẫn cho bản ghi tham gia lượt khác. **Không tạo một block khổng lồ `NULL=NULL`**: hàng triệu dòng thiếu năm sinh sẽ bị so lẫn nếu hệ thống cố ghép tất cả giá trị rỗng với nhau.

### 8.1. Chuẩn hóa có phiên bản

Dữ liệu cần mang:

- `raw_value` hoặc tham chiếu raw.
- `normalized_value`.
- `normalization_rule_version`.
- `source_system`, `schema_version`, `snapshot_id`.
- `evaluated_at` và mốc hiệu lực nếu nguồn thay đổi cách mã hóa.

Một thay đổi trong normalizer có thể làm hai bản ghi trước kia nằm trong hai block khác nhau nay rơi vào cùng block, hoặc ngược lại. Vì vậy phải đánh giá **candidate set before/after** và giữ phiên bản, không thay thuật toán một cách âm thầm giữa các partition của cùng run.

## 9. Các chiến lược thu hẹp ứng viên

| Chiến lược | Cách làm | Điểm mạnh | Rủi ro/giới hạn |
|---|---|---|---|
| **Exact blocking key** | Cùng `city_norm + birth_year` | Dễ index, dễ giải thích | Sai khác một trường gây bỏ sót |
| **Multi-pass blocking** | UNION theo nhiều khóa khác nhau | Khắc phục điểm yếu của từng khóa | Tăng ứng viên và cần dedup |
| **Sorted neighborhood** | Sắp theo khóa gần nghĩa, xét cửa sổ lân cận | Bắt được lỗi chính tả/khoảng cách ký tự nhỏ | Thứ tự sắp xếp và window size ảnh hưởng recall |
| **Canopy clustering** | Dùng thước đo rẻ để tạo nhóm rộng, rồi scoring đắt trong nhóm | Cắt chi phí đặc trưng nặng | Ngưỡng canopy thấp/cao ảnh hưởng coverage |
| **Token/phonetic blocking** | Cùng token tên, âm đọc hoặc n-gram | Hữu ích khi tên không khớp ký tự chính xác | Tên phổ biến/họ giống nhau tạo hot block |
| **LSH/MinHash** | Hash xác suất để tìm chuỗi có Jaccard cao | Có thể tìm gần trùng trong tập lớn | Không bảo đảm mọi true match được giữ |
| **ANN/vector retrieval** | Tìm top-K gần nhất trên vector embedding | Bắt được tương đồng ngữ nghĩa/biểu diễn | Phụ thuộc embedding, chỉ mục, tuning và rủi ro bias |
| **Domain-specific keys** | Mã đơn/định danh đã quản trị, mã khách hàng của provider | Có thể mạnh và chính xác trong đúng scope | Namespace, ID thay đổi, ID giả hoặc tái sử dụng |

### 9.1. Sorted neighborhood là gì?

Giả sử tạo một khóa chuẩn hóa từ **tên và năm sinh**, sắp tất cả hồ sơ theo khóa, sau đó so các phần tử nằm trong **cửa sổ kích thước `w`**. Với `w=5`, mỗi dòng thường chỉ so với một số dòng lân cận thay vì mọi dòng của toàn tập.

Lợi thế: hai cách viết `"nguyen minh anh"` và `"nguyen min anh"` có thể ở gần nhau sau khi sắp. Rủi ro: hai tên cùng người có thể ở rất xa nếu tên đổi nhiều, hoặc có nhiều người trùng họ phổ biến. Với cross-source, cần đảm bảo chỉ xuất những cặp **A-B** theo contract, không tự tính các cặp không liên quan.

Dùng **nhiều khóa sắp xếp** (ví dụ tên, địa chỉ, điện thoại được che phù hợp) có thể bù rủi ro của một khóa. Cần kiểm tra cả các trường hợp **same-name different-people**.

### 9.2. Canopy, LSH và ANN không phải “phép màu”

Những kỹ thuật này có thể giảm so sánh khi tính độ tương đồng đắt, nhưng chúng **vẫn có false negative ở tầng candidate**. Top-K trên vector chỉ trả K hàng xóm gần nhất trong không gian biểu diễn; nếu true match đứng ngoài top-K hoặc embedding biểu diễn sai ngữ nghĩa, nó sẽ bị bỏ sót.

Phải ghi rõ:

- **Không gian đặc trưng** dùng để truy xuất.
- **Top-K, radius, threshold, số hash table/window size** và phiên bản.
- **Ground truth/holdout** để kiểm tra pair completeness.
- Khác biệt chất lượng theo **ngôn ngữ, vùng, nhóm tên phổ biến và nguồn dữ liệu**.
- Cơ chế fallback cho bản ghi có ít thông tin.

Một phương pháp học máy tạo candidate không miễn trừ trách nhiệm đánh giá và kiểm toán chất lượng dữ liệu.

## 10. PostgreSQL: tạo dữ liệu kiểm chứng

Các ví dụ chạy trong **một session PostgreSQL** với **TEMP TABLE**, không tác động dữ liệu sản xuất. `name_norm` minh họa trường đã chuẩn hóa, **không dùng để xác định true match**. Giả định `city_norm` đã được ánh xạ đúng theo reference data.

~~~sql
CREATE TEMP TABLE dq_demo_a (
    a_id TEXT PRIMARY KEY,
    name_norm TEXT NOT NULL,
    city_norm TEXT,
    birth_year INTEGER,
    phone_last4 TEXT
);

INSERT INTO dq_demo_a
    (a_id, name_norm, city_norm, birth_year, phone_last4)
VALUES
('A1','Nguyen Minh Anh','HCM',1990,'1234'),
('A2','Tran Thi Binh','HN',1988,'2345'),
('A3','Le Quoc Cuong','DN',1992,'3456'),
('A4','Pham Gia Dung','HCM',1985,'4567'),
('A5','Hoang Ngoc Em','HN',1995,'5678'),
('A6','Vo Van Phuc','HCM',1979,'6789');

CREATE TEMP TABLE dq_demo_b (
    b_id TEXT PRIMARY KEY,
    name_norm TEXT NOT NULL,
    city_norm TEXT,
    birth_year INTEGER,
    phone_last4 TEXT
);

INSERT INTO dq_demo_b
    (b_id, name_norm, city_norm, birth_year, phone_last4)
VALUES
('B1','Nguyen Minh Anh','HCM',1990,'1234'),
('B2','Tran Thi Binh','HN',1988,'2345'),
('B3','Le Quoc Cuong','HUE',1992,'3456'),
('B4','Pham Gia Dung','HCM',1985,'8888'),
('B5','Hoang Ngoc Em','HN',NULL,'5678'),
('B6','Nguyen Minh Anh','HCM',1990,'9000'),
('B7','Vo Van Phuc','HCM',1980,'6789');

-- Bộ nhãn được xác minh trong tình huống bài học.
CREATE TEMP TABLE dq_demo_truth (
    a_id TEXT NOT NULL REFERENCES dq_demo_a(a_id),
    b_id TEXT NOT NULL REFERENCES dq_demo_b(b_id),
    PRIMARY KEY (a_id,b_id)
);

INSERT INTO dq_demo_truth VALUES
('A1','B1'), ('A2','B2'), ('A3','B3'),
('A4','B4'), ('A5','B5');
~~~

**Cảnh báo về nhãn:** `dq_demo_truth` là kết quả giả định **đã được xác minh trên tất cả 42 cặp** trong dữ liệu mô phỏng. Trong môi trường thật, việc chỉ có danh sách match đã xác nhận không có nghĩa tất cả cặp khác là non-match; phải xây phương pháp gán nhãn và kiểm định phù hợp.

### 10.1. Kiểm tra điều kiện đầu vào

Trước khi sinh cặp, cần phân biệt **giá trị thiếu** với **giá trị không hợp lệ**:

~~~sql
SELECT
    COUNT(*) AS rows_a,
    COUNT(*) FILTER (
        WHERE city_norm IS NULL OR birth_year IS NULL
    ) AS unavailable_city_year_block,
    COUNT(*) FILTER (
        WHERE phone_last4 IS NULL
           OR phone_last4 !~ '^[0-9]{4}$'
    ) AS unavailable_phone_block
FROM dq_demo_a;
~~~

Chạy tương tự với `dq_demo_b`. Với dữ liệu mẫu, B5 thiếu năm sinh nên không tham gia P1, nhưng vẫn tham gia P2. Nếu một số điện thoại có `phone_last4='0000'`, đó là **chuỗi bốn ký tự**, không phải giá trị NULL; phải dựa trên hợp đồng nguồn để biết có phải sentinel hay số thật.

Trong hệ thống thực, nên kiểm tra **completeness/validity của các trường blocking** trước khi đánh giá kết quả. Nếu một nhóm nguồn thiếu thông tin, tỷ lệ blocking recall có thể giảm dù thuật toán không thay đổi.

## 11. PostgreSQL: sinh cặp theo hai lượt rồi khử trùng

Hai lượt được triển khai như **hai phép JOIN bằng khóa**, thay vì viết một `CROSS JOIN` trên toàn bộ tập lớn:

~~~sql
CREATE TEMP VIEW dq_demo_candidates AS
WITH candidate_hits AS (
    -- P1: cùng thành phố và năm sinh.
    SELECT
        a.a_id, b.b_id,
        'CITY_YEAR'::TEXT AS block_rule
    FROM dq_demo_a AS a
    JOIN dq_demo_b AS b
      ON a.city_norm = b.city_norm
     AND a.birth_year = b.birth_year
    WHERE a.city_norm IS NOT NULL
      AND a.birth_year IS NOT NULL

    UNION ALL

    -- P2: cùng bốn số cuối, sau khi kiểm tra đúng định dạng.
    SELECT
        a.a_id, b.b_id,
        'PHONE4'::TEXT AS block_rule
    FROM dq_demo_a AS a
    JOIN dq_demo_b AS b
      ON a.phone_last4 = b.phone_last4
    WHERE a.phone_last4 ~ '^[0-9]{4}$'
      AND b.phone_last4 ~ '^[0-9]{4}$'
)
SELECT
    a_id, b_id,
    ARRAY_AGG(
        DISTINCT block_rule ORDER BY block_rule
    ) AS block_rules
FROM candidate_hits
GROUP BY a_id, b_id;

SELECT
    a_id, b_id, block_rules
FROM dq_demo_candidates
ORDER BY a_id, b_id;
~~~

Kết quả:

| a_id | b_id | block_rules |
|---|---|---|
| A1 | B1 | `{CITY_YEAR,PHONE4}` |
| A1 | B6 | `{CITY_YEAR}` |
| A2 | B2 | `{CITY_YEAR,PHONE4}` |
| A3 | B3 | `{PHONE4}` |
| A4 | B4 | `{CITY_YEAR}` |
| A5 | B5 | `{PHONE4}` |
| A6 | B7 | `{PHONE4}` |

**`UNION ALL` ở bước lưu hit, `GROUP BY (a_id,b_id)` ở bước sau** cho phép:

- Không so cặp A1-B1 hai lần.
- Vẫn biết cặp được **những rule nào tạo ra**, giúp giải thích và đánh giá từng lượt.
- Đếm `COUNT(DISTINCT pair)` đúng thay vì đếm số lần candidate được tạo.
- Thêm nhiều lượt khác mà không làm thay đổi API output của scorer.

Với dữ liệu lớn, nên **materialize candidate pairs có khóa duy nhất** `(run_id,a_id,b_id)` hoặc `(a_snapshot,b_snapshot,a_id,b_id)` theo contract, lưu `block_rule_ids`, rồi tạo index phù hợp. `VIEW` của ví dụ tiện thực hành nhưng có thể tính lại JOIN mỗi lần truy vấn; không phải phương án duy nhất cho sản xuất.

### 11.1. Lưu cặp ứng viên và không nhầm ID

Một thiết kế bảng kết quả có thể có:

~~~sql
-- Schema minh họa; không cần chạy để hoàn thành ví dụ.
CREATE TABLE candidate_pairs (
    run_id TEXT NOT NULL,
    a_snapshot_id TEXT NOT NULL,
    b_snapshot_id TEXT NOT NULL,
    a_id TEXT NOT NULL,
    b_id TEXT NOT NULL,
    block_rule_ids TEXT[] NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, a_id, b_id)
);
~~~

Nếu các bản ghi thuộc cùng nguồn, cần quy ước thứ tự `left_id < right_id` để không lưu cả A-B và B-A. **Không đặt `UNIQUE(name_norm)`** hoặc `UNIQUE(phone_last4)` để “ngăn candidate trùng”: nhiều người có thể chia sẻ các thuộc tính đó.

Nếu các ID chỉ duy nhất trong từng tenant/source, khóa cặp lưu trong kết quả phải bổ sung **namespace**, nếu không một cặp có thể ghi đè cặp khác.

## 12. PostgreSQL: tính PC, RR và candidate precision

Tập nhãn mẫu được coi là đầy đủ, nên ta có thể JOIN candidate với ground truth để tính số true match đã giữ. **Chỉ dùng query này để đo precision khi tình trạng nhãn đầy đủ/đủ tin cậy được xác nhận.**

~~~sql
WITH universe AS (
    SELECT
        (SELECT COUNT(*)::NUMERIC FROM dq_demo_a) AS a_count,
        (SELECT COUNT(*)::NUMERIC FROM dq_demo_b) AS b_count
),
candidate_counts AS (
    SELECT
        COUNT(*)::NUMERIC AS candidate_count,
        COUNT(*) FILTER (
            WHERE t.a_id IS NOT NULL
        )::NUMERIC AS true_matches_retained
    FROM dq_demo_candidates AS c
    LEFT JOIN dq_demo_truth AS t
      ON t.a_id = c.a_id AND t.b_id = c.b_id
),
truth_counts AS (
    SELECT COUNT(*)::NUMERIC AS true_match_count
    FROM dq_demo_truth
)
SELECT
    u.a_count * u.b_count AS cartesian_pairs,
    c.candidate_count AS candidate_pairs,
    t.true_match_count,
    c.true_matches_retained,
    ROUND(
        100.0 * c.true_matches_retained
        / NULLIF(t.true_match_count, 0), 2
    ) AS pair_completeness_pct,
    ROUND(
        100.0 * (
            1.0 - c.candidate_count
                  / NULLIF(u.a_count * u.b_count, 0)
        ), 2
    ) AS reduction_ratio_pct,
    ROUND(
        100.0 * c.true_matches_retained
        / NULLIF(c.candidate_count, 0), 2
    ) AS candidate_precision_pct
FROM universe AS u
CROSS JOIN candidate_counts AS c
CROSS JOIN truth_counts AS t;
~~~

Kết quả:

| cartesian_pairs | candidate_pairs | true_match_count | true_matches_retained | pair_completeness_pct | reduction_ratio_pct | candidate_precision_pct |
|---:|---:|---:|---:|---:|---:|---:|
| **42** | **7** | **5** | **5** | **100,00** | **83,33** | **71,43** |

**Không đồng nhất “candidate precision 71,43%” với precision của bảng khách hàng sau gộp.** Sau blocking còn có bước so sánh chi tiết, điều kiện nghiệp vụ, ngưỡng/đối soát và giải quyết xung đột thực thể.

### 12.1. Đếm ứng viên theo từng lượt

Vì `block_rules` là một mảng lưu nguồn gốc của candidate, có thể tách ra để báo số cặp thuộc từng lượt:

~~~sql
SELECT
    rule_name,
    COUNT(*) AS generated_unique_pairs
FROM dq_demo_candidates AS c
CROSS JOIN LATERAL
    UNNEST(c.block_rules) AS r(rule_name)
GROUP BY rule_name
ORDER BY rule_name;
~~~

Kết quả:

| rule_name | generated_unique_pairs |
|---|---:|
| CITY_YEAR | **4** |
| PHONE4 | **5** |

Tổng **4 + 5 = 9 hit** khác **7 cặp ứng viên cuối** vì A1-B1 và A2-B2 được sinh bởi cả hai lượt. Nếu báo tổng hit thay cho tổng cặp cần scoring, dashboard sẽ **phóng đại workload thực**.

### 12.2. Đánh giá riêng một lượt bằng tập nhãn

Có thể chọn các cặp có chứa một rule:

~~~sql
SELECT
    c.a_id, c.b_id,
    t.a_id IS NOT NULL AS labeled_match
FROM dq_demo_candidates AS c
LEFT JOIN dq_demo_truth AS t
  ON t.a_id = c.a_id AND t.b_id = c.b_id
WHERE 'CITY_YEAR' = ANY(c.block_rules)
ORDER BY c.a_id, c.b_id;
~~~

Trong ví dụ CITY_YEAR có 4 cặp, 3 true match; muốn tính PC phải chia cho **5 true match của toàn universe**, không chia cho số true match **bên trong chính block** vì như thế sẽ biến recall thành 100% một cách vòng vo.

## 13. Hot block và chi phí thực tế

Một block chứa `a_b` dòng của A và `b_b` dòng của B sẽ sinh:

\[
\text{candidate hits của block } b=a_b\times b_b
\]

Ví dụ cùng thành phố và năm sinh:

- HCM/1990 có 8.000 hồ sơ A và 10.000 hồ sơ B → **80 triệu cặp trong một block**.
- DN/1992 có 40 hồ sơ A và 30 hồ sơ B → **1.200 cặp**.

Nếu chỉ lấy **số block** làm chỉ số quy mô, hai block đều được đếm 1 dù tác động khác nhau hàng chục nghìn lần.

### 13.1. PostgreSQL ước lượng tải trước khi JOIN

~~~sql
WITH a_blocks AS (
    SELECT
        city_norm, birth_year, COUNT(*) AS a_rows
    FROM dq_demo_a
    WHERE city_norm IS NOT NULL
      AND birth_year IS NOT NULL
    GROUP BY city_norm, birth_year
),
b_blocks AS (
    SELECT
        city_norm, birth_year, COUNT(*) AS b_rows
    FROM dq_demo_b
    WHERE city_norm IS NOT NULL
      AND birth_year IS NOT NULL
    GROUP BY city_norm, birth_year
)
SELECT
    a.city_norm, a.birth_year, a.a_rows, b.b_rows,
    (a.a_rows::NUMERIC * b.b_rows::NUMERIC)
        AS estimated_pairs
FROM a_blocks AS a
JOIN b_blocks AS b
  ON a.city_norm = b.city_norm
 AND a.birth_year = b.birth_year
ORDER BY estimated_pairs DESC, a.city_norm;
~~~

Với bộ mẫu, `HCM/1990` có 1 dòng A và 2 dòng B → **2 candidate hits**, `HN/1988` có 1×1 và `HCM/1985` có 1×1, tổng 4.

Dùng kiểu số đủ lớn để tính tích kích thước block; `a_rows::NUMERIC * b_rows::NUMERIC` giúp tránh vấn đề overflow của kiểu nguyên nhỏ khi ước lượng trên dữ liệu lớn.

### 13.2. Cách xử lý block quá đông

Một số hướng:

1. **Phân tầng theo khóa bổ sung** nếu thuộc tính có độ tin cậy tốt: ví dụ HCM/1990 thêm vùng/quận hoặc token tên.
2. **Đặt giới hạn cặp theo block** và ghi rõ số cặp bị loại; phải kiểm tra tác động tới recall.
3. **Dùng sorted neighborhood, LSH hoặc ANN** bên trong block rộng thay vì sinh toàn bộ tích Descartes.
4. **Tách các giá trị phổ biến** như `UNKNOWN`, `N/A`, `1900`, `HCM` khỏi các khóa mặc định nếu chúng chỉ là sentinel hoặc bucket thô.
5. **Phân vùng và xử lý song song** theo khóa có kiểm soát; chống skew khi một khóa quá lớn.
6. **Thêm lượt fallback** nhằm phục hồi true match bị bỏ vì split block quá mạnh.

Một quy tắc **“mọi block trên 10.000 cặp đều bỏ”** có thể giúp pipeline nhanh hơn nhưng làm rơi true match ở những nhóm dân số đông. Không làm thế khi chưa đo **recall theo block size/source/cohort** và có phương án thay thế.

## 14. Java 17: dựng chỉ mục ngược thay vì so toàn bộ cặp

Ví dụ Java 17 dưới đây dùng chính dữ liệu ở mục 5. Nó xây **hai chỉ mục từ B**:

- `city+birth_year → danh sách B`.
- `phone_last4 → danh sách B`.

Với từng bản ghi A, chương trình chỉ lấy **các B thuộc block tương ứng**, hợp cặp qua `Map<Pair, Set<Rule>>`. Chương trình **không thực hiện vòng lặp so mọi A với mọi B** để tạo candidate.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class EntityCandidateBlocking {
    record Person(
        String id,
        String nameNorm,
        String cityNorm,
        Integer birthYear,
        String phoneLast4
    ) {}

    record Pair(String aId, String bId)
            implements Comparable<Pair> {
        @Override
        public int compareTo(Pair other) {
            int a = aId.compareTo(other.aId);
            return a != 0 ? a : bId.compareTo(other.bId);
        }
    }

    static String cityYearKey(Person p) {
        if (p.cityNorm() == null
                || p.birthYear() == null) {
            return null;
        }
        // Mã city từ catalog mẫu không chứa ký tự phân cách.
        return p.cityNorm() + "|" + p.birthYear();
    }

    static String phoneKey(Person p) {
        String value = p.phoneLast4();
        if (value == null || !value.matches("[0-9]{4}")) {
            return null;
        }
        return value;
    }

    static void index(
        Map<String, List<Person>> index,
        String key,
        Person person
    ) {
        if (key != null) {
            index.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(person);
        }
    }

    static void addCandidate(
        Map<Pair, Set<String>> candidates,
        Person a,
        Person b,
        String rule
    ) {
        Pair pair = new Pair(a.id(), b.id());
        candidates.computeIfAbsent(
            pair, ignored -> new LinkedHashSet<>()
        ).add(rule);
    }

    public static void main(String[] args) {
        List<Person> sourceA = List.of(
            new Person("A1","Nguyen Minh Anh","HCM",1990,"1234"),
            new Person("A2","Tran Thi Binh","HN",1988,"2345"),
            new Person("A3","Le Quoc Cuong","DN",1992,"3456"),
            new Person("A4","Pham Gia Dung","HCM",1985,"4567"),
            new Person("A5","Hoang Ngoc Em","HN",1995,"5678"),
            new Person("A6","Vo Van Phuc","HCM",1979,"6789")
        );
        List<Person> sourceB = List.of(
            new Person("B1","Nguyen Minh Anh","HCM",1990,"1234"),
            new Person("B2","Tran Thi Binh","HN",1988,"2345"),
            new Person("B3","Le Quoc Cuong","HUE",1992,"3456"),
            new Person("B4","Pham Gia Dung","HCM",1985,"8888"),
            new Person("B5","Hoang Ngoc Em","HN",null,"5678"),
            new Person("B6","Nguyen Minh Anh","HCM",1990,"9000"),
            new Person("B7","Vo Van Phuc","HCM",1980,"6789")
        );

        // Chỉ mục ngược: giữ DANH SÁCH người theo khóa, không
        // dùng Map<String, Person> làm mất những người cùng block.
        Map<String, List<Person>> bByCityYear =
            new HashMap<>();
        Map<String, List<Person>> bByPhone =
            new HashMap<>();
        for (Person b : sourceB) {
            index(bByCityYear, cityYearKey(b), b);
            index(bByPhone, phoneKey(b), b);
        }

        Map<Pair, Set<String>> candidates =
            new TreeMap<>();

        for (Person a : sourceA) {
            String cityKey = cityYearKey(a);
            if (cityKey != null) {
                for (Person b : bByCityYear.getOrDefault(
                        cityKey, List.of())) {
                    addCandidate(
                        candidates, a, b, "CITY_YEAR");
                }
            }

            String phone = phoneKey(a);
            if (phone != null) {
                for (Person b : bByPhone.getOrDefault(
                        phone, List.of())) {
                    addCandidate(
                        candidates, a, b, "PHONE4");
                }
            }
        }

        // Chỉ phục vụ kiểm chứng bộ dữ liệu mô phỏng có nhãn đầy đủ.
        Set<Pair> truth = Set.of(
            new Pair("A1","B1"),
            new Pair("A2","B2"),
            new Pair("A3","B3"),
            new Pair("A4","B4"),
            new Pair("A5","B5")
        );

        long cityHits = 0;
        long phoneHits = 0;
        long retainedTrue = 0;
        for (var entry : candidates.entrySet()) {
            Set<String> rules = entry.getValue();
            if (rules.contains("CITY_YEAR")) cityHits++;
            if (rules.contains("PHONE4")) phoneHits++;
            boolean labeledMatch = truth.contains(entry.getKey());
            if (labeledMatch) retainedTrue++;

            System.out.printf(
                "%s-%s rules=%s labeled_match=%s%n",
                entry.getKey().aId(),
                entry.getKey().bId(),
                String.join(",", rules), labeledMatch);
        }

        long allPairs =
            (long) sourceA.size() * sourceB.size();
        long candidatePairs = candidates.size();

        double reductionRatio =
            100.0 * (1.0 - candidatePairs / (double) allPairs);
        double pairCompleteness =
            100.0 * retainedTrue / truth.size();
        double candidatePrecision =
            100.0 * retainedTrue / candidatePairs;

        System.out.printf(Locale.ROOT,
            "cartesian=%d p1=%d p2=%d union=%d "
            + "truth=%d true_retained=%d%n",
            allPairs, cityHits, phoneHits, candidatePairs,
            truth.size(), retainedTrue);
        System.out.printf(Locale.ROOT,
            "PC=%.2f%% RR=%.2f%% PQ=%.2f%%%n",
            pairCompleteness, reductionRatio,
            candidatePrecision);
    }
}
~~~

Kết quả cuối:

~~~text
A1-B1 rules=CITY_YEAR,PHONE4 labeled_match=true
A1-B6 rules=CITY_YEAR labeled_match=false
A2-B2 rules=CITY_YEAR,PHONE4 labeled_match=true
A3-B3 rules=PHONE4 labeled_match=true
A4-B4 rules=CITY_YEAR labeled_match=true
A5-B5 rules=PHONE4 labeled_match=true
A6-B7 rules=PHONE4 labeled_match=false
cartesian=42 p1=4 p2=5 union=7 truth=5 true_retained=5
PC=100.00% RR=83.33% PQ=71.43%
~~~

### 14.1. Giới hạn của chương trình mẫu

- Chương trình minh họa **candidate generation**, chưa thực hiện similarity scoring hoặc quyết định MATCH. `labeled_match` chỉ được dùng để **đánh giá với tập nhãn có sẵn**.
- Với dữ liệu thực, số `B` trong một block phổ biến có thể rất lớn; ngay cả dùng index, số candidate vẫn là tích của kích thước hai block. Cần giám sát và chia block.
- Không dùng `phone_last4` như khóa khách hàng duy nhất. Đây là một ví dụ kỹ thuật với chuỗi giả, chưa phải hướng dẫn sử dụng dữ liệu cá nhân ngoài phạm vi cho phép.
- `cityYearKey` ghép chuỗi bằng `|` vì tập mã thành phố mẫu không chứa ký tự đó. Production nên dùng **record/tuple key có kiểu rõ ràng** hoặc encoding có tiền tố độ dài để tránh khóa ghép bị nhập nhằng.
- Nếu một nguồn bị thiếu một trường, **không dùng chuỗi `"NULL"` làm giá trị khối chung**. Trường thiếu nên bỏ qua lượt tương ứng và đếm coverage.
- Nếu chạy đa luồng/phân tán, cần khử trùng `(run_id,a_id,b_id)` ở storage và quản lý một snapshot/version nhất quán.
- Nếu tập nhãn không đầy đủ, các biểu thức tính PQ/PC trong mã chỉ cho kết quả **trên tập được xác minh**, không đại diện tự động cho toàn bộ tập thực.

## 15. Scoring sau blocking: vì sao candidate không phải quyết định?

Một hệ thống hoàn chỉnh cần so chi tiết các cặp được giữ:

| Đặc trưng so sánh | Ví dụ | Cách đọc |
|---|---|---|
| **Tên** | Jaro–Winkler, token similarity, n-gram | Tên phổ biến hoặc transliteration có thể tạo điểm cao cho người khác |
| **Ngày sinh** | Bằng nhau, lệch ngày/tháng, thiếu | Có thể bị nhập sai; không phải hard-negative mặc định |
| **Địa chỉ** | Thành phần có cấu trúc, vị trí hoặc lịch sử thay đổi | Chuyển nhà có thể hợp lệ |
| **Điện thoại** | Cùng định danh đã kiểm soát, khác phiên bản, cùng số đuôi | Trùng bốn số cuối không đủ chứng minh |
| **Email/định danh nguồn** | Trường có thẩm quyền và phạm vi rõ | Cần đối chiếu namespace và chia sẻ tài khoản |
| **Thời gian hiệu lực** | Hai hồ sơ cùng tồn tại ở mốc nào? | Phải căn thời gian và nguồn |
| **Ngữ cảnh liên kết** | Hợp đồng, hộ gia đình, tổ chức | Có thể liên quan nhưng không phải cùng cá nhân |

**A1–B6** là trường hợp một cặp được sinh vì cùng thành phố, năm sinh và tên, nhưng nhãn cho thấy **khác người**. **A6–B7** có bốn số cuối điện thoại trùng nhau và tên giống, nhưng cũng khác người; nếu gộp chỉ vì gần giống, hệ thống sẽ tạo lỗi accuracy và uniqueness ở cấp thực thể.

Trong nhiều ứng dụng, **một người có nhiều hồ sơ** hoặc **một tài khoản do nhiều người dùng chung**. Phải định nghĩa rõ entity (cá nhân, hộ, tài khoản, tổ chức) và cardinality trước khi suy luận. **Không tự dùng transitive closure** để gộp A~B và B~C thành một người nếu quy tắc ghép không hỗ trợ; một false edge có thể làm lan truyền lỗi toàn cluster.

## 16. Đánh đổi recall, chi phí và độ công bằng

### 16.1. Vì sao hard blocking dễ bỏ sót người thật?

Cùng một người có thể:

- Di chuyển giữa các thành phố, như A3–B3.
- Đổi số điện thoại, như A4–B4.
- Thiếu năm sinh ở một nguồn, như A5–B5.
- Có tên transliteration/viết tắt khác.
- Có địa chỉ lịch sử nhưng được chuẩn hóa theo phường/quận mới.
- Có sự khác biệt cách lưu số 0 đầu trong ID, timezone hoặc cách viết Unicode.
- Bị merge hoặc split hồ sơ ở một nguồn nhưng chưa đồng bộ sang nguồn kia.

Dùng **AND của quá nhiều thuộc tính** làm khóa chặn có thể cho RR rất cao nhưng PC thấp. **OR của nhiều lượt blocking** thường phục hồi cặp đúng, đổi lại tăng chi phí. Nên có một **tập trường hợp khó (hard cases)** trong ground truth để tránh chỉ tối ưu trên các hồ sơ rất dễ ghép.

### 16.2. Đánh giá theo nhóm, không chỉ trung bình

Pair completeness trung bình 98% có thể che nhóm:

- Hồ sơ có tên viết khác ngôn ngữ.
- Người đổi tỉnh/thành phố.
- Khách hàng thiếu số điện thoại vì chính sách riêng tư.
- Hồ sơ được nhập tay có nhiều lỗi.
- Dữ liệu từ một source mới hoặc phiên bản schema mới.

Cần phân nhóm theo **source, completeness profile, thay đổi địa chỉ, ngôn ngữ/chuẩn hóa và cohort nghiệp vụ được phép phân tích**. Giám sát chất lượng theo nhóm phải tránh làm lộ dữ liệu nhạy cảm; chỉ công bố aggregate có ngưỡng bảo vệ phù hợp.

Không xem việc một nhóm có ít candidate là dấu hiệu tốt mặc định. Có thể đó là nhóm **không đủ thuộc tính để được tìm thấy**.

## 17. Giám sát pipeline candidate generation

Một contract giám sát nên ghi:

| Trường | Ý nghĩa |
|---|---|
| `run_id`, `dataset_version` | Lần chạy và ảnh nguồn |
| `a_snapshot_id`, `b_snapshot_id` | Hai tập dữ liệu được ghép |
| `blocking_rule_version` | Phiên bản các lượt tạo cặp |
| `normalization_version` | Phiên bản khóa biểu diễn |
| `index_build_at`, `evaluated_at` | Khi tạo index và chấm kết quả |
| `candidate_pair_key`, `block_rule_ids` | Cặp và các lượt tạo ra nó |
| `candidate_generation_status` | COMPLETE/PROVISIONAL/FAILED theo run |
| `source_key_coverage` | Tỷ lệ hồ sơ đủ điều kiện cho từng lượt |
| `labels_version`, `evaluation_cohort` | Nhãn và phạm vi kiểm định |
| `reason_code`, `owner`, `change_ticket` | Truy vết sự cố/rule change |

Các KPI quan trọng:

| KPI | Cách tính | Vì sao cần? |
|---|---|---|
| **Candidate count** | Số cặp duy nhất sau UNION | Đo workload scoring |
| **Candidate hits by rule** | Số cặp từng lượt sinh ra | Tìm lượt quá rộng hoặc ít hiệu quả |
| **Reduction ratio** | 1 − unique candidate / possible pairs | Đo mức giảm không gian tìm kiếm |
| **Pair completeness** | Labeled true pairs còn trong candidate / all labeled true pairs | Bảo vệ recall ở tầng blocking |
| **Candidate precision (có nhãn đầy đủ)** | Labeled true candidate / candidate | Đo mức tinh gọn; không thay final precision |
| **Record candidate coverage** | Số record có ít nhất một candidate / số record áp dụng | Phát hiện record bị cô lập; không đồng nghĩa record không có true match |
| **No-block-key rate** | Record thiếu tất cả khóa blocking được phép / tổng record | Cảnh báo completeness |
| **Hot block max/p95** | Số cặp theo mỗi block và phân vị | Chống skew và bùng nổ cặp |
| **Pair generation latency** | Thời gian từ snapshot sẵn sàng tới ứng viên hoàn tất | Liên hệ timeliness |
| **Candidate set churn** | Cặp thêm/bớt giữa hai phiên bản tương ứng | Phát hiện ảnh hưởng từ thay normalizer/rule |
| **Downstream unresolved rate** | Candidate còn REVIEW / tổng candidate được scoring | Tác động tới năng lực vận hành |

Không lấy **record candidate coverage** làm **blocking recall**. Một hồ sơ A có thể được đưa vào candidate nhờ ghép với người sai, trong khi **true counterpart của nó vẫn bị bỏ sót**.

### 17.1. Cảnh báo minh họa

- **HIGH:** pair completeness trên bộ nhãn holdout giảm dưới ngưỡng được chủ dữ liệu phê duyệt sau khi đổi blocking rule.
- **HIGH:** một block phát sinh lượng cặp vượt khả năng scoring, gây chậm pipeline.
- **WARNING:** no-block-key rate tăng mạnh trong một nguồn mới; có thể do thay schema hoặc lỗi normalize.
- **WARNING:** candidate count giảm đột ngột nhưng số hồ sơ nguồn không giảm; có thể đang **bỏ sót** vì key mapping lỗi.
- **UNKNOWN:** nguồn nhãn không đủ tin cậy để xác định tác động recall; cần lấy mẫu/đánh giá bổ sung.

Không đặt ngưỡng toàn hệ thống chỉ dựa trên dữ liệu mẫu 6×7. Ngưỡng sản xuất cần dựa vào rủi ro, SLA, dung lượng và giá trị của các true match bị bỏ sót.

## 18. Incremental matching, backfill và tính kịp thời

Nếu mỗi giờ có 1.000 hồ sơ mới, không nhất thiết phải tạo lại mọi candidate của cả hệ thống. Có thể:

1. Ghi nhận **thực thể/bản ghi mới hoặc thay đổi**, kèm version và snapshot.
2. Tính lại các blocking key **đã thay đổi**.
3. Cập nhật **chỉ mục B** theo khóa cũ và khóa mới.
4. Sinh candidate liên quan tới các bản ghi bị ảnh hưởng.
5. Hủy hoặc đánh dấu cặp cũ không còn được tạo bởi rule hiện tại theo policy.
6. Chạy scorer/review và phát hành kết quả có `run_id`, version, lineage.

### 18.1. Rủi ro của index cũ

Nếu A3 vừa chuyển DN → HUE mà B chưa được index lại, một rule city-based có thể:

- Phát sinh cặp sai dựa trên giá trị cũ.
- Bỏ sót cặp mới đáng lẽ được tìm thấy.
- Tạo kết quả không tái lập khi hai phía được cập nhật ở các thời điểm khác nhau.

Cần **pin snapshot** của hai nguồn hoặc mô tả rõ chính sách eventual consistency. Mỗi lần đánh giá phải biết các giá trị blocking key **có hiệu lực ở mốc nào**. Với nguồn late arrival, có thể ghi kết quả **PROVISIONAL**, rồi tính lại theo watermark/grace khi đủ dữ liệu.

### 18.2. Khi thay thuật toán hoặc policy

Ví dụ thêm lượt tên gần đúng để phục hồi các cặp có số điện thoại lẫn địa chỉ thay đổi. Không nên âm thầm thay `blocking_rule_version=v1` bằng v2 mà giữ nguyên các finding cũ:

- Lưu tập candidate và metric v1.
- Chạy v2 trên **cùng snapshot và tập nhãn holdout** để so PC, RR, hot block, workload.
- Xác định các cặp **newly generated** và **dropped**.
- Đánh giá tác động đến các match/merge đã được quyết định.
- Phê duyệt cutover; lưu `result_version` và quy trình rollback.

**Một candidate mới được sinh sau backfill** không có nghĩa kết luận cũ “không bao giờ sai”. Cần để người vận hành truy được tại sao v1 không sinh cặp và tại sao v2 sinh cặp.

## 19. Xử lý rủi ro quyền riêng tư và gộp nhầm

Dữ liệu thực thể thường chứa thông tin cá nhân. Candidate generation có thể phơi lộ những thuộc tính nhạy cảm nếu index hoặc debug log lưu thẳng tên, số điện thoại, email, địa chỉ.

Một số biện pháp:

- Giới hạn **mục đích và quyền truy cập** dữ liệu cần thiết cho đối sánh.
- Lưu `person_id`, `candidate_pair_id`, `block_rule_id` thay cho in toàn bộ PII vào log.
- Kiểm tra thời gian lưu **candidate cache/index** và xóa theo chính sách.
- Không coi **hash không muối** của số điện thoại/email là ẩn danh mạnh: giá trị thuộc miền nhỏ có thể bị dò dictionary. Phải đánh giá phương án privacy-preserving linkage thích hợp với yêu cầu và đối tác.
- Không gộp tự động khi có mâu thuẫn mạnh hoặc chứng cứ chưa đủ.
- Cho phép **manual review** và ghi nhận lý do chỉnh sửa một liên kết sai.
- Bảo vệ tính nhất quán nếu một liên kết sai đã lan tới các bảng downstream.

Lợi ích của blocking không chỉ là giảm CPU. Nó còn là cách **giới hạn phạm vi dữ liệu được truy xuất/so sánh**, nhưng không thay thế kiểm soát truy cập, dữ liệu tối thiểu và quản trị định danh.

## 20. Những sai lầm thường gặp

| Cách làm sai | Hậu quả | Cách làm đúng |
|---|---|---|
| Chọn block cực nhỏ vì RR tăng | True match đổi địa chỉ/điện thoại bị bỏ | Đo pair completeness trên hard cases |
| Xem candidate là MATCH | Gộp nhầm người có tên hoặc số đuôi giống nhau | Tách candidate, scoring, quyết định |
| Chỉ có một lượt city + birth year | Bỏ người chuyển nhà hoặc thiếu năm sinh | Multi-pass/fallback có kiểm định |
| Dùng `NULL=NULL` để tạo block | Tạo khối khổng lồ của hồ sơ thiếu dữ liệu | Bỏ lượt thiếu key, đo coverage |
| Đếm tổng hit qua nhiều lượt là số candidate | Đếm lại cùng cặp | GROUP BY cặp, giữ danh sách rule tạo |
| Dùng tên/phone_last4 làm UNIQUE ID | Nhiều người có thể chia sẻ | Dùng ID theo grain và scope |
| Đổi normalizer không có version | Kết quả cùng snapshot không tái lập | Pin version/golden tests |
| Tính PQ bằng cách coi mọi unlabeled là NON_MATCH | Đánh giá sai khi nhãn thiếu | Lấy mẫu đã kiểm chứng và nêu giới hạn |
| Chỉ đo RR, không đo PC | Báo thành công dù bỏ nhiều true match | Theo dõi cả hai |
| Hard cap block rồi không báo cặp bị loại | Mất recall âm thầm | Ghi cap/drop count và kiểm định PC |
| INNER JOIN với tập đã match rồi gọi đó là toàn bộ dữ liệu | Bỏ record không có candidate | Báo coverage trên toàn input |
| Gộp cluster theo cạnh gần giống không kiểm soát | False edge lan truyền qua transitive closure | Review/constraint ở tầng entity resolution |
| Dùng index dữ liệu cũ cho snapshot mới | Candidate thiếu hoặc không còn đúng | Đồng bộ index/as-of và rebuild có version |
| In PII đầy đủ vào debug log | Rủi ro lộ thông tin | Mask/ID/role-based access |
| Xóa candidate cũ sau cập nhật rule | Không thể giải thích khác biệt lịch sử | Lưu lineage và run-version theo policy |

## 21. Bài tập thực hành

Một hệ thống muốn ghép bốn hồ sơ của **SRC_X** với năm hồ sơ **SRC_Y**. Hợp đồng quy định **cross-source** và mỗi cặp đúng trong tập ví dụ đã được xác minh.

| x_id | city_norm | birth_year | phone_last4 |
|---|---|---:|---|
| **E1** | HCM | 1990 | 1111 |
| **E2** | HN | 1988 | 2222 |
| **E3** | DN | 1992 | 3333 |
| **E4** | HCM | 1979 | 4444 |

| y_id | city_norm | birth_year | phone_last4 |
|---|---|---:|---|
| **F1** | HCM | 1990 | 1111 |
| **F2** | HN | 1988 | 2222 |
| **F3** | HUE | 1992 | 3333 |
| **F4** | HCM | 1990 | 9999 |
| **F5** | HCM | 1980 | 4444 |

Tập true match **đã xác minh** là `E1–F1`, `E2–F2` và `E3–F3`. **E4 không có true counterpart** trong SRC_Y; F4 và F5 không phải cùng người với bất kỳ hồ sơ SRC_X nào.

Áp dụng:

- **P1:** bằng nhau theo `(city_norm,birth_year)`.
- **P2:** bằng nhau theo `phone_last4` hợp lệ.
- **FINAL:** hợp hai lượt, chỉ giữ **một dòng cho mỗi cặp**, có thể lưu nhiều `block_rule_ids`.

**Câu hỏi**

1. Có bao nhiêu cặp trong tích Descartes SRC_X × SRC_Y?
2. Liệt kê các cặp do P1 tạo ra và các cặp do P2 tạo ra.
3. Liệt kê tập ứng viên cuối sau UNION, số cặp trùng giữa hai lượt và các cặp là **false candidates**.
4. Tính **pair completeness**, **reduction ratio** và **candidate precision** của P1, P2 và UNION trên bộ nhãn đủ.
5. Nếu chỉ tối ưu RR, bạn sẽ chọn P1 hay P2? Vì sao quyết định đó chưa đủ?
6. E3–F3 có thể được phục hồi bởi lượt nào? Vì sao P1 bỏ qua?
7. Vì sao E4–F5 không được tự động gộp dù có `phone_last4=4444`?
8. Nếu SRC_Y có 10.000 dòng HCM/1990 và SRC_X có 3.000 dòng cùng block, block P1 có bao nhiêu candidate hits? Cần biện pháp gì?
9. Nếu một hồ sơ mới thiếu cả `city_norm`, `birth_year` và `phone_last4`, nên xử lý candidate như thế nào?
10. Viết truy vấn PostgreSQL hoặc mã Java để hợp nhất nhiều lượt bằng **khóa cặp**, giữ nguồn tạo cặp, và đề xuất ít nhất tám metadata để audit.
11. Nếu chỉ có **các true match đã xác nhận** mà chưa xác minh các cặp khác, có được tính candidate precision bằng cách xem unlabeled = NON_MATCH không?
12. Sau khi thêm lượt tên gần đúng, tập candidate tăng từ 5 lên 9; true match giữ lại vẫn là 3. Tính RR mới và giải thích vì sao PC không đổi.

### Đáp án gợi ý

1. \(\,4\times5=\boxed{20}\) cặp có thể so.
2. **P1:** E1–F1, E1–F4, E2–F2 → **3 cặp**. **P2:** E1–F1, E2–F2, E3–F3, E4–F5 → **4 cặp**.
3. **UNION = 5 cặp**: E1–F1, E1–F4, E2–F2, E3–F3, E4–F5. Hai cặp do **cả hai lượt** sinh là E1–F1 và E2–F2. Hai false candidate là **E1–F4 và E4–F5**.
4. Với **3 true match** đã xác minh:

   | Phương án | Candidate | True giữ | PC | RR | PQ trên mẫu |
   |---|---:|---:|---:|---:|---:|
   | P1 | 3 | 2 | 2/3 = **66,67%** | 1−3/20 = **85%** | 2/3 = **66,67%** |
   | P2 | 4 | 3 | 3/3 = **100%** | 1−4/20 = **80%** | 3/4 = **75%** |
   | UNION | 5 | 3 | 3/3 = **100%** | 1−5/20 = **75%** | 3/5 = **60%** |

5. **P1 có RR lớn hơn**, nhưng bỏ sót E3–F3. Nếu bỏ sót một người thật có chi phí cao, có thể ưu tiên P2 hoặc UNION. Cần chính sách rủi ro, chi phí so sánh và tập nhãn đánh giá.
6. **P2** phục hồi E3–F3 vì cùng phone_last4=3333; P1 bỏ vì DN ≠ HUE dù hai bản ghi được xác minh là cùng thực thể.
7. Bốn số cuối có thể trùng ngẫu nhiên; thông tin tên, địa chỉ, ngày sinh và các chứng cứ khác cần được so và kiểm chứng trước khi gộp.
8. \(\,3.000\times10.000=\boxed{30.000.000}\) candidate hits. Cần phân tích **hot block**, split bằng thuộc tính đáng tin, sorted neighborhood/ANN/fallback và đo lại recall.
9. Ghi `NO_BLOCK_KEY/UNKNOWN_CANDIDATE_COVERAGE`, không cho mọi NULL vào một block; có thể tìm từ nguồn được phép khác, chuyển review hoặc bổ sung dữ liệu, giữ lý do không sinh candidate.
10. Dùng `UNION ALL` các lượt, sau đó `GROUP BY (x_id,y_id)` và `ARRAY_AGG(DISTINCT rule)`; hoặc Java `Map<Pair,Set<Rule>>`. Metadata gồm `run_id`, `source`, `snapshot_id`, `x_id`, `y_id`, `block_rule_ids`, `blocking_rule_version`, `normalization_version`, `generated_at`, `label_version`, `scoring_status`, `reason_code`.
11. **Không.** Thiếu nhãn không chứng minh non-match; phải đánh giá trên tập được kiểm duyệt và nêu mức bao phủ nhãn.
12. Với 9 cặp trên 20, \(\,RR=1-9/20=\boxed{55\%}\). PC vẫn **3/3=100%** vì không bổ sung true match, trong khi workload tăng từ 5 lên 9. Cần xem lượt mới có giá trị ở những cohort hoặc trường hợp khó khác không.

## 22. Checklist triển khai

- [ ] Đã chốt **thực thể cần nhận diện, grain, source namespace, cardinality** và phạm vi hợp pháp.
- [ ] Đã có **snapshot/as-of** và ID bản ghi bền vững ở hai nguồn.
- [ ] Đã chuẩn hóa blocking key có **version**, không tự gộp thông tin khác nghĩa.
- [ ] Đã thiết kế **nhiều lượt** phục hồi lỗi thiếu trường, chuyển nơi ở/đổi điện thoại.
- [ ] Đã ghi **cặp ứng viên duy nhất** và các `block_rule_ids` đã tạo cặp.
- [ ] Đã đo **pair completeness + reduction ratio** trên bộ nhãn có phạm vi rõ.
- [ ] Đã tránh coi mọi **unlabeled** là NON_MATCH khi dữ liệu gán nhãn không đầy đủ.
- [ ] Đã đo **hot block, record candidate coverage, no-block-key rate, workload**.
- [ ] Đã có **scoring/review độc lập**, không gộp người chỉ vì cùng blocking key.
- [ ] Đã kiểm tra **false merge, hard cases và chênh chất lượng theo source/cohort**.
- [ ] Đã kiểm soát **PII, logging, retention, phân quyền và provenance**.
- [ ] Đã có kế hoạch **rollback, backfill, pin version và đối soát downstream** khi đổi rule.

## 23. Ghi nhớ

- **Blocking/candidate generation** làm giảm số cặp cần so, **không xác nhận** hai bản ghi cùng thực thể.
- Không gian cặp cross-source là **`n×m`**; dedup trong một nguồn là **`n(n−1)/2`** nếu loại tự so và cặp đối xứng.
- Đo **pair completeness** để kiểm soát true match bị bỏ và **reduction ratio** để kiểm soát chi phí; không chỉ tối ưu một trong hai.
- **Multi-pass UNION** thường giúp khôi phục match bị mất vì thiếu hoặc thay đổi một trường, nhưng làm tăng số cặp và cần khử trùng.
- **Null, sentinel, normalization sai và hot block** có thể tạo bùng nổ hoặc cắt mất candidate đúng.
- PostgreSQL dùng **JOIN theo blocking key + UNION ALL + GROUP BY cặp**; Java dùng **inverted index + Map<Pair,Set<Rule>>**.
- Không dùng **phone_last4, tên hoặc thành phố/năm sinh** như bằng chứng duy nhất để gộp; candidate cần scorer, dữ liệu thẩm quyền và review.
- Mọi metric, candidate set và kết quả phải gắn với **snapshot, version, tập nhãn và as-of** để phục vụ data profiling, kiểm tra bất thường và tái lập.

Trong **DATA_QUALITY**, thu hẹp cặp ứng viên là bước cân bằng giữa **khả năng phát hiện đúng thực thể** và **chi phí so sánh**. Một giải pháp hiệu quả vừa giảm khối lượng xử lý, vừa không loại mất các cặp cùng người do dữ liệu thiếu, thay đổi hoặc đến muộn. Khi kết hợp nhiều lượt blocking, đo recall và reduction minh bạch, thực hành SQL/Java và quản trị kết quả có phiên bản, pipeline có thể phát hiện trùng thực thể đáng tin hơn mà vẫn bảo vệ **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của dữ liệu.
