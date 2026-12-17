# Phân biệt funnel theo người dùng, phiên, đơn hàng và tài khoản

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **grain (đơn vị đếm)** của một funnel và phân biệt **user**, **session**, **order** và **account** trước khi tính conversion.
2. Xác định đúng **entry population, numerator, denominator, cửa sổ thời gian** và các điều kiện đi qua từng bước.
3. Tính và diễn giải **tỷ lệ chuyển đổi toàn hành trình (overall conversion)**, **chuyển đổi giữa hai bước (step-to-step)**, **drop-off**, cùng sự khác biệt giữa các funnel dù dùng chung event log.
4. Nhận diện khi nào hành vi có thể trải qua **nhiều phiên**, khi nào một phiên có **nhiều đơn**, và khi nào **một tài khoản có nhiều người dùng**.
5. Phân biệt **milestone funnel** (đã từng đạt từng mốc) với **strict sequence funnel** (đi qua đúng thứ tự trong cửa sổ).
6. Tránh **JOIN explosion, COUNT thay vì COUNT DISTINCT, mẫu số sau treatment, survivorship bias, sessionization không nhất quán** và đếm sai đơn hoàn tiền.
7. Lập bảng funnel tái lập bằng **Python/pandas** hoặc **R/base R**, có kiểm tra số lượng và sự kiện theo thời gian.
8. Chọn grain phù hợp với quyết định kinh doanh, cấu trúc randomization, kết quả người dùng và guardrails.

Trong module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong chương **Funnel và chuyển đổi**, việc chọn **đúng đơn vị phân tích** quan trọng không kém chọn công thức thống kê.

> **Một hệ thống có thể đồng thời đạt 50% chuyển đổi theo người dùng, 31,82% theo phiên, 66,67% theo tài khoản và 66,67% thanh toán theo đơn. Các tỷ lệ này không mâu thuẫn; chúng đo những mẫu số khác nhau.**

**Lưu ý phạm vi:** Các tài khoản, user, phiên, đơn và sự kiện trong bài là **dữ liệu giả định hoàn toàn để dạy học**, không phải thông tin nội bộ, tỷ lệ vận hành hay mô tả tính năng đã được xác nhận của một sản phẩm thực tế.

## 1. Funnel là gì và tại sao phải nói rõ grain?

Một funnel là cách mô tả hành trình từ **một tập đơn vị đủ điều kiện bắt đầu** đến các **mốc giá trị hoặc trạng thái tiếp theo**. Mỗi bước có một quy tắc nhận diện; mỗi đơn vị có thể đi qua hoặc không đi qua bước đó trong cửa sổ quan sát.

Với một tập đơn vị \(U\) và các mốc \(S_0,S_1,\dots,S_K\):

\[
N_k=\#\{u\in U:\ u\text{ đạt mốc }S_k\text{ theo quy tắc funnel}\}.
\]

Nếu các bước được tổ chức thành một funnel thực sự **lồng nhau**:

\[
N_0\ge N_1\ge \dots\ge N_K.
\]

Ta định nghĩa:

\[
\boxed{\mathrm{OverallConversion}_k=\frac{N_k}{N_0}}
\]

và:

\[
\boxed{\mathrm{StepConversion}_k=\frac{N_k}{N_{k-1}}}
\quad(N_{k-1}>0).
\]

Tỷ lệ rơi rụng bước:

\[
\mathrm{StepDropoff}_k=1-\mathrm{StepConversion}_k.
\]

Các đại lượng **không có cùng mẫu số**. Ví dụ, “75% người đã vào checkout hoàn tất thanh toán” **không tương đương** “75% người dùng đầu funnel thanh toán”.

### 1.1. Grain là gì?

**Grain** là câu trả lời cho:

> “Một dòng trong bảng funnel kết quả đại diện cho **một cái gì**?”

| Grain | Đơn vị được đếm | Ví dụ một dòng | Câu hỏi có thể trả lời |
| --- | --- | --- | --- |
| **User** | Một người dùng duy nhất | U01 trong cohort signup | Bao nhiêu người từ bước đầu đến thanh toán? |
| **Session** | Một phiên tương tác theo quy tắc sessionization | S01 của U01 | Bao nhiêu phiên đạt thanh toán ngay trong phiên? |
| **Order** | Một order_id duy nhất được tạo | O01 | Bao nhiêu đơn tạo ra được thanh toán/giao thành công? |
| **Account** | Một tài khoản/tổ chức/nhóm được định danh | A01 chứa U01 và U03 | Bao nhiêu tài khoản có thành viên thực hiện giao dịch? |

**User không phải session; session không phải order; account không phải user.** Một account có thể có nhiều user; một user có thể có nhiều session; một session có thể bắt đầu nhiều order; một order có thể có nhiều payment attempts nhưng vẫn chỉ là một **order_id**.

### 1.2. Những tỷ lệ có tên giống nhau nhưng không cùng ý nghĩa

| Tên nên đặt rõ | Tử số | Mẫu số |
| --- | --- | --- |
| **User purchase conversion** | Số user có ≥1 order được thanh toán | Số user đủ điều kiện trong cohort |
| **Session purchase conversion** | Số session có ≥1 order được thanh toán trong session | Số session đủ điều kiện |
| **Account purchase conversion** | Số account có ≥1 member thanh toán | Số account đủ điều kiện |
| **Order payment success** | Số order_id được thanh toán thành công | Số order_id đã được tạo |
| **Order fulfillment rate** | Số order_id hoàn tất fulfillment | Số order_id đã thanh toán, hoặc số đơn tạo — **phải ghi rõ mẫu số** |

Đừng đặt cùng tên mơ hồ **conversion_rate** cho tất cả các hàng và dùng chúng trên cùng dashboard mà không có **grain**. Hai tỷ lệ bằng nhau về mặt số học có thể hoàn toàn khác về nghiệp vụ.

### 1.3. Quan hệ một–nhiều

~~~mermaid
flowchart LR
    A["Account A01"] --> U1["User U01"]
    A --> U3["User U03"]
    U1 --> S1["Session S01"]
    U1 --> S2["Session S02"]
    U1 --> S3["Session S03"]
    S1 --> O1["Order O01"]
    S1 --> O2["Order O02"]
    S3 --> O3["Order O03"]
~~~

Ở đây một account chứa **2 user**, một user có **3 session**, và một session có **2 order**. Nếu JOIN account → user → session → order rồi **COUNT(*)**, kết quả sẽ đếm **dòng kết hợp**, không phải số account, user, session hay order một cách tự động.

## 2. Bài toán giả định: hành trình tìm và thanh toán một dịch vụ

Giả sử một nền tảng cho phép người dùng đăng nhập, tìm kiếm lựa chọn, xem trang chi tiết, bắt đầu checkout rồi thanh toán. Các tài khoản có thể là nhóm dùng chung quyền quản lý và có nhiều thành viên. Chúng ta muốn so sánh **bốn cách nhìn** về hành trình này.

**Thiết kế dữ liệu học tập:**

- Có **6 tài khoản** A01–A06 và **12 user** U01–U12.
- Có **22 session** S01–S22, diễn ra trong **7 ngày** từ mốc cohort bắt đầu.
- Có **12 order** O01–O12 đã được tạo từ checkout trong một số session.
- Có **8 order đã thanh toán**, **6 order đã hoàn tất fulfillment**, **1 order đã hoàn tiền sau khi hoàn tất**.
- Có **7 session chứa ít nhất một thanh toán**, bởi **S01 có 2 order được thanh toán**.
- Mỗi user thuộc **đúng một account** trong ví dụ; event thuộc đúng một session theo quy tắc kỹ thuật đã định.
- Các bước trong một session được **cố ý tạo theo thứ tự** visit → search → detail → checkout → paid. **Đây là dữ liệu mô phỏng**, không phải giả định bắt buộc cho mọi product funnel.
- Toàn bộ user/account đã đủ cơ hội quan sát tới cuối cửa sổ, và trạng thái các order đã được theo dõi đủ thời gian để đọc fulfillment. Không có missing logging trong bộ số dạy học.

### 2.1. Phân bổ user vào account

| Account | User thuộc account | Số user | User có thanh toán |
| --- | --- | ---: | --- |
| **A01** | U01, U03 | 2 | U01, U03 |
| **A02** | U05, U06 | 2 | U05, U06 |
| **A03** | U07, U08 | 2 | U07 |
| **A04** | U10, U04 | 2 | U10 |
| **A05** | U02, U11 | 2 | Không |
| **A06** | U09, U12 | 2 | Không |
| **Tổng** | **12 user duy nhất** | **12** | **6 user** |

**Chú ý:** Chỉ **4 account có user trả tiền**, dù có **6 user trả tiền**. Account A01 và A02 đều có **hai user thanh toán**, nhưng mỗi account vẫn được đếm **một lần** trong account conversion.

### 2.2. Dữ liệu phiên: mỗi dòng một session

Trong bảng, **mốc sâu nhất** giả định rằng mọi bước trước nó đã xảy ra **trong cùng session** theo đúng thứ tự.

| Session | User | Account | Mốc sâu nhất | Có ít nhất một paid order? |
| --- | --- | --- | --- | --- |
| S01 | U01 | A01 | **Paid** | Có |
| S02 | U01 | A01 | Detail | Không |
| S03 | U01 | A01 | **Paid** | Có |
| S04 | U02 | A05 | Checkout | Không |
| S05 | U02 | A05 | Search | Không |
| S06 | U03 | A01 | **Paid** | Có |
| S07 | U03 | A01 | Detail | Không |
| S08 | U04 | A04 | Detail | Không |
| S09 | U05 | A02 | **Paid** | Có |
| S10 | U05 | A02 | Checkout | Không |
| S11 | U06 | A02 | **Paid** | Có |
| S12 | U06 | A02 | Detail | Không |
| S13 | U06 | A02 | Search | Không |
| S14 | U07 | A03 | Checkout | Không |
| S15 | U07 | A03 | **Paid** | Có |
| S16 | U08 | A03 | Detail | Không |
| S17 | U08 | A03 | Search | Không |
| S18 | U09 | A06 | Search | Không |
| S19 | U10 | A04 | **Paid** | Có |
| S20 | U11 | A05 | Checkout | Không |
| S21 | U11 | A05 | Detail | Không |
| S22 | U12 | A06 | Visit | Không |

**Đối soát:** Có **22 sessions**, trong đó **21 search**, **17 detail**, **11 checkout** và **7 session có paid order**. Có **22−17=5 session không tới detail**: một session S22 chỉ visit và **21−17=4 session có search nhưng không detail**. Trong **11 session checkout**, có **11−7=4 session chưa có paid order**.

### 2.3. Đơn được tạo từ các session checkout

| Order | Session nguồn | Paid? | Fulfilled? | Refunded sau fulfillment? |
| --- | --- | --- | --- | --- |
| O01 | S01 | Có | Có | Không |
| O02 | S01 | Có | Có | Không |
| O03 | S03 | Có | Chưa | Không |
| O04 | S04 | Chưa | Chưa | Không |
| O05 | S06 | Có | Có | Không |
| O06 | S09 | Có | Có | **Có** |
| O07 | S10 | Chưa | Chưa | Không |
| O08 | S11 | Có | Có | Không |
| O09 | S14 | Chưa | Chưa | Không |
| O10 | S15 | Có | Có | Không |
| O11 | S19 | Có | Chưa | Không |
| O12 | S20 | Chưa | Chưa | Không |
| **Tổng** | **11 checkout sessions** | **8** | **6** | **1** |

S01 có **hai order O01 và O02**, cùng được thanh toán. Vì vậy:

- **8 order paid** khác **7 session có paid**.
- **6 user có paid** khác **8 order paid**.
- **4 account có paid** khác **6 user có paid**.

Một refund **không được tự trừ khỏi số order từng hoàn tất payment** nếu metric là “ever paid successfully”. Với **net revenue** hoặc **successful non-refunded orders**, phải dùng một metric contract khác, nêu rõ refund window và định nghĩa thời điểm.

## 3. Bốn funnel trên cùng dữ liệu

### 3.1. Funnel theo user: “bao nhiêu người đạt đến giá trị?”

Grain: **user_id**. Entry population: **12 user đủ điều kiện**. Mỗi user có thể đi qua bước ở **những phiên khác nhau**, trong cửa sổ cohort. Một user có ba session hay hai order vẫn được tính **tối đa một lần ở mỗi mốc**.

| Bước user | User duy nhất | Tỷ lệ trên 12 user | Tỷ lệ từ bước trước |
| --- | ---: | ---: | ---: |
| Visit | **12** | **100,00%** | — |
| Search | **11** | **91,67%** | **11/12 = 91,67%** |
| Detail | **10** | **83,33%** | **10/11 = 90,91%** |
| Checkout | **8** | **66,67%** | **8/10 = 80,00%** |
| Paid | **6** | **50,00%** | **6/8 = 75,00%** |

**Kết luận đúng:** Trong 12 user, **6 user có ít nhất một order thanh toán**, nên **user purchase conversion = 50%**. Con số 75% ở bước checkout→paid **chỉ áp dụng cho 8 user đã tới checkout**, không phải tỷ lệ user toàn cohort.

**Một hành trình có nhiều phiên:** U01 có S01 (paid), S02 (detail) và S03 (paid). Ở user funnel, U01 đóng góp **một user paid**, không phải hai. U02 có một checkout thất bại ở S04 và quay lại search ở S05, nhưng vẫn chỉ là **một user checkout, không paid**.

### 3.2. Funnel theo session: “bao nhiêu phiên đi hết hành trình?”

Grain: **session_id**. Entry population: **22 phiên** có visit. Chỉ những bước xảy ra **trong chính session đó** mới được tính, theo quy tắc sessionization.

| Bước session | Session duy nhất | Tỷ lệ trên 22 session | Tỷ lệ từ bước trước |
| --- | ---: | ---: | ---: |
| Visit | **22** | **100,00%** | — |
| Search | **21** | **95,45%** | **21/22 = 95,45%** |
| Detail | **17** | **77,27%** | **17/21 = 80,95%** |
| Checkout | **11** | **50,00%** | **11/17 = 64,71%** |
| Paid | **7** | **31,82%** | **7/11 = 63,64%** |

**Kết luận đúng:** Có **7/22 session chứa ít nhất một order thanh toán**, nên **session purchase conversion = 31,82%**.

Session conversion thấp hơn user conversion **không có nghĩa sản phẩm đột nhiên kém hơn**. Một người quay lại nhiều lần, có phiên chỉ xem tin và một phiên thanh toán. User funnel **gộp cơ hội qua nhiều session**; session funnel **hạn chế mỗi lần quan sát vào một phiên**.

### 3.3. Funnel theo order: “bao nhiêu đơn đã tạo được xử lý tiếp?”

Grain: **order_id**. Entry population: **12 order đã được tạo**, vì **không tồn tại order_id trước hành động tạo đơn**.

| Trạng thái order | Order duy nhất | Tỷ lệ trên 12 order được tạo | Tỷ lệ từ bước trước |
| --- | ---: | ---: | ---: |
| Created | **12** | **100,00%** | — |
| Paid | **8** | **66,67%** | **8/12 = 66,67%** |
| Fulfilled | **6** | **50,00%** | **6/8 = 75,00%** |

Một guardrail riêng:

\[
\mathrm{RefundedAmongPaid}
=\frac{1}{8}=\boxed{12{,}50\%}
\]

trong bộ dữ liệu giả định (giả sử refund window đã đủ kỳ).

**Cảnh báo:** **Order payment rate = 8/12 = 66,67%** không nói rằng 66,67% user đã mua. Nó **đã điều kiện** trên việc order được tạo. Những user chỉ xem và không đến checkout **không có order_id**, nên họ không xuất hiện trong order funnel.

**Order có nhiều payment attempts:** Nếu một order thanh toán thất bại hai lần rồi thành công lần ba, đó vẫn là **một order paid**, không phải ba đơn. Funnel payment attempts cần **payment_attempt_id** và mẫu số khác, không đổi tên thành order funnel.

### 3.4. Funnel theo account: “bao nhiêu nhóm/tổ chức tiến tới mua?”

Grain: **account_id**. Entry population: **6 account đủ điều kiện**. Một account đạt mốc khi **ít nhất một thành viên** đạt mốc đó, theo định nghĩa account-level “any-member”.

| Bước account | Account duy nhất | Tỷ lệ trên 6 account | Tỷ lệ từ bước trước |
| --- | ---: | ---: | ---: |
| Visit | **6** | **100,00%** | — |
| Search | **6** | **100,00%** | **6/6 = 100,00%** |
| Detail | **5** | **83,33%** | **5/6 = 83,33%** |
| Checkout | **5** | **83,33%** | **5/5 = 100,00%** |
| Paid | **4** | **66,67%** | **4/5 = 80,00%** |

**Account purchase conversion = 4/6 = 66,67%.** Account A01 có **U01 và U03 đều paid**, nhưng chỉ đóng góp **1 account paid**.

**Cần ghi rõ “any member”:** Nếu sản phẩm yêu cầu **admin tạo tài khoản → thành viên cộng tác → admin phê duyệt → tổ chức thanh toán**, việc dùng “bất kỳ thành viên nào” có thể không phản ánh đúng quy trình. Khi đó metric contract phải quy định **vai trò, người thực hiện, thứ tự giữa các vai trò và đủ quyền hạn**.

### 3.5. Bảng đối chiếu bốn mẫu số

| Funnel | Mẫu số đầu vào | Điều kiện được coi là chuyển đổi cuối | Tử số | **Overall rate** |
| --- | ---: | --- | ---: | ---: |
| **Theo user** | **12 user** | User có ≥1 paid order | **6 user** | **50,00%** |
| **Theo session** | **22 session** | Session có ≥1 paid order | **7 session** | **31,82%** |
| **Theo order** | **12 order created** | Order đã paid | **8 order** | **66,67%** |
| **Theo account** | **6 account** | Account có ≥1 member với paid order | **4 account** | **66,67%** |

**Không tính trung bình bốn tỷ lệ trên để tạo “conversion rate chung”.** Đây không phải bốn phép đo cùng một estimand. Chúng đại diện cho **bốn quần thể cơ hội khác nhau**, trong đó các quan sát còn có quan hệ lồng nhau.

## 4. Công thức và cách đọc step conversion, drop-off

### 4.1. Conversion toàn hành trình

Đặt \(N_0\) là tất cả đơn vị vào funnel, \(N_k\) là số đơn vị đạt bước k theo định nghĩa:

\[
\mathrm{Overall}_k=\frac{N_k}{N_0}.
\]

Với user:

\[
\frac{6}{12}=50\%.
\]

Với session:

\[
\frac{7}{22}\approx31{,}82\%.
\]

Với order paid:

\[
\frac{8}{12}\approx66{,}67\%.
\]

Với account:

\[
\frac{4}{6}\approx66{,}67\%.
\]

### 4.2. Step conversion và drop-off

Với **user detail → checkout**:

\[
\mathrm{StepConversion}
=\frac{8}{10}=\boxed{80\%},
\qquad
\mathrm{StepDropoff}=1-0{,}80=\boxed{20\%}.
\]

Với **session detail → checkout**:

\[
\mathrm{StepConversion}
=\frac{11}{17}\approx\boxed{64{,}71\%},
\]

\[
\mathrm{StepDropoff}
=1-\frac{11}{17}
=\frac6{17}\approx\boxed{35{,}29\%}.
\]

Hai tỷ lệ khác nhau vì **đơn vị mẫu số khác nhau**. Có 10 người đã từng xem detail; trong số đó 8 người từng checkout. Còn trên 17 phiên có detail, chỉ 11 phiên đến checkout trong **cùng phiên**.

### 4.3. Cumulative conversion không phải product của tỷ lệ tùy ý

Với funnel **lồng nhau hoàn toàn**, ta có:

\[
\frac{N_K}{N_0}
=
\frac{N_1}{N_0}
\times\frac{N_2}{N_1}
\times\cdots
\times\frac{N_K}{N_{K-1}}.
\]

Đây là đẳng thức telescoping **chỉ khi cùng một tập đơn vị, cùng cửa sổ và các bước tương thích**. Không nhân tỷ lệ search/user với detail/session với paid/order để suy user purchase conversion. Đó là **đổi grain giữa công thức**.

### 4.4. Nếu \(N_{k-1}=0\)

Khi không đơn vị nào đạt bước trước, step conversion \(N_k/N_{k-1}\) **không xác định**. Không tự hiển thị **0%** như thể đã quan sát đủ. Có thể ghi **N/A (không có cơ hội mẫu số)**; đồng thời thể hiện \(N_{k-1}=0\) để người đọc biết thiếu bằng chứng.

## 5. Hai định nghĩa funnel dễ bị nhầm: reached và sequential

### 5.1. Milestone/reached funnel

Trong một **milestone funnel**, đơn vị được tính ở một bước khi **ít nhất một event hợp lệ của bước ấy đã xảy ra** trong cửa sổ đo. Ví dụ user có detail ở một session, checkout ở session khác, paid ở session thứ ba vẫn đạt paid trong user funnel.

Điều kiện **“đã từng có event”** có thể không bảo đảm một đường đi đơn nhất:

- User có paid ở **một order cũ** nhưng vừa bắt đầu một checkout mới.
- User xem detail sau khi mua, vì họ đang kiểm tra lại nội dung.
- Một account có user A search, user B checkout, user C pay — những bước thuộc **những thành viên khác nhau**.
- Các event có thể đến trễ hoặc bị xử lý sai thứ tự.

Nếu các tập reached không lồng nhau, các số \(N_k\) có thể **tăng** ở bước sau. Không tự **ép giảm** bằng cách lấy min giữa các cột mà không giải thích; cần quyết định xem ta đang báo **milestone coverage độc lập** hay **funnel sequential thực sự**.

### 5.2. Strict sequential funnel

Một **strict sequential funnel** đòi hỏi có các timestamp:

\[
t_0\le t_1\le t_2\le \dots\le t_K
\]

sao cho event ở bước \(k\) xảy ra **sau hoặc cùng lúc** event hợp lệ của bước \(k-1\), và toàn bộ chuỗi nằm trong cửa sổ đo của đơn vị.

Nếu một event ở bước sâu xuất hiện trước bước nông do dữ liệu hỏng, nó **không được tự xem là đã qua** toàn bộ funnel. Nếu product hỗ trợ **skip steps**, cần thiết kế **funnel branch** hoặc định nghĩa lại các mốc, thay vì coi hành vi hợp lệ là tracking lỗi.

**Trong bộ dữ liệu dạy học này:** mỗi session được sinh như chuỗi visit → search → detail → checkout → paid, nên các mốc lồng nhau. Khi tổng hợp lên user/account, một session paid đã có các mốc trước trong chính session, vì thế số liệu ở mục 3 cũng lồng nhau. Đây là **đặc điểm của data fixture**, không phải thuộc tính bắt buộc của một hệ thống thật.

### 5.3. Ví dụ time order không được suy từ COUNT DISTINCT

Tình huống **độc lập**: user U99 có:

| Thời điểm UTC | Event |
| --- | --- |
| 10:00 | paid — đơn cũ |
| 10:05 | detail — lựa chọn mới |
| 10:10 | checkout — lựa chọn mới |

Một bảng **ever paid / ever detail / ever checkout** cho U99 toàn bộ cờ = 1. Nhưng nếu câu hỏi là **detail mới → checkout mới → payment của cùng lựa chọn**, thì không có paid hợp lệ **sau checkout mới**. Cần **order_id, journey_id, attribution và thứ tự timestamp**. Không thể chữa bằng cách chỉ COUNT DISTINCT user_id.

### 5.4. Greedy path và first-eligible event

Với strict funnel, một thuật toán minh họa là:

1. Chọn event entry đầu tiên của đơn vị trong cửa sổ.
2. Chọn event step1 hợp lệ đầu tiên **không sớm hơn** entry.
3. Chọn step2 hợp lệ đầu tiên **không sớm hơn** step1.
4. Lặp tới bước cuối hoặc cho tới khi không còn event hợp lệ trước cutoff.

**Tuy nhiên**, một user có thể bắt đầu **nhiều hành trình song song**. Nếu lấy entry đầu tiên mà hành trình đầu thất bại, còn hành trình thứ hai thành công, “greedy first entry” và “any successful path” có thể cho kết quả khác. Cần ghi rõ có **restart allowed, tối đa thời gian giữa bước, path attribution, skip logic và tie-breaking**.

Không kết luận một lựa chọn thuật toán là “đúng tự nhiên” mà chưa định nghĩa câu hỏi nghiệp vụ.

## 6. Cửa sổ đo và cohort: không thể dùng mọi event ở mọi thời điểm

### 6.1. Thiết kế cohort của bài học

Để công thức ở mục 3 rõ ràng, ví dụ dùng:

- **Index time** của user và account: **2026-10-01 00:00 UTC** (giả định cùng cohort).
- **Session entry window:** \([2026-10-01,\ 2026-10-08)\), tức 7 ngày theo thời gian trôi qua.
- Mọi session S01–S22 phát sinh trong cửa sổ trên.
- Order được tạo trong session checkout; paid có thể xảy ra ngay trong phiên ở data fixture.
- **Fulfillment window** được theo dõi tiếp sau payment đủ kỳ đến **2026-10-20**; tất cả order có đủ thời gian quan sát trong ví dụ.

**Không trộn order được tạo 5 năm trước** vào order funnel của cohort session hiện tại chỉ vì có cùng account. Mọi join cần ràng buộc cohort, thời gian và quan hệ order-session.

### 6.2. Sự khác biệt giữa mốc tạo session, event và payment

Một phiên được xác định bởi **session_id** hoặc **quy tắc sessionization**, ví dụ đóng phiên sau **30 phút không hoạt động**. Nếu thay rule thành 60 phút, một số phiên trước đây có thể được gộp:

- Số **session** thay đổi.
- **Session conversion** có thể thay đổi dù hành vi user giống hệt.
- **User purchase conversion** có thể không đổi nếu định nghĩa user và cửa sổ giữ nguyên.
- Số **order paid** không đổi nếu status order đáng tin.

Đừng so hai tuần session funnel khi tuần đầu dùng 30 phút inactivity, tuần sau dùng 60 phút mà không version hóa cách sessionization.

### 6.3. Payment ngoài phiên

Trong thực tế, payment có thể:

- Mở cổng thanh toán ngoài app.
- Cần xác thực bất đồng bộ.
- Hoàn tất vài giờ sau khi session cuối kết thúc.
- Được ghi nhận qua webhook backend, không phải client event.

**Session paid** cần quyết định: payment có được gán cho session tạo order dù webhook đến sau, hay chỉ tính payment thật sự xảy ra **trước session_end**? Hai định nghĩa cho kết quả khác.

**Định nghĩa minh họa ở bộ dữ liệu:** paid thuộc cùng session vì timestamp được tạo trong phiên. Với hệ thống thật, nên lưu **originating_session_id** trên order và phương pháp attribution có giới hạn thời gian. Không dùng ingestion time của webhook thay event time mà không kiểm tra.

### 6.4. Order fulfillment và right censoring

Nếu order được tạo hôm qua, chưa fulfilled **không nhất thiết là thất bại**. Khi đọc order fulfillment rate phải nêu:

- Cửa sổ tối đa theo dõi từ created/paid.
- Trạng thái pending, cancelled, refund, partial fulfilled.
- Mốc chốt dữ liệu và late events.
- Nếu không đủ follow-up, cohort mature hoặc **time-to-event / survival analysis** với censoring phù hợp.

**Ví dụ data fixture** có 2 paid order chưa fulfilled và 4 chưa paid. Không được suy họ vĩnh viễn thất bại; chỉ biết **chưa đạt tại cutoff** theo trạng thái giả định đã chốt.

### 6.5. Account membership thay đổi theo thời gian

Nếu user chuyển account, account funnel phải quy định:

- Dùng account **tại thời điểm event**, account tại signup hay account hiện tại?
- Nếu chuyển account giữa funnel, có được đếm một user vào hai account?
- Account merge/split được xử lý ra sao?
- Với B2B, vai trò **admin/member/billing owner** có làm thay đổi định nghĩa conversion không?

Trong ví dụ, quan hệ user→account **cố định trước toàn bộ session**, nên đơn giản hơn. Không suy “account paid” từ việc có ai đó từng trả tiền rồi mới được mời vào account sau đó, nếu phân tích cần trạng thái membership tại thời điểm thanh toán.

## 7. Chọn grain theo quyết định kinh doanh

| Quyết định | Funnel ưu tiên | Metric cụ thể | Tại sao |
| --- | --- | --- | --- |
| Cải thiện onboarding cho người mới | **User** | Paid users/new eligible users; first value/users | Mỗi người nên có trọng số một lần |
| Tối ưu UX trong một lần dùng | **Session** | Sessions có paid / eligible sessions | Friction trong phiên là trọng tâm |
| Giảm thanh toán thất bại | **Order** hoặc payment attempt | Paid orders/created orders; attempts success/attempts | Cần đánh giá tiến độ **đơn** |
| Quản lý onboarding tổ chức/nhóm | **Account** | Accounts có ít nhất một paid order / eligible accounts | Người ra quyết định quan tâm **tổ chức** |
| Chất lượng fulfillment | **Order** | Fulfilled orders/paid orders, cùng cutoff | Trạng thái đơn sau thanh toán |
| Mức độ hoạt động của account lớn | **Account** và **User** song song | Activated accounts và active users/account | Một account có 1 user active khác account có cả team active |
| Phân tích sessionization | **Session** với user là đơn vị lặp | Session depth, session conversion, sessions/user | Session counts nhạy với quy tắc tạo phiên |

**Không nên chọn grain vì nó mang lại tỷ lệ “đẹp” nhất.** Lựa chọn phải xuất phát từ **đơn vị trải nghiệm giá trị hoặc đơn vị quyết định triển khai**.

### 7.1. Funnel theo user phù hợp khi nào?

- Một người đăng ký và có thể quay lại nhiều lần trước khi mua.
- Cần đo **tỷ lệ người mới đạt first value/purchase** trong 7 hoặc 30 ngày.
- Mục tiêu là **người dùng**, không phải số lần tương tác.
- Muốn theo dõi **cohort retention** hoặc kết quả người dùng sau onboarding.

**Không dùng user conversion để đo trực tiếp lỗi thanh toán mỗi attempt**, bởi một user có thể gặp nhiều lần thanh toán hỏng rồi cuối cùng thành công.

### 7.2. Funnel theo session phù hợp khi nào?

- Đang tối ưu **friction trong phiên**, ví dụ trang checkout có quá nhiều bước.
- Có session_id đáng tin, sessionization được version hóa.
- Chỉ rõ **session paid** có tính redirect/webhook asynchronous hay không.
- Theo dõi **sessions/user** để tránh tối ưu “ít phiên” bằng việc tự động tạo session mới.

**Session conversion không tự là independent-observation inference** nếu một user có nhiều session. Khi A/B được randomize theo user, SE và bootstrap cần giữ các session **trong user**.

### 7.3. Funnel theo order phù hợp khi nào?

- Cần tối ưu payment authorization, fulfillment, cancellation, refund.
- Order_id có lifecycle trạng thái rõ ràng.
- Có thể phân biệt **created / authorized / captured / paid / fulfilled**.
- Có nhiều attempts mỗi order mà không nhân thành nhiều order.

**Không dùng order funnel để đánh giá khả năng người mới tạo order**, vì người chưa tạo đơn không tồn tại trong mẫu số order-level. Đó là **selection/survivorship** theo hành vi tạo đơn.

### 7.4. Funnel theo account phù hợp khi nào?

- Sản phẩm có **workspace/team/organization** hoặc một account dùng chung bởi nhiều người.
- Quyết định kinh doanh ở cấp doanh nghiệp/hộ/nhóm.
- Cần đo **activation của một team**, không chỉ user riêng lẻ.
- Có member roles, account creation, seat activation, admin approval.

**Một account lớn có nhiều user dễ có ít nhất một paid user hơn** chỉ vì nhiều cơ hội. Nếu so account cohorts, nên báo thêm **account size, active seats, users/account**, phân tầng theo quy mô hoặc điều chỉnh phù hợp, không khẳng định onboarding account lớn tốt hơn nếu chưa xét cơ cấu.

## 8. Những bẫy mẫu số và sự kiện

### 8.1. “Số events” không phải “số đơn vị”

Giả sử một user mở detail 10 lần, tạo 3 sessions, rồi paid 2 orders. Sự kiện:

- detail events = 10.
- distinct detail sessions có thể 1–3 tùy phiên.
- distinct detail users = 1.
- distinct paid orders = 2.
- distinct paid users = 1.
- distinct paid accounts = 1 nếu user thuộc một account.

Nếu dùng **COUNT(*)** ở event log để báo “10 người đã xem detail”, sai đơn vị nghiêm trọng. Cần **COUNT(DISTINCT đúng entity_id)** hoặc aggregate về **một hàng/entity trước**.

### 8.2. JOIN explosion

Nếu U01 có 3 session và 3 order, JOIN từ user sang session và order **chỉ theo user_id** có thể tạo \(3\times3=9\) dòng. Đây là **many-to-many multiplication** sai: order phải join qua **originating_session_id** hoặc mapping hành trình đáng tin.

Ngay cả join order qua session đúng, một session có 2 order nên **COUNT session_id** không distinct vẫn bị nhân đôi. Cách an toàn:

1. Chốt grain của bảng kết quả.
2. Aggregate từng nguồn về grain đó trước khi join.
3. Xác nhận uniqueness của khóa (ví dụ một hàng/order_id).
4. Kiểm tra số đếm trước/sau join không tăng ngoài thiết kế.

### 8.3. Trạng thái hiện tại khác đã từng đạt mốc

Order O06 đã **paid, fulfilled và refunded**. Tùy hợp đồng:

- **Ever paid successfully:** O06 được tính paid.
- **Ever fulfilled:** O06 được tính fulfilled.
- **Refunded among paid:** O06 được tính refunded guardrail.
- **Net non-refunded paid at cutoff:** O06 không được tính thành công cuối cùng.

Không “xóa lịch sử paid” vì status hiện tại là refunded nếu metric đòi **ever paid**. Ngược lại, không báo net revenue bằng cách lấy toàn bộ paid amount mà bỏ refund.

### 8.4. Denominator được chọn sau exposure

Nếu A/B test làm người dùng bắt đầu checkout nhiều hơn, **order payment rate** có thể giảm đơn thuần vì thêm những order khó thanh toán được tạo. Đây không tự chứng minh treatment làm payment UX kém hơn.

Một thử nghiệm theo user nên có:

- **ITT user purchase conversion** trên **tất cả randomized eligible users**.
- **Orders created/user** và **paid orders/user**.
- **Order payment success conditional on created**, như diagnostic.
- Net revenue/user, refunds và guardrails phù hợp.

Khi điều kiện hóa trên **order created** (một biến có thể bị treatment ảnh hưởng), phép so sánh order-level theo treatment **không tự là causal effect trên cùng một tập order**. Đó là **post-treatment selection**.

### 8.5. Có thể có nhiều mốc hợp lệ trong một session

Một session có thể checkout, payment fail, retry, rồi paid. Nếu event stream chứa:

- payment_attempt_id = P01: failed.
- payment_attempt_id = P02: failed.
- payment_attempt_id = P03: succeeded.

thì order paid **một lần**, session paid **một lần**, user paid **một lần**. Nếu mục tiêu là lỗi payment attempts, metric mới là **1/3 attempts succeeded** trên mốc attempts; **không thể lấy 1/3 thay cho order success=1/1** trong case đó.

### 8.6. Mẫu nhỏ và tỷ lệ cực đoan

Trong bộ số học, account checkout→paid **4/5=80%** và account search→detail **5/6≈83,33%**. Với mẫu số **5–6 account**, mỗi account gây thay đổi rất lớn trong tỷ lệ. Không vẽ bar 80% rồi kết luận hệ thống đã được tối ưu tốt.

Khi có phân tầng, nếu một nhóm có **0 account vào checkout**, ratio paid/checkout là **N/A**, không phải 0%; nếu có chỉ 1 account, báo rõ n=1 và uncertainty.

## 9. Chất lượng dữ liệu: hợp đồng event và khóa nối

| Bảng | Grain phải kiểm tra | Khóa chính | Khóa nối | Timestamp quan trọng |
| --- | --- | --- | --- | --- |
| **accounts** | Một account | account_id | — | account_created_at |
| **users** | Một user | user_id | account_id cùng effective period | user_created_at, account_joined_at |
| **sessions** | Một phiên | session_id | user_id; account_id khi phù hợp | session_started_at, session_ended_at |
| **events** | Một event thô hợp lệ | event_id | session_id, user_id, order_id nếu có | event_at, received_at |
| **orders** | Một order | order_id | originating_session_id, user_id, account_id | order_created_at, paid_at, fulfilled_at |
| **payments** | Một payment attempt | payment_attempt_id | order_id | attempted_at, result_at |
| **refunds** | Một refund | refund_id | order_id, payment_id | refund_at |

Một account có nhiều user và một order có nhiều attempts là **quan hệ dữ liệu**, không phải lỗi. Lỗi xảy ra khi chúng ta **không biết mình đang đếm đơn vị nào** sau join.

### 9.1. Identity và deduplication

- **user_id:** một người có thể dùng nhiều thiết bị. Quy tắc gộp guest_id → user_id cần có bằng chứng, phiên bản và kiểm soát bảo mật.
- **session_id:** client retry có thể gửi trùng event; dedup theo event_id hoặc idempotency key, không dựa vào timestamp đơn lẻ.
- **order_id:** một đơn có nhiều attempts/status updates, không tạo nhiều order.
- **account_id:** account merge/split cần effective-dated mapping, không dùng trạng thái hiện tại để viết lại toàn bộ quá khứ vô điều kiện.

### 9.2. Missing không phải không có hành vi

Một user không thấy paid event trong analytics SDK có thể:

- **Không thực sự paid**.
- **Đã paid nhưng webhook/backend event bị thiếu**.
- **Paid ở thiết bị khác** chưa nối identity.
- **Paid sau cutoff**, chưa mature.
- **Paid rồi refund**, trong khi dashboard chỉ đọc status hiện tại.

Không biến tất cả thành **not paid = 0** trước khi kiểm tra source-of-truth và cutoffs. CI thống kê không tự sửa **systematic measurement error**.

### 9.3. Kiểm tra quan hệ bất biến trong bộ dữ liệu này

Vì fixture được thiết kế lồng nhau:

\[
N_{\mathrm{visit}}\ge
N_{\mathrm{search}}\ge
N_{\mathrm{detail}}\ge
N_{\mathrm{checkout}}\ge
N_{\mathrm{paid}}
\]

ở **user, session và account**. Với order:

\[
N_{\mathrm{created}}\ge
N_{\mathrm{paid}}\ge
N_{\mathrm{fulfilled}}.
\]

Trong production có skip steps, asynchronous attribution hoặc nhiều flow, bất biến này **có thể không đúng nếu mốc không nằm trên cùng path**. Đừng tự sửa dataset để cưỡng ép bất biến; tìm hiểu **product logic, event coverage và định nghĩa**.

### 9.4. Một bộ kiểm tra QA tối thiểu

- Một account/user/session/order row có **khóa duy nhất** ở bảng dimension/lifecycle tương ứng.
- Mỗi order trỏ tới **session có checkout**, mỗi session trỏ tới đúng user, mỗi user trỏ tới account hợp lệ tại event time.
- Một order paid có **created_at không muộn hơn paid_at**; fulfilled có **paid_at không muộn hơn fulfilled_at**.
- Không có event tự động/preload bị gán nhầm paid hoặc checkout.
- Mọi mốc được xét trong **cửa sổ và phiên bản schema** đã chốt.
- Có báo cáo missing, late events, identity conflicts, duplicate payment attempts, refunded orders.
- Đã đối soát **12 user, 22 session, 12 order, 6 account** với bảng nguồn trước khi tính funnel.

## 10. Đếm được funnel khác với chứng minh tác động nhân quả

### 10.1. Funnel trước/sau không tự là thí nghiệm

Giả sử một nhóm thay đổi UI và thấy session conversion từ 30% lên 35%:

- Sessionization có thay đổi không?
- Người dùng mới hay cũ đang tạo ra nhiều phiên hơn?
- Mix traffic/channel có khác nhau không?
- Cửa sổ đo và thanh toán bất đồng bộ có nhất quán không?
- Có campaign, thay đổi giá, mùa vụ hoặc outage?

Một đường funnel trước/sau có thể mô tả tình hình nhưng **không tự xác định causal effect** của thay đổi UI. Có thể cần A/B test, quasi-experiment có giả định phù hợp, hoặc kế hoạch dữ liệu bổ sung.

### 10.2. Randomization unit quyết định mức độc lập

| Thiết kế | Dữ liệu quan sát | Nguy cơ nếu dùng test ngây thơ |
| --- | --- | --- |
| User được randomize, mỗi user có nhiều sessions | Session conversion | Coi các session như người dùng độc lập → **pseudoreplication**. |
| Account được randomize, mỗi account có nhiều users | User purchase conversion | Coi users cùng account độc lập theo treatment → có thể đánh giá sai SE. |
| Store được randomize, mỗi store có nhiều orders | Order payment success | Coi orders là những lần treatment được phân độc lập. |
| User randomize nhưng account chia sẻ workflow | Account conversion | Có thể xảy ra spillover/contamination trong account. |

Nếu treatment phân theo **account**, đơn vị ngẫu nhiên hóa là **account**, ngay cả khi outcome đo ở user/session/order. Cần aggregate hoặc dùng variance/cluster bootstrap theo account và kiểm tra số account đủ lớn. **Sáu account** ở fixture chỉ phục vụ minh họa **công thức mô tả**, không đủ để suy luận treatment effect có precision đáng tin.

**Không suy từ số event nhiều thành số lần randomization nhiều**. Một account có 100 users và 10.000 sessions vẫn có thể chỉ là **một lần được phân nhóm**.

### 10.3. ITT và mẫu số trước treatment

Nếu A/B test phân theo **user tại signup**, để đánh giá hiệu ứng toàn phần của tính năng lên mua hàng:

\[
\boxed{
\mathrm{UserPaidRate}_g
=\frac{\#\{\text{randomized eligible users ở arm }g
\text{ có ≥1 paid order}\}}
{\#\{\text{randomized eligible users ở arm }g\}}.
}
\]

Đừng chỉ so **paid orders/created orders** theo arm rồi coi đó là **ITT user effect**, bởi treatment có thể làm thay đổi **số người tạo order**. Order created là biến **sau randomization**, và việc condition trên nó có thể tạo selection.

Nếu mục tiêu riêng là **payment reliability** cho các order đã tồn tại trước treatment, có thể thiết kế **randomization tại order** hoặc một experiment khác phù hợp. Phải đảm bảo người dùng có thể có nhiều orders và xử lý correlation/interference.

### 10.4. Khoảng tin cậy cần khớp grain và thiết kế

Tỷ lệ 6/12 user là một **thống kê mô tả chính xác cho cohort 12 người**. Nếu cần CI cho một quần thể rộng hơn:

- Cần chỉ ra **sampling frame hoặc randomization mechanism**.
- Cân nhắc phụ thuộc: 12 users thuộc 6 accounts, không mặc nhiên độc lập.
- Với binomial độc lập ở một nghiên cứu thích hợp, Wilson interval có thể là ví dụ cho tỷ lệ user; nhưng nó **không tự phù hợp cho clustered users**.
- Với session conversion, nếu user có nhiều session, không cắm **n=22 sessions độc lập** vào công thức binomial rồi tự gọi đó là CI theo user.
- Với account conversion, n=6 rất nhỏ; CI thường rộng, khó kết luận vững.
- Với nhiều phân khúc, chọn “mắt xích yếu nhất” sau khi quét hàng chục funnel có nguy cơ **multiple comparisons**.

**Một funnel chart không cần p-value để hữu ích**. Nhưng khi chuyển từ mô tả sang quyết định dựa trên tác động, phải ghi rõ estimator, uncertainty và assumptions.

## 11. Chuyển đổi, quy mô và các KPI bổ trợ

### 11.1. Tỷ lệ cao chưa chắc doanh thu cao

Khi mua:

- **User paid rate** quan tâm người dùng nào đã mua.
- **Orders per paying user** đo độ lặp đơn trong người mua.
- **Paid orders per eligible user** là mean count/user, có thể khác user paid rate.
- **Revenue per user (RPU)** cần tổng net revenue chia user đủ điều kiện.
- **Average order value (AOV)** cần revenue theo order/number of relevant paid orders, có quy tắc refund rõ.

Trong fixture:

\[
\mathrm{PaidOrdersPerPayingUser}
=\frac{8}{6}\approx1{,}33,
\]

\[
\mathrm{PaidOrdersPerEligibleUser}
=\frac{8}{12}\approx0{,}67,
\]

\[
\mathrm{PaidOrdersPerPayingSession}
=\frac{8}{7}\approx1{,}14.
\]

**8/12 = 0,67 paid orders/user** và **8/12 = 66,67% paid orders/created order** có cùng ký hiệu số nhưng **khác đơn vị**: trung bình đếm **order/user** không phải phần trăm user hay phần trăm đơn. Không tự nhân 100 rồi đặt tất cả lên cùng trục tỷ lệ.

### 11.2. Một account lớn cần nhiều chỉ số

Account A01 có hai user trả tiền, A03 chỉ một, nhưng **cả hai đều là account paid**. Với customer success hoặc B2B onboarding, có thể đồng thời báo:

- **Account-paid rate:** 4/6.
- **Paying users per account:** tổng 6 paying users / 6 accounts = 1,0 trong fixture, nhưng khác phân phối.
- **Seats activated/account:** số thành viên đạt first value; cần định nghĩa **eligible seats**.
- **Penetration:** paying users / eligible users **trong account**, nếu phù hợp.
- **Expansion** và **retention** ở account-level theo thời gian.

Không tối ưu một chỉ số **any-member account paid** mà bỏ qua việc các account lớn có nhiều người không hoạt động.

### 11.3. Các KPI chất lượng đơn đi cùng funnel

Trong dữ liệu có O06 refunded sau fulfillment. Vì vậy:

- **Order paid rate** 8/12.
- **Paid→fulfilled** 6/8.
- **Refunds among paid** 1/8.

Một thay đổi giúp checkout tạo nhiều order nhưng cũng làm **refund tăng** có thể là tăng chuyển đổi kém chất lượng. Nên có guardrails: refund rate, chargeback, cancellation, latency, lỗi checkout, support tickets, mức hài lòng và net revenue.

### 11.4. Mix shift và Simpson's paradox

Giả sử một tháng có nhiều user đến từ kênh A với tỷ lệ mua cao, tháng sau chuyển sang kênh B với tỷ lệ thấp. **Overall user conversion** có thể đổi dù conversion trong **mỗi kênh** giữ nguyên.

Ta luôn có:

\[
\mathrm{UserConversionAll}
=
\sum_{c}
\frac{N_c}{N_{\mathrm{all}}}
\mathrm{UserConversion}_{c}
\]

khi mỗi user thuộc đúng một channel baseline và tỷ lệ dùng cùng metric contract.

Nếu dùng **mean không trọng số của tỷ lệ kênh** sẽ sai khi \(N_c\) khác nhau. Nếu account có nhiều user, **mean user conversion/account** lại là một estimand khác với **user conversion tổng**.

Với channel mix bất ổn, nên báo:

- Counts và rates theo channel **baseline**.
- Overall weighted theo quần thể user hiện tại.
- Một bản **standardized rate** theo mix mục tiêu được định nghĩa trước, nếu cần so các giai đoạn.
- Không thay metric chính giữa các tuần chỉ vì biểu đồ mới thuận lợi hơn.

## 12. Khung metric contract tái sử dụng

Mọi funnel nên có một **hợp đồng đo lường** tương tự:

| Mục cần quyết định | User funnel | Session funnel | Order funnel | Account funnel |
| --- | --- | --- | --- | --- |
| **Grain** | user_id | session_id | order_id | account_id |
| **Entry** | User đủ điều kiện | Session đủ điều kiện | Created order | Account đủ điều kiện |
| **Attribution** | Nhiều session của một user | Chỉ trong phiên, hoặc rule rõ cho async | Order lifecycle | Any member hoặc role path cụ thể |
| **Index time** | signup/assignment | session_started_at | order_created_at | account_created/eligibility |
| **Cửa sổ** | Ví dụ 7d từ signup | Trong session/attribution TTL | Ví dụ đến 14d từ created | Ví dụ 7d từ account entry |
| **Denominator** | Distinct eligible users | Distinct eligible sessions | Distinct created orders | Distinct eligible accounts |
| **Dedup** | 1 cờ/user/bước | 1 cờ/session/bước | 1 cờ/order/status | 1 cờ/account/bước |
| **Hậu kiểm** | Cohort maturity, identity | Sessionization, cross-session | Paid, fulfillment, refund, attempts | Membership & roles |
| **Nguy cơ sai** | Tách user nhiều devices | Sessions lặp/không độc lập | Chọn chỉ người đã tạo đơn | Account lớn có nhiều cơ hội |

Ngoài bảng trên, contract còn cần:

1. **Target population**: user mới/cũ, region, eligibility, bot/QA exclusions.
2. **Stage definition**: event names, status source of truth, điều kiện hợp lệ.
3. **Path rules**: milestone hay strict, allowed restart/skip, timeouts.
4. **Data cutoff** và watermark, kể cả late refunds và payment webhooks.
5. **Khóa nối**: user_id, session_id, order_id, account_id theo thời gian.
6. **Cách xử lý n=0/missing/invalid**.
7. **Version** của metric, sessionization, event schemas và business logic.
8. **Thủ tục suy luận** nếu so sánh causal hoặc cần CI.

### 12.1. Chỉ số đúng nhưng tên sai vẫn gây lỗi quyết định

Tránh:

> “Checkout conversion: 63,64%.”

Viết:

> “**Tỷ lệ session checkout có ít nhất một paid order trong cùng session:** 7/11 = **63,64%**; sessionization theo event fixture đã xác định, cửa sổ Oct 2026, chưa phải user-level purchase conversion.”

Một tên dài hơn một chút có thể tránh nhiều giờ tranh cãi về mẫu số.

## 13. Thiết kế dashboard funnel không gây hiểu lầm

### 13.1. Đặt grain ngay trong tiêu đề

Nên có bốn panel rõ:

- **User funnel — distinct users (n=12)**.
- **Session funnel — distinct sessions (n=22)**.
- **Order lifecycle — distinct created orders (n=12)**.
- **Account funnel — distinct eligible accounts (n=6)**.

**Không xếp bốn điểm paid cuối trên cùng một biểu đồ cột gọi “conversion” mà bỏ nhãn đơn vị**.

### 13.2. Hiển thị count, tỷ lệ tổng và tỷ lệ bước

Mỗi mốc nên ghi:

> **Detail: 17/22 sessions = 77,27% overall; 17/21 = 80,95% từ search**.

Khi panel nhiều bước, hãy có **bảng số liệu** hoặc tooltip có mẫu số, không ép người đọc tự suy từ chiều cao thanh.

### 13.3. Visual drop-off phù hợp

Với user funnel từ 12 đến 6:

~~~text
User funnel, cohort giả định (n=12)
Visit     ████████████  12 / 12  (100%)
Search    ███████████   11 / 12  (91,67%)
Detail    ██████████    10 / 12  (83,33%)
Checkout  ████████       8 / 12  (66,67%)
Paid      ██████         6 / 12  (50,00%)
~~~

Đây là biểu diễn **tỷ lệ trên mẫu số user 12**; **không** dùng chiều dài Paid=6 để so trực tiếp với Order Paid=8 như một chỉ số tốt/xấu.

### 13.4. Thời gian và n phải xuất hiện cùng tỷ lệ

Với dữ liệu thật nên ghi:

- Cohort (định nghĩa ngày bắt đầu, timezone).
- Observation window của từng mốc.
- n của **đơn vị đầu funnel**.
- Quy tắc **attribution paid ngoài session**.
- Trạng thái **mature/pending** của đơn.
- Cơ chế **identity stitching** hoặc account membership.
- Data cutoff và metric version.

Không hiển thị **100% account search** (6/6) như một kết luận vững về thị trường khi chỉ có 6 account giả định.

## 14. Thực hành Python: tạo dữ liệu đồng nhất bốn grain

Phần thực hành sau dùng **Python 3, pandas và NumPy**; dữ liệu tạo **ngay trong code** từ bảng mục 2, không đọc tệp bên ngoài. Các đoạn chạy **theo thứ tự** trong một notebook/session. Câu lệnh kiểm tra bằng **assert** được giữ để phát hiện sai grain/tổng khi sửa bài.

### 14.1. Tạo bảng user → account

~~~python
import pandas as pd
import numpy as np

user_to_account = {
    "U01": "A01",
    "U02": "A05",
    "U03": "A01",
    "U04": "A04",
    "U05": "A02",
    "U06": "A02",
    "U07": "A03",
    "U08": "A03",
    "U09": "A06",
    "U10": "A04",
    "U11": "A05",
    "U12": "A06",
}

users = pd.DataFrame(
    [{"user_id": k, "account_id": v}
     for k, v in user_to_account.items()]
)
accounts = pd.DataFrame({
    "account_id": [f"A{i:02d}" for i in range(1, 7)]
})

assert len(users) == 12
assert users["user_id"].is_unique
assert len(accounts) == 6
assert accounts["account_id"].is_unique
assert set(users["account_id"]) == set(accounts["account_id"])
assert users.groupby("account_id")["user_id"].nunique().eq(2).all()
~~~

**Ghi chú về tài khoản:** Việc 6 account đều có 2 user chỉ là cách tạo bộ số dễ đối soát. Trong hệ thống thật, account có thể có kích thước rất khác nhau. Một người có thể chuyển account, bị xóa hoặc có nhiều vai trò; cần quy tắc effective-date, không dùng mapping hiện tại để sửa mọi event quá khứ.

### 14.2. Tạo 22 phiên và event logs có thứ tự

~~~python
# Trong fixture, max_stage là mốc sâu nhất trong từng session.
session_spec = [
    ("S01", "U01", "paid"),
    ("S02", "U01", "detail"),
    ("S03", "U01", "paid"),
    ("S04", "U02", "checkout"),
    ("S05", "U02", "search"),
    ("S06", "U03", "paid"),
    ("S07", "U03", "detail"),
    ("S08", "U04", "detail"),
    ("S09", "U05", "paid"),
    ("S10", "U05", "checkout"),
    ("S11", "U06", "paid"),
    ("S12", "U06", "detail"),
    ("S13", "U06", "search"),
    ("S14", "U07", "checkout"),
    ("S15", "U07", "paid"),
    ("S16", "U08", "detail"),
    ("S17", "U08", "search"),
    ("S18", "U09", "search"),
    ("S19", "U10", "paid"),
    ("S20", "U11", "checkout"),
    ("S21", "U11", "detail"),
    ("S22", "U12", "visit"),
]

STAGES = ["visit", "search", "detail", "checkout", "paid"]
STAGE_INDEX = {stage: i for i, stage in enumerate(STAGES)}
COHORT_START = pd.Timestamp("2026-10-01T00:00:00Z")
FIRST_SESSION = pd.Timestamp("2026-10-02T00:00:00Z")
AS_OF = pd.Timestamp("2026-10-20T00:00:00Z")

session_rows = []
event_rows = []

for i, (session_id, user_id, max_stage) in enumerate(session_spec):
    start = FIRST_SESSION + pd.Timedelta(hours=3 * i)
    depth = STAGE_INDEX[max_stage]

    record = {
        "session_id": session_id,
        "user_id": user_id,
        "account_id": user_to_account[user_id],
        "session_started_at": start,
        "session_ended_at": start + pd.Timedelta(minutes=15),
        "max_stage": max_stage,
    }
    for j, stage in enumerate(STAGES):
        record[stage] = j <= depth
        if j <= depth:
            event_rows.append({
                "event_id": f"{session_id}:{stage}",
                "session_id": session_id,
                "user_id": user_id,
                "account_id": user_to_account[user_id],
                "event_name": stage,
                "event_at": start + pd.Timedelta(minutes=2 * j),
                "stage_index": j,
            })
    session_rows.append(record)

sessions = pd.DataFrame(session_rows)
events = pd.DataFrame(event_rows)

assert len(sessions) == 22
assert sessions["session_id"].is_unique
assert events["event_id"].is_unique
assert len(events) == 78   # 22 + 21 + 17 + 11 + 7
assert sessions[STAGES].sum().to_dict() == {
    "visit": 22,
    "search": 21,
    "detail": 17,
    "checkout": 11,
    "paid": 7,
}
assert sessions["session_started_at"].ge(COHORT_START).all()
assert sessions["session_started_at"].lt(
    COHORT_START + pd.Timedelta(days=7)
).all()
assert sessions["session_ended_at"].lt(AS_OF).all()
print(sessions[["session_id", "user_id",
                "account_id", "max_stage"]])
~~~

**Điều cần hiểu:** 78 event rows **không phải 78 session** và càng không phải 78 user. Một session ở stage paid có đủ năm event visit/search/detail/checkout/paid; event_count lớn hơn entity_count là điều bình thường.

### 14.3. Kiểm tra thứ tự các bước trong session

~~~python
events_sorted = events.sort_values(
    ["session_id", "event_at", "stage_index"]
)

def strict_sequence_is_valid(group):
    idx = group["stage_index"].to_numpy()
    times = group["event_at"].astype("int64").to_numpy()
    expected = np.arange(len(group))
    return (
        np.array_equal(idx, expected)
        and np.all(np.diff(times) >= 0)
    )

path_ok = events_sorted.groupby("session_id")[
    ["event_at", "stage_index"]
].apply(strict_sequence_is_valid)
assert path_ok.all()

assert events.loc[
    events["event_name"].eq("paid"), "session_id"
].nunique() == 7
~~~

**Tương thích:** Chỉ truyền hai cột cần thiết vào hàm để không phụ thuộc hành vi tự bao gồm khóa nhóm trong groupby.apply giữa các phiên bản pandas. Trong pipeline thật, một session có thể xuất hiện nhiều lần search hoặc detail. Thuật toán strict cần quy tắc **định vị một chuỗi hợp lệ**; test trên fixture chỉ xác nhận **các event được tạo tuần tự**, không phải implementation hoàn chỉnh cho mọi event log.

### 14.4. Tạo 12 order với payment, fulfillment, refund

~~~python
# order_id, originating session, paid, fulfilled, refunded
order_spec = [
    ("O01", "S01", True,  True,  False),
    ("O02", "S01", True,  True,  False),
    ("O03", "S03", True,  False, False),
    ("O04", "S04", False, False, False),
    ("O05", "S06", True,  True,  False),
    ("O06", "S09", True,  True,  True),
    ("O07", "S10", False, False, False),
    ("O08", "S11", True,  True,  False),
    ("O09", "S14", False, False, False),
    ("O10", "S15", True,  True,  False),
    ("O11", "S19", True,  False, False),
    ("O12", "S20", False, False, False),
]

session_lookup = sessions.set_index("session_id")
order_rows = []

for oid, sid, is_paid, is_fulfilled, is_refunded in order_spec:
    session = session_lookup.loc[sid]
    assert bool(session["checkout"])
    start = session["session_started_at"]

    # Created sau checkout ở phút 6, paid ở phút 8.
    created_at = start + pd.Timedelta(minutes=6, seconds=30)
    if is_paid:
        # O02 là đơn thanh toán thứ hai trong S01.
        seconds = 30 if oid == "O02" else 0
        paid_at = start + pd.Timedelta(minutes=8, seconds=seconds)
    else:
        paid_at = pd.NaT

    fulfilled_at = (
        paid_at + pd.Timedelta(days=1)
        if is_fulfilled else pd.NaT
    )
    refunded_at = (
        fulfilled_at + pd.Timedelta(days=1)
        if is_refunded else pd.NaT
    )

    order_rows.append({
        "order_id": oid,
        "originating_session_id": sid,
        "user_id": session["user_id"],
        "account_id": session["account_id"],
        "order_created_at": created_at,
        "paid_at": paid_at,
        "fulfilled_at": fulfilled_at,
        "refunded_at": refunded_at,
        "created": True,
        "paid": is_paid,
        "fulfilled": is_fulfilled,
        "refunded": is_refunded,
    })

orders = pd.DataFrame(order_rows)
for col in [
    "order_created_at", "paid_at", "fulfilled_at", "refunded_at"
]:
    orders[col] = pd.to_datetime(orders[col], utc=True)

assert len(orders) == 12
assert orders["order_id"].is_unique
assert orders[["created", "paid", "fulfilled"]].sum().to_dict() == {
    "created": 12, "paid": 8, "fulfilled": 6
}
assert orders["refunded"].sum() == 1
assert (~orders["paid"] | orders["created"]).all()
assert (~orders["fulfilled"] | orders["paid"]).all()
assert (~orders["refunded"] | orders["fulfilled"]).all()
assert (
    orders.loc[orders["paid"], "paid_at"]
    >= orders.loc[orders["paid"], "order_created_at"]
).all()
assert orders["order_created_at"].lt(AS_OF).all()
assert orders.loc[
    orders["fulfilled"], "fulfilled_at"
].lt(AS_OF).all()
print(orders[["order_id", "originating_session_id",
              "paid", "fulfilled", "refunded"]])
~~~

**Order O06** là paid và fulfilled **trước khi** refunded. Đây là mối quan hệ **trạng thái theo thời gian**; không được dùng status cuối như một phép xóa các mốc lịch sử khi báo paid/fulfilled ever.

### 14.5. Xác minh một phiên có nhiều order

~~~python
orders_by_session = orders.groupby(
    "originating_session_id"
).agg(
    created_orders=("order_id", "nunique"),
    paid_orders=("paid", "sum"),
)

assert orders_by_session.loc["S01", "created_orders"] == 2
assert orders_by_session.loc["S01", "paid_orders"] == 2
assert orders["originating_session_id"].nunique() == 11
assert orders.loc[orders["paid"],
                  "originating_session_id"].nunique() == 7

# Paid session flag phải bằng "ít nhất một paid order trong session".
paid_session_flag = orders.groupby(
    "originating_session_id"
)["paid"].any()
derived = (
    sessions["session_id"]
    .map(paid_session_flag)
    .fillna(False)
    .astype(bool)
    .to_numpy()
)
assert np.array_equal(derived, sessions["paid"].to_numpy())
~~~

Một phiên S01 có hai order thanh toán, nhưng **session paid** chỉ là một cờ True. Chỉ số **8 paid orders** là câu trả lời ở order grain, không thay thế **7 paid sessions**.

## 15. Thực hành Python: aggregate và dựng bốn funnel

### 15.1. Từ session flags lên user flags

~~~python
# Một user đạt bước nếu ít nhất một session đạt bước đó.
user_stage = (
    sessions.groupby("user_id")[STAGES]
    .any()
    .reset_index()
)
user_funnel = users.merge(
    user_stage, on="user_id",
    how="left", validate="one_to_one"
)
assert len(user_funnel) == 12
assert user_funnel[STAGES].notna().all().all()

# Một account đạt bước nếu bất kỳ member nào đạt bước đó.
account_funnel = (
    user_funnel.groupby("account_id")[STAGES]
    .any()
    .reset_index()
)
assert len(account_funnel) == 6
assert account_funnel["account_id"].is_unique
~~~

**Đây là any-member account funnel.** Nếu yêu cầu nhiều thành viên phải hoàn thành nhiều vai trò theo thứ tự, hãy viết quy tắc riêng thay cho phép **any()** đơn giản.

### 15.2. Hàm tính counts và các tỷ lệ

~~~python
def funnel_report(frame, stages, grain):
    """Tính funnel lồng nhau khi frame có một dòng/entity."""
    counts = np.array(
        [int(frame[stage].sum()) for stage in stages],
        dtype=int,
    )
    assert len(frame) == counts[0], (
        "Trong fixture mỗi entity bắt đầu bằng visit/created"
    )
    assert np.all(np.diff(counts) <= 0), (
        "Mốc không lồng nhau: kiểm tra event contract/path"
    )

    baseline = counts[0]
    overall = (
        counts / baseline if baseline > 0
        else np.full(len(counts), np.nan)
    )
    step_conversion = [np.nan]
    for j in range(1, len(counts)):
        previous = counts[j - 1]
        step_conversion.append(
            counts[j] / previous if previous > 0 else np.nan
        )

    return pd.DataFrame({
        "grain": grain,
        "stage": stages,
        "units": counts,
        "overall_rate": overall,
        "step_rate": step_conversion,
    })

user_report = funnel_report(
    user_funnel, STAGES, "user"
)
session_report = funnel_report(
    sessions, STAGES, "session"
)
account_report = funnel_report(
    account_funnel, STAGES, "account"
)
order_report = funnel_report(
    orders, ["created", "paid", "fulfilled"], "order"
)

report = pd.concat(
    [user_report, session_report, account_report, order_report],
    ignore_index=True,
)

print(
    report.assign(
        overall_pct=100 * report["overall_rate"],
        step_pct=100 * report["step_rate"],
    )[
        ["grain", "stage", "units", "overall_pct", "step_pct"]
    ].round(2).to_string(index=False)
)
~~~

Ở đây có **bốn bảng**, nhưng **không có mẫu số nào chung**. Hàm chỉ được dùng khi **cùng entity** đạt các mốc lồng nhau; với product có skip steps hoặc các hành trình không tuyến tính, cần một path definition khác.

### 15.3. Kiểm tra chính xác các kết quả bài

~~~python
def counts_of(frame, stages):
    return [int(frame[s].sum()) for s in stages]

assert counts_of(user_funnel, STAGES) == [
    12, 11, 10, 8, 6
]
assert counts_of(sessions, STAGES) == [
    22, 21, 17, 11, 7
]
assert counts_of(account_funnel, STAGES) == [
    6, 6, 5, 5, 4
]
assert counts_of(
    orders, ["created", "paid", "fulfilled"]
) == [12, 8, 6]

user_paid = float(
    user_report.loc[
        user_report["stage"].eq("paid"), "overall_rate"
    ].iloc[0]
)
session_paid = float(
    session_report.loc[
        session_report["stage"].eq("paid"), "overall_rate"
    ].iloc[0]
)
account_paid = float(
    account_report.loc[
        account_report["stage"].eq("paid"), "overall_rate"
    ].iloc[0]
)
order_paid = float(
    order_report.loc[
        order_report["stage"].eq("paid"), "overall_rate"
    ].iloc[0]
)

assert np.isclose(user_paid, 6 / 12)
assert np.isclose(session_paid, 7 / 22)
assert np.isclose(order_paid, 8 / 12)
assert np.isclose(account_paid, 4 / 6)
assert np.isclose(order_paid, account_paid)   # Trùng số, khác grain!
assert not np.isclose(user_paid, session_paid)

assert np.isclose(
    11 / 17, 0.6470588235294118
)  # Session detail -> checkout.
assert np.isclose(
    6 / 8, 0.75
)  # User checkout -> paid.
assert np.isclose(
    1 / orders["paid"].sum(), 0.125
)  # Refunds among paid orders.
~~~

### 15.4. Lỗi JOIN nở dòng và cách phát hiện

~~~python
# Đúng quan hệ one-to-many: mỗi session có thể có nhiều order.
joined = sessions[
    ["session_id", "user_id", "account_id"]
].merge(
    orders[["order_id", "originating_session_id"]],
    left_on="session_id",
    right_on="originating_session_id",
    how="left",
    validate="one_to_many",
)

# 22 session nhưng 23 hàng sau join vì S01 có 2 order.
assert len(joined) == 23
assert joined["session_id"].nunique() == 22
assert joined["order_id"].nunique() == 12

wrong_session_n = len(joined)
correct_session_n = joined["session_id"].nunique()
print({
    "wrong_rows_as_sessions": wrong_session_n,
    "correct_distinct_sessions": correct_session_n,
})
~~~

**Lỗi nghiêm trọng:** Nếu dùng **COUNT(*) = 23** sau join để báo sessions, số phiên bị nhân đôi dù mọi khóa và join đều đúng. Đếm đúng grain hoặc aggregate trước join. **Không bao giờ dựa vào số hàng sau join để ngầm suy entity count**.

### 15.5. Đối chiếu paid sessions với paid orders

~~~python
paying_sessions = sessions.loc[
    sessions["paid"], "session_id"
].nunique()
paid_orders = orders.loc[
    orders["paid"], "order_id"
].nunique()
paying_users = (
    orders.loc[orders["paid"], "user_id"].nunique()
)
paying_accounts = (
    orders.loc[orders["paid"], "account_id"].nunique()
)

assert paying_sessions == 7
assert paid_orders == 8
assert paying_users == 6
assert paying_accounts == 4

print({
    "paid_sessions": paying_sessions,
    "paid_orders": paid_orders,
    "paying_users": paying_users,
    "paying_accounts": paying_accounts,
    "paid_orders_per_paying_session": paid_orders / paying_sessions,
    "paid_orders_per_eligible_user": paid_orders / len(users),
})
~~~

Đừng làm tròn những đại lượng này rồi gộp vào một cột **ConversionRate**. **8/7** ở đây là **số đơn trung bình trên session có paid**, có thể vượt 1; nó **không phải xác suất 114,29%**.

## 16. Thực hành Python: minh họa timeline và độ bền

### 16.1. Đối chiếu các mốc thời gian của order

~~~python
assert orders["order_created_at"].notna().all()
assert (
    orders.loc[orders["paid"], "paid_at"]
    >= orders.loc[orders["paid"], "order_created_at"]
).all()
assert (
    orders.loc[orders["fulfilled"], "fulfilled_at"]
    >= orders.loc[orders["fulfilled"], "paid_at"]
).all()
assert (
    orders.loc[orders["refunded"], "refunded_at"]
    >= orders.loc[orders["refunded"], "fulfilled_at"]
).all()

# O06 vẫn được tính paid và fulfilled dù refund xảy ra sau.
o06 = orders.set_index("order_id").loc["O06"]
assert bool(o06["paid"])
assert bool(o06["fulfilled"])
assert bool(o06["refunded"])
~~~

### 16.2. Duplicate event khác duplicate session

~~~python
# Mô phỏng collector retry bằng lặp lại 3 event đã có.
retry = pd.concat(
    [events, events.head(3)],
    ignore_index=True
)

assert len(retry) == 81       # 78 event gốc + 3 retry rows.
assert retry["event_id"].nunique() == 78
assert retry["session_id"].nunique() == 22

deduplicated_events = retry.drop_duplicates(
    "event_id", keep="first"
)
assert len(deduplicated_events) == 78
~~~

Đừng dùng **DROP DISTINCT trên mọi cột** để thay cho event_id nếu các event có thể có cùng timestamp/trường nhưng vẫn là hai hành động thật. Hợp đồng idempotency phải được xác định tại producer/collector.

### 16.3. Bảng kết quả phục vụ biểu đồ

~~~python
plot_table = (
    report[["grain", "stage", "units", "overall_rate"]]
    .copy()
)
plot_table["overall_pct"] = 100 * plot_table["overall_rate"]

# Mọi hàng giữ grain và stage, tránh chồng số đếm khác đơn vị.
assert not plot_table[["grain", "stage"]].duplicated().any()
print(plot_table.round(2).to_string(index=False))
~~~

Nếu vẽ chart, hãy chia **facets/panels theo grain**, hiển thị **mẫu số đầu và n mỗi bước**. Không dùng một đường funnel duy nhất ghép 12 user → 21 session → 8 order → 4 account; đó không phải đường đi của một đơn vị thống nhất.

## 17. Thực hành R: dựng lại bốn funnel bằng base R

Phần này dùng **base R** và tự tạo cùng bảng dữ liệu, không yêu cầu package ngoài. Bạn có thể chạy riêng toàn bộ mã R theo thứ tự; không cần notebook Python ở trên.

### 17.1. Mapping user–account và session stages

~~~r
STAGES <- c("visit", "search", "detail", "checkout", "paid")

users <- data.frame(
  user_id = sprintf("U%02d", 1:12),
  account_id = c(
    "A01", "A05", "A01", "A04",
    "A02", "A02", "A03", "A03",
    "A06", "A04", "A05", "A06"
  ),
  stringsAsFactors = FALSE
)

accounts <- data.frame(
  account_id = sprintf("A%02d", 1:6),
  stringsAsFactors = FALSE
)

sessions <- data.frame(
  session_id = sprintf("S%02d", 1:22),
  user_id = c(
    "U01", "U01", "U01", "U02", "U02",
    "U03", "U03", "U04", "U05", "U05",
    "U06", "U06", "U06", "U07", "U07",
    "U08", "U08", "U09", "U10", "U11",
    "U11", "U12"
  ),
  max_stage = c(
    "paid", "detail", "paid", "checkout", "search",
    "paid", "detail", "detail", "paid", "checkout",
    "paid", "detail", "search", "checkout", "paid",
    "detail", "search", "search", "paid", "checkout",
    "detail", "visit"
  ),
  stringsAsFactors = FALSE
)

start0 <- as.POSIXct("2026-10-02 00:00:00", tz = "UTC")
sessions$session_started_at <- start0 +
  (seq_len(nrow(sessions)) - 1L) * 3 * 3600
sessions$session_ended_at <- sessions$session_started_at + 15 * 60

depth <- match(sessions$max_stage, STAGES)
stopifnot(!anyNA(depth))
for (j in seq_along(STAGES)) {
  sessions[[STAGES[j]]] <- depth >= j
}

# Join một account vào mỗi session qua user mapping đúng khóa.
sessions <- merge(
  sessions, users,
  by = "user_id",
  all.x = TRUE,
  sort = FALSE
)

stopifnot(
  nrow(users) == 12L,
  nrow(accounts) == 6L,
  nrow(sessions) == 22L,
  !anyDuplicated(users$user_id),
  !anyDuplicated(accounts$account_id),
  !anyDuplicated(sessions$session_id),
  !anyNA(sessions$account_id),
  all(sessions$visit),
  all(sessions$session_started_at <
      as.POSIXct("2026-10-08 00:00:00", tz = "UTC"))
)
~~~

**Cảnh báo:** Hàm **merge** có thể thay thứ tự dòng; mọi phép tính sau phải join bằng khóa, không bằng vị trí dòng. Event đã được gắn session_id/user_id chứ không suy từ thứ tự xuất hiện.

### 17.2. Order lifecycle độc lập

~~~r
orders <- data.frame(
  order_id = sprintf("O%02d", 1:12),
  originating_session_id = c(
    "S01", "S01", "S03", "S04",
    "S06", "S09", "S10", "S11",
    "S14", "S15", "S19", "S20"
  ),
  paid = c(
    TRUE, TRUE, TRUE, FALSE,
    TRUE, TRUE, FALSE, TRUE,
    FALSE, TRUE, TRUE, FALSE
  ),
  fulfilled = c(
    TRUE, TRUE, FALSE, FALSE,
    TRUE, TRUE, FALSE, TRUE,
    FALSE, TRUE, FALSE, FALSE
  ),
  refunded = c(
    FALSE, FALSE, FALSE, FALSE,
    FALSE, TRUE, FALSE, FALSE,
    FALSE, FALSE, FALSE, FALSE
  ),
  stringsAsFactors = FALSE
)

orders$created <- TRUE
orders <- merge(
  orders,
  sessions[, c(
    "session_id", "session_started_at",
    "user_id", "account_id", "checkout"
  )],
  by.x = "originating_session_id",
  by.y = "session_id",
  all.x = TRUE,
  sort = FALSE
)

stopifnot(
  nrow(orders) == 12L,
  !anyDuplicated(orders$order_id),
  !anyNA(orders$checkout),
  all(orders$checkout),
  sum(orders$paid) == 8L,
  sum(orders$fulfilled) == 6L,
  sum(orders$refunded) == 1L,
  all(!orders$fulfilled | orders$paid),
  all(!orders$refunded | orders$fulfilled)
)

# Xây timestamp minh họa cho lifecycle.
missing_date <- function(n) {
  as.POSIXct(rep(NA_real_, n),
             origin = "1970-01-01", tz = "UTC")
}

orders$order_created_at <- orders$session_started_at + 6.5 * 60
orders$paid_at <- missing_date(nrow(orders))
orders$fulfilled_at <- missing_date(nrow(orders))
orders$refunded_at <- missing_date(nrow(orders))

orders$paid_at[orders$paid] <- (
  orders$session_started_at[orders$paid] + 8 * 60
)
is_o02 <- orders$order_id == "O02"
orders$paid_at[is_o02] <- orders$paid_at[is_o02] + 30

orders$fulfilled_at[orders$fulfilled] <- (
  orders$paid_at[orders$fulfilled] + 86400
)
orders$refunded_at[orders$refunded] <- (
  orders$fulfilled_at[orders$refunded] + 86400
)

stopifnot(
  all(orders$paid_at[orders$paid] >=
      orders$order_created_at[orders$paid]),
  all(orders$fulfilled_at[orders$fulfilled] >=
      orders$paid_at[orders$fulfilled]),
  all(orders$refunded_at[orders$refunded] >=
      orders$fulfilled_at[orders$refunded])
)
~~~

**Đừng đọc orders theo vị trí dòng sau merge**; dùng order_id nếu cần truy cập O06/O01. Rất nhiều lỗi “tính đúng phép chia nhưng sai số” bắt đầu ở việc bảng join bị sắp xếp lại và một assignment dùng index thay vì khóa.

### 17.3. Aggregate session → user → account

~~~r
# Mỗi session có một cờ boolean cho từng bước.
user_stage <- aggregate(
  sessions[, STAGES],
  by = list(user_id = sessions$user_id),
  FUN = any
)
user_funnel <- merge(
  users, user_stage, by = "user_id",
  all.x = TRUE, sort = FALSE
)
stopifnot(nrow(user_funnel) == 12L)

# Any-member account: ít nhất một user trong account đạt mốc.
account_funnel <- aggregate(
  user_funnel[, STAGES],
  by = list(account_id = user_funnel$account_id),
  FUN = any
)
stopifnot(nrow(account_funnel) == 6L)

# Funnel của order là lifecycle riêng, không dùng visit/search.
ORDER_STAGES <- c("created", "paid", "fulfilled")

count_by_stage <- function(tbl, stages) {
  vapply(
    stages, function(stage) sum(tbl[[stage]]),
    numeric(1)
  )
}

u <- count_by_stage(user_funnel, STAGES)
s <- count_by_stage(sessions, STAGES)
a <- count_by_stage(account_funnel, STAGES)
o <- count_by_stage(orders, ORDER_STAGES)

print(u)
print(s)
print(a)
print(o)

stopifnot(
  identical(unname(as.integer(u)), c(12L, 11L, 10L, 8L, 6L)),
  identical(unname(as.integer(s)), c(22L, 21L, 17L, 11L, 7L)),
  identical(unname(as.integer(a)), c(6L, 6L, 5L, 5L, 4L)),
  identical(unname(as.integer(o)), c(12L, 8L, 6L))
)
~~~

### 17.4. Hàm report có cả overall và step rate

~~~r
funnel_report <- function(tbl, stages, grain) {
  counts <- count_by_stage(tbl, stages)
  stopifnot(
    counts[[1]] == nrow(tbl),
    all(diff(counts) <= 0)
  )

  n0 <- counts[[1]]
  overall <- if (n0 > 0) {
    counts / n0
  } else {
    rep(NA_real_, length(counts))
  }

  step <- rep(NA_real_, length(counts))
  for (k in seq_along(counts)) {
    if (k > 1L && counts[k - 1L] > 0) {
      step[k] <- counts[k] / counts[k - 1L]
    }
  }

  data.frame(
    grain = grain,
    stage = stages,
    units = as.integer(counts),
    overall_pct = 100 * overall,
    step_pct = 100 * step,
    stringsAsFactors = FALSE
  )
}

report <- rbind(
  funnel_report(user_funnel, STAGES, "user"),
  funnel_report(sessions, STAGES, "session"),
  funnel_report(orders, ORDER_STAGES, "order"),
  funnel_report(account_funnel, STAGES, "account")
)
print(report, row.names = FALSE)

stopifnot(
  abs(6/12 - 0.5) < 1e-12,
  abs(7/22 - 0.3181818182) < 1e-10,
  abs(8/12 - 2/3) < 1e-12,
  abs(4/6 - 2/3) < 1e-12
)
~~~

### 17.5. Tránh nhầm order count và session count

~~~r
paid_orders <- sum(orders$paid)
paid_sessions <- length(unique(
  orders$originating_session_id[orders$paid]
))
paying_users <- length(unique(
  orders$user_id[orders$paid]
))
paying_accounts <- length(unique(
  orders$account_id[orders$paid]
))

print(c(
  paid_orders = paid_orders,
  paid_sessions = paid_sessions,
  paying_users = paying_users,
  paying_accounts = paying_accounts
))

stopifnot(
  paid_orders == 8L,
  paid_sessions == 7L,
  paying_users == 6L,
  paying_accounts == 4L
)

# S01 có hai order nhưng một session.
stopifnot(sum(
  orders$originating_session_id == "S01"
) == 2L)

# LEFT JOIN một-nhiều sẽ nhân số dòng session.
joined <- merge(
  sessions[, c("session_id", "user_id")],
  orders[, c("originating_session_id", "order_id")],
  by.x = "session_id", by.y = "originating_session_id",
  all.x = TRUE, sort = FALSE
)
stopifnot(
  nrow(joined) == 23L,
  length(unique(joined$session_id)) == 22L
)
~~~

**Nhắc lại:** R report là **descriptive funnel**; không nên tự chạy một phép kiểm định hai tỷ lệ session như thể 22 session độc lập nếu user quay lại nhiều phiên. Bài này không tạo một A/B treatment thật.

## 18. Thực hành R: kiểm tra event order và duplicate

### 18.1. Sinh event log từ các phiên đã biết

~~~r
events_list <- lapply(seq_len(nrow(sessions)), function(i) {
  n_stage <- match(sessions$max_stage[i], STAGES)
  j <- seq_len(n_stage)
  data.frame(
    event_id = paste0(
      sessions$session_id[i], ":", STAGES[j]
    ),
    session_id = sessions$session_id[i],
    user_id = sessions$user_id[i],
    event_name = STAGES[j],
    stage_index = j - 1L,
    event_at = sessions$session_started_at[i] +
      (j - 1L) * 2 * 60,
    stringsAsFactors = FALSE
  )
})
events <- do.call(rbind, events_list)

stopifnot(
  nrow(events) == 78L,
  !anyDuplicated(events$event_id),
  length(unique(events$session_id)) == 22L,
  sum(events$event_name == "paid") == 7L
)

by_session <- split(events, events$session_id)
valid_path <- vapply(by_session, function(d) {
  identical(
    as.integer(d$stage_index),
    seq.int(0L, nrow(d) - 1L)
  ) && all(diff(as.numeric(d$event_at)) >= 0)
}, logical(1))
stopifnot(all(valid_path))
~~~

### 18.2. Mô phỏng retry event

~~~r
retry <- rbind(events, events[1:3, ])

stopifnot(
  nrow(retry) == 81L,
  length(unique(retry$event_id)) == 78L,
  length(unique(retry$session_id)) == 22L
)

# Event log hợp lệ được dedup bằng event_id.
deduped <- retry[!duplicated(retry$event_id), ]
stopifnot(nrow(deduped) == 78L)
~~~

Trường hợp thật có thể có payment attempt lặp nhưng **event_id khác nhau và đều hợp lệ**, vì vậy phải phân biệt **retry duplicate** với **hành động thật lặp**. Không xóa tất cả event có cùng user/order mà không xem loại sự kiện và idempotency key.

## 19. Gợi ý SQL: tại sao COUNT DISTINCT là chủ động chọn grain

Trong thực tế bảng event/analytics thường nằm trên warehouse. Ví dụ dưới dùng cú pháp SQL phổ biến, giả sử có bảng **sessions** và **orders** với khóa **originating_session_id**, chỉ minh họa cách đếm sau JOIN:

~~~sql
SELECT
    COUNT(DISTINCT s.session_id) AS eligible_sessions,
    COUNT(DISTINCT CASE
        WHEN o.paid_at IS NOT NULL THEN s.session_id
        ELSE NULL
    END) AS sessions_with_paid_order,
    COUNT(DISTINCT CASE
        WHEN o.paid_at IS NOT NULL THEN o.order_id
        ELSE NULL
    END) AS paid_orders
FROM sessions AS s
LEFT JOIN orders AS o
  ON o.originating_session_id = s.session_id
WHERE s.session_started_at >=
      TIMESTAMP '2026-10-01 00:00:00'
  AND s.session_started_at <
      TIMESTAMP '2026-10-08 00:00:00';
~~~

Ở data fixture, kết quả mong đợi là **22, 7, 8** (theo thứ tự).

**Lưu ý:** SQL này chỉ là ví dụ tính **counts**, không tự bảo đảm **paid xảy ra trong session**; trong production cần thêm điều kiện paid_at thuộc session window hoặc attribution rule được định nghĩa. Nếu dùng order từ một kỳ khác hoặc webhook trễ, phải ràng buộc **cohort, cutoff và thời điểm hiệu lực**. Cú pháp TIMESTAMP literal và timezone có thể khác giữa các warehouse.

### 19.1. SQL đúng toán vẫn có thể sai ý nghĩa

Hai truy vấn:

~~~sql
-- Order-level payment success:
SELECT COUNT(DISTINCT CASE WHEN paid_at IS NOT NULL
                           THEN order_id END) * 1.0
       / NULLIF(COUNT(DISTINCT order_id), 0)
       AS order_payment_rate
FROM orders;

-- Session-level paid:
SELECT COUNT(DISTINCT CASE WHEN o.paid_at IS NOT NULL
                           THEN s.session_id END) * 1.0
       / NULLIF(COUNT(DISTINCT s.session_id), 0)
       AS session_paid_rate
FROM sessions s
LEFT JOIN orders o
  ON o.originating_session_id = s.session_id;
~~~

đều có thể chạy không lỗi, nhưng chúng có **hai mẫu số** khác nhau. Dấu **NULLIF(...,0)** ngăn chia cho 0; kết quả **NULL/N/A** nên được diễn giải là **không có mẫu số hợp lệ**, không tự thay bằng 0%.

## 20. Diễn giải kết quả và ưu tiên cải thiện

### 20.1. “Mắt xích yếu” phụ thuộc đơn vị đang xét

Trong fixture:

| Grain | Bước có step conversion cần chú ý | Tỷ lệ | Có thể gợi ý điều gì? |
| --- | --- | ---: | --- |
| **User** | Checkout→Paid | **6/8 = 75%** | Hai user đạt checkout chưa có paid order trong cửa sổ. |
| **Session** | Checkout→Paid | **7/11 ≈ 63,64%** | Bốn session checkout không có paid ngay trong phiên. |
| **Order** | Created→Paid | **8/12 ≈ 66,67%** | Bốn order chưa thanh toán; cần phân loại lỗi/abandonment. |
| **Account** | Checkout→Paid | **4/5 = 80%** | Một account có member checkout nhưng không member paid. |

Những con số này cho thấy **nơi cần đặt câu hỏi**, không chứng minh nguyên nhân hoặc tự nói nên tối ưu bước nào.

Ví dụ bốn order chưa paid có thể là:

- Người dùng đổi ý.
- Lỗi thanh toán.
- Order bị tạo trùng rồi hủy.
- Không còn inventory hợp lệ.
- Thanh toán bất đồng bộ chưa đến cutoff.

**Muốn hành động:** phân tích reason/status logs, support feedback, kiểm tra dữ liệu và thử nghiệm cải thiện UX/cơ chế thanh toán. Không đồng nhất mọi non-paid order với “payment gateway lỗi”.

### 20.2. Một dashboard tốt sẽ đặt cả bốn nhìn cạnh nhau

Một bảng dành cho nhà quản lý nên có:

| Metric | Ước lượng | Nguồn sự kiện | Cảnh báo đi kèm |
| --- | ---: | --- | --- |
| **Users with paid order / eligible users** | **6/12 = 50,00%** | User cohort + orders | Quan hệ user-account, cohort 7d |
| **Sessions with paid order / sessions** | **7/22 = 31,82%** | Sessionization + paid timestamps | Có thể payment hoàn tất ngoài session |
| **Paid orders / created orders** | **8/12 = 66,67%** | Order lifecycle | Không bao gồm người chưa tạo đơn |
| **Accounts with ≥1 paid member / accounts** | **4/6 = 66,67%** | Account membership + orders | Any-member logic; n rất nhỏ |
| **Fulfilled orders / paid orders** | **6/8 = 75,00%** | Fulfillment lifecycle | Pending/censoring, cutoff |
| **Refunded orders / paid orders** | **1/8 = 12,50%** | Refunds + payments | Cửa sổ hoàn tiền |

**Không đánh dấu màu xanh “thắng” chỉ vì account rate 66,67% cao hơn user rate 50%**. Đó là so các mẫu số khác nhau.

### 20.3. Câu chữ mẫu cho báo cáo phân tích

> “Trong cohort mô phỏng gồm 6 account, 12 user, 22 session và 12 order tạo ra, có 6 user thuộc 4 account thực hiện 8 order thanh toán, diễn ra trong 7 session. Vì vậy user purchase conversion là **50,00%**, session purchase conversion **31,82%**, account purchase conversion **66,67%**, còn order payment success **66,67%**. Hai tỷ lệ cuối trùng số nhưng không cùng đơn vị. Các số có tính mô tả trong dữ liệu nhỏ giả định; không kết luận hiệu quả sản phẩm hoặc tác động nhân quả từ chúng. Bước tiếp theo là kiểm tra tình trạng 4 order chưa paid, phân biệt abandonment, lỗi thanh toán và pending, đồng thời xác minh cohort, sessionization và order status history.”

Một báo cáo ngắn nhưng có mẫu số rõ giúp tránh hiểu nhầm hơn một biểu đồ có tỷ lệ lớn mà thiếu định nghĩa.

## 21. Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng **sessions paid/sessions** rồi gọi **user conversion** | Một user có nhiều sessions | Đặt unit rõ; COUNT DISTINCT user cho user funnel |
| Đếm paid orders làm số paying users | Một user có thể thanh toán nhiều order | Tập paid order → DISTINCT user_id |
| Đếm paid users làm paid accounts | Một account có nhiều user | Map membership đúng thời điểm, DISTINCT account_id |
| Đếm **COUNT(*) sau JOIN** thành số session | S01 có 2 orders nên session bị nhân dòng | Aggregate hoặc COUNT DISTINCT session_id |
| Join user→sessions và user→orders chỉ bằng user_id | Many-to-many tạo session×order giả | Join order qua originating_session_id; kiểm tra cardinality |
| Dùng order paid/created để báo “người dùng hoàn tất mua hàng” | Bỏ toàn bộ user chưa tạo order | Dùng user cohort làm mẫu số nếu mục tiêu là mua trên user |
| Đếm payment attempts như orders | Một order có thể retry nhiều lần | DISTINCT order_id cho order funnel; attempts riêng |
| Chọn sessionization 30 phút tuần này, 60 phút tuần sau | Denominator session đổi | Version session rule, chú thích gãy time series |
| Coi payment webhook received_at là lúc user thanh toán | Có latency/late delivery | Dùng event time đáng tin; giới hạn attribution rõ |
| Dùng sự kiện paid cũ cho checkout hiện tại | Không chứng minh path hiện tại thành công | Link order/journey và strict time order |
| Tự ép counts giảm bằng cách lấy min giữa cột | Che flow skip/missing/event schema | Định nghĩa sequential hoặc independent milestone |
| Coi đơn refund như chưa từng thanh toán | Xóa lịch sử paid khi metric ever-paid | Tách ever paid, net paid và refund guardrail |
| Đánh đồng non-fulfilled với thất bại vĩnh viễn | Order có thể pending/chưa mature | Chốt cutoff, theo dõi đủ kỳ, phân loại status |
| Account có member checkout khác member paid | Any-member metric có thể quá dễ | Định nghĩa quy trình role, same-user hay any-member |
| So 50% user và 31,82% session rồi kết luận sản phẩm tụt | Khác grain, không cùng estimand | Trình bày song song với tên mẫu số |
| Tính 8/7 thành “114% session conversion” | 8/7 là orders per paying session | Dùng đơn vị **order/session**, không % xác suất |
| Đếm sessions làm n độc lập trong A/B user-randomized | Các session trong user phụ thuộc | Tôn trọng đơn vị randomization trong inference |
| Lọc chỉ created orders để đánh giá tổng tác động A/B | Order created là biến hậu treatment | ITT trên eligible randomized users; order metric diagnostic |
| Bỏ qua membership effective date | User/account có thể chuyển nhóm | Mapping tại thời điểm phù hợp, ghi version |
| Nhìn conversion toàn hệ thống bỏ qua channel mix | Thay cơ cấu cohort có thể làm tỷ lệ đổi | Counts/rates theo baseline segment và overall weighted |
| Dùng CI binomial với n=22 session độc lập | Cùng user xuất hiện nhiều sessions | Cluster/design-based inference khi cần |
| Cố tính 0% khi denominator=0 | Không có cơ hội quan sát | N/A và ghi mẫu số 0 |

## 22. Checklist trước khi công bố một funnel

### 22.1. Hợp đồng nghiệp vụ

- [ ] **Câu hỏi kinh doanh** cần trả lời là về người dùng, phiên, đơn hay account?
- [ ] Có **định nghĩa population/entry event** và các loại trừ hợp lệ trước khi đo?
- [ ] Có **mốc đầu, mốc cuối, cửa sổ**, đủ follow-up và timestamp nguồn?
- [ ] Có quyết định **milestone coverage** hay **strict sequential conversion**, cho phép restart/skip hay không?
- [ ] Có phân biệt **step rate** và **overall rate**, gắn nhãn rõ mẫu số?
- [ ] Có mô tả tình huống **thanh toán ngoài session**, callback trễ và attribution?
- [ ] Có xác định **ever paid, currently paid, refunded, net success**?
- [ ] Account-level là **any member**, **same user** hay **role-specific workflow**?

### 22.2. Kỹ thuật dữ liệu

- [ ] Khóa user_id/session_id/order_id/account_id đã unique ở bảng nguồn?
- [ ] Event_id hoặc idempotency key có được dùng để loại retry duplicate?
- [ ] Join order qua originating_session_id, không nhân sessions × orders bằng user_id?
- [ ] Membership mapping có hiệu lực tại thời điểm event?
- [ ] Event time, received_at, watermark và cutoff được kiểm tra?
- [ ] Null khác 0, pending khác failure, denominator=0 được biểu thị N/A?
- [ ] Với fixture, counts đã khớp **12/22/12/6** ở bốn bảng?
- [ ] Số unit từng bước và cờ của một entity có tuân theo path định nghĩa không?

### 22.3. Diễn giải và quyết định

- [ ] Khi so A/B đã biết **đơn vị được ngẫu nhiên hóa**, không coi event/sessions là độc lập vô điều kiện?
- [ ] Nếu dùng order funnel, đã giải thích nó **chỉ gồm người/order đã được tạo**?
- [ ] Nếu dùng session funnel, có kèm sessions/user và sessionization version?
- [ ] Nếu dùng account funnel, có kích thước team và sự khác biệt vai trò?
- [ ] Có chỉ số chất lượng: refunded, fulfilled, complaints, payment errors, net revenue?
- [ ] Có n và uncertainty/caveats phù hợp thay vì chỉ phần trăm?
- [ ] Có kế hoạch kiểm tra nguyên nhân (phản hồi người dùng/logs/test), không suy causal chỉ từ funnel?

## 23. Bài tập thực hành

**Bài A–D** sử dụng đúng dữ liệu giả định **6 account, 12 user, 22 session, 12 order** ở mục 2. **Bài E–G** là các tình huống riêng, không cộng số vào bảng chính.

### Bài A — Chọn grain và giải thích bốn tỷ lệ

1. Nêu grain của một bảng khi **mỗi dòng đại diện U01**; của bảng khi mỗi dòng đại diện S01; của bảng O01; của bảng A01.
2. Từ bảng dữ liệu, tính **user purchase conversion**.
3. Tính **session purchase conversion**.
4. Tính **order payment success**.
5. Tính **account purchase conversion**.
6. Hai tỷ lệ nào tình cờ bằng nhau? Vì sao không thể gọi chúng là cùng metric?
7. Một dashboard ghi “Payment conversion = 66,67%” thiếu những thành phần định nghĩa nào?

### Bài B — Step rate, overall rate, drop-off

Với session funnel:

\[
22\to21\to17\to11\to7.
\]

1. Tính **detail overall rate** trên 22 session.
2. Tính **search→detail step rate**.
3. Tính **detail→checkout step rate** và drop-off.
4. Tính **checkout→paid step rate**.
5. Tại sao **7/11** không phải tỷ lệ session paid trên toàn bộ session?
6. Với user funnel \(12\to11\to10\to8\to6\), tính **checkout→paid step rate** và so với session funnel. Có thể kết luận UX phiên chắc chắn kém hơn UX người dùng không?

### Bài C — Một account, nhiều user; một session, nhiều orders

1. Account A01 có U01 và U03 đều paid. Account paid count của A01 là **mấy**?
2. U01 có S01 và S03 đều paid. User paid count của U01 là **mấy**?
3. S01 có hai paid orders O01 và O02. Session paid count của S01 là **mấy**?
4. Với 8 order paid trên 7 paying sessions, \(8/7\) là loại chỉ số nào? Có được viết **114,29% session paid** không?
5. Giả sử JOIN sessions với orders tạo 23 dòng. Điều gì sai nếu dùng **COUNT(*)** làm n_session?
6. Vì sao account A05 có checkout nhưng không paid, trong khi account A06 chỉ có search?

### Bài D — Status và timeline

1. O06 đã paid, fulfilled rồi refunded. Nó có nằm trong **ever paid** không?
2. O06 có nằm trong **ever fulfilled** không? Có nằm trong refund guardrail không?
3. Với 1 refunded order trên 8 paid orders, tính refunded-among-paid.
4. Với 6 fulfilled orders trên 8 paid orders, tính paid→fulfilled step rate.
5. Vì sao không tự coi O03 hoặc O11 chưa fulfilled là lỗi giao hàng vĩnh viễn?
6. Nếu webhook paid đến sau session_end, có thể gán cho session tạo order không? Cần công bố quy tắc gì?

### Bài E — Strict sequence khác milestone coverage

Một user khác, **không thuộc 12 user ở fixture**, có:

| Timestamp | Event |
| --- | --- |
| 09:00 | Paid cho order R01 |
| 10:00 | Search cho lựa chọn mới |
| 10:05 | Detail cho lựa chọn mới |
| 10:10 | Checkout tạo order R02 |
| 10:30 | Payment R02 thất bại |

1. Nếu tính **ever paid** toàn lịch sử, user này có paid không?
2. Nếu tính **strict funnel search→detail→checkout→paid** cho hành trình R02, có paid không?
3. Những khóa nào cần mang vào event để không dùng R01 trả lời nhầm cho R02?
4. Nêu hai chính sách khác nhau nếu user có thể bắt đầu nhiều journeys: **first journey** và **any completed journey**.
5. Nêu rủi ro khi dùng **ingestion time** thay event time trong một funnel có callback bất đồng bộ.

### Bài F — Thiết kế thử nghiệm và lựa chọn grain

Một công ty thay đổi giao diện checkout theo **account**, mỗi account có 2–50 user, mỗi user có nhiều phiên và nhiều order. Nhóm phân tích đề xuất:

> “Randomize 40 account nhưng xem 80.000 sessions làm 80.000 quan sát độc lập. Chỉ phân tích orders đã tạo và lấy paid/created để kết luận treatment làm user dễ mua hơn. Khi một account có hai user paid, tính hai lần vào account conversion. Chọn kết quả có p nhỏ nhất trong bốn funnel để báo cáo.”

Hãy chỉ ra **ít nhất sáu vấn đề**. Đề xuất:

- Một **primary ITT metric** với mẫu số hợp lý.
- Một **diagnostic order metric**.
- Một **session UX metric**.
- Một **account-level adoption metric**.
- Cách xử lý uncertainty, multiple testing và guardrails.

### Bài G — Biến đổi dữ liệu giữa phiên và tài khoản

Trong một sản phẩm riêng có **3 account**:

- Account X có 1 user, người đó mua.
- Account Y có 20 user, không ai mua.
- Account Z có 2 user, chỉ một người mua.

1. Tính user purchase conversion nếu **mọi user** đều đủ điều kiện.
2. Tính account purchase conversion theo rule any member.
3. Tại sao hai tỷ lệ khác nhau lớn?
4. Nếu người ra quyết định muốn biết “bao nhiêu tổ chức đã bắt đầu có giá trị”, grain nào phù hợp hơn?
5. Nếu muốn biết “bao nhiêu người trong các tổ chức thực sự có giá trị”, grain nào phù hợp hơn?

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** U01 là **user**, S01 là **session**, O01 là **order**, A01 là **account**. User conversion = **6/12=50,00%**. Session conversion = **7/22≈31,82%**. Order payment success = **8/12≈66,67%**. Account purchase conversion = **4/6≈66,67%**. Order và account trùng tỷ lệ **do số tình cờ**, nhưng một mẫu số là **12 orders created**, một mẫu số là **6 eligible accounts**. “Payment conversion=66,67%” thiếu grain, metric numerator/denominator, cohort, time window, qualifying event, identity và status logic.

**Bài B:** Session detail overall = **17/22≈77,27%**. Search→detail = **17/21≈80,95%**. Detail→checkout = **11/17≈64,71%**, drop-off = **6/17≈35,29%**. Checkout→paid = **7/11≈63,64%**. Đây là **step rate** trên 11 checkout sessions; overall paid là **7/22≈31,82%**. User checkout→paid = **6/8=75,00%**; hai tỷ lệ khác nhau do đơn vị/cửa sổ cơ hội khác. **Không kết luận nhân quả** về UX từ việc so hai grain.

**Bài C:** A01 được đếm **1 paid account**, U01 **1 paid user**, S01 **1 paid session**, nhưng S01 có **2 paid orders**. \(8/7≈1,1429\) là **paid orders/paying session**, tức **1,14 đơn/phiên có thanh toán**, không phải 114,29% session chuyển đổi. JOIN session→order tạo thêm một dòng cho S01; n_session đúng là **COUNT DISTINCT session_id =22**, không phải 23. A05 có checkout từ U02/U11 nhưng không ai paid; A06 có U09 search và U12 visit, không có detail/checkout.

**Bài D:** O06 được tính **ever paid**, **ever fulfilled** và **refunded** nếu đúng các mốc lịch sử. Refund rate among paid = **1/8=12,50%**; fulfilled among paid = **6/8=75,00%**. O03/O11 chưa fulfilled ở cutoff **không nhất thiết thất bại vĩnh viễn**; cần xem SLA, mature window, cancellation/pending và trạng thái thực. Payment webhook đến sau session có thể được gán cho originating session nếu đã có **attribution rule có TTL, order/session linkage và event time đáng tin**; nếu session paid được định nghĩa chỉ paid thực trong phiên thì không được tự gán.

**Bài E:** User có **ever paid** do R01, nhưng **strict funnel của hành trình R02 không có paid**, vì payment R02 thất bại. Cần **order_id, session_id, user_id, journey_id nếu có, event_at**, và mapping status/attempt để không trộn R01 với R02. **First journey** có thể thất bại trong khi **any completed journey** thành công; metric contract phải chọn. Ingestion delay có thể đảo thứ tự event và tạo thành công giả.

**Bài F:** Các lỗi: (1) randomization theo **account**, n độc lập không phải 80.000 sessions; (2) users/sessions trong cùng account phụ thuộc; (3) order created có thể là biến sau treatment, lọc orders tạo post-treatment selection; (4) paid/created không đo total ITT user purchase; (5) một account có nhiều users paid vẫn chỉ là **một account paid** theo any-member; (6) chọn p nhỏ nhất trong bốn funnel gây multiple testing/cherry-picking; (7) cần SRM ở **account level**; (8) account sizes 2–50 nên cần xem heterogeneity và weighting; (9) sessionization/cutoff có thể ảnh hưởng metric; (10) cần refund/latency/net revenue guardrails. Có thể chọn **primary account-level ITT** = accounts có ≥1 paying member / randomized eligible accounts, hoặc **user-level ITT** trên eligible users tùy mục tiêu, nhưng uncertainty phải theo **account randomization/cluster**. Diagnostics: paid orders/created orders, sessions with paid/eligible sessions, active seats/account, net revenue/account, refunds, errors, complaints. Prespecify primary/guardrails và stopping rule.

**Bài G:** Tổng users = \(1+20+2=23\), paying users = \(1+0+1=2\), user conversion **2/23≈8,70%**. Paying accounts X và Z = **2/3≈66,67%**. Hai tỷ lệ khác mạnh vì account Y có **20 non-paying users** nhưng vẫn chỉ đóng góp một account chưa paid. Với mục tiêu **tổ chức nhận giá trị**, grain account phù hợp hơn; với mục tiêu **người dùng cá thể nhận giá trị**, grain user phù hợp hơn. Có thể cần cả hai, và so account sizes/cơ hội.

</details>

## 24. Ghi nhớ

- **Funnel phải có một grain nhất quán:** user, session, order hoặc account. Không dùng số dòng event/SQL JOIN làm số đơn vị nếu chưa xác minh khóa.
- **User funnel** cho biết bao nhiêu người đạt một mốc qua nhiều session; **session funnel** cho biết bao nhiêu phiên đạt mốc trong quy tắc phiên; **order funnel** theo dõi lifecycle của những đơn **đã được tạo**; **account funnel** đo số tổ chức/nhóm có member hoặc workflow hoàn thành.
- Cùng một bộ dữ liệu giả định: **12 user → 6 paid users (50%)**; **22 session → 7 paid sessions (31,82%)**; **12 created orders → 8 paid orders (66,67%)**; **6 account → 4 paid accounts (66,67%)**.
- Hai tỷ lệ **66,67%** không đồng nghĩa; một là **orders/order**, một là **accounts/account**.
- **Overall conversion** dùng mẫu số đầu funnel; **step conversion** dùng mẫu số của bước trước. Chúng chỉ nối bằng phép nhân khi cùng entity/cửa sổ và các mốc lồng nhau.
- **Milestone coverage** (đã từng đạt) không tự bằng **strict sequential path** (đạt đúng thứ tự/đúng order hoặc journey).
- **Một session có thể tạo nhiều order**, một user có nhiều session, một account có nhiều user; JOIN một-nhiều phải được xử lý bằng khóa đúng và aggregation đúng grain.
- **Sessionization, identity stitching, membership effective date, payment webhook, refunds và right censoring** có thể làm thay đổi cách đọc funnel.
- **Order funnel đã condition trên order created**, nên không thay user-level ITT; **suy luận A/B phải tôn trọng đơn vị randomization**, không coi mọi session/order là độc lập.
- **Tỷ lệ mô tả không phải tác động nhân quả**. Quyết định tốt cần metric contract, data quality, uncertainty phù hợp, guardrails và nghiên cứu nguyên nhân.

Trước khi gửi dashboard funnel, hãy hỏi: **“Mẫu số của tỷ lệ này là bao nhiêu *đơn vị gì* — và có hành động nào làm đổi số đơn vị ấy mà không làm giá trị thực tốt hơn không?”**





