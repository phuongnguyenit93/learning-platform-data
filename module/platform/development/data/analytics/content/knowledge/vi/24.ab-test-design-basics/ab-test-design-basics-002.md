# Chọn treatment, control, đối tượng đủ điều kiện và đơn vị ngẫu nhiên

> **Nguyên tắc thiết kế:** Một A/B test đáng tin bắt đầu **trước khi có p-value**: xác định chính xác **treatment là thay đổi nào**, **control nhận trải nghiệm nào**, **ai đủ điều kiện trước khi bị tác động**, và **đơn vị nào được ngẫu nhiên hóa**. Nếu một người bị phân nhiều nhóm, nếu chọn người dựa trên hành vi sau treatment, hoặc nếu người ở hai nhóm ảnh hưởng lẫn nhau, chênh lệch quan sát có thể không còn trả lời câu hỏi mà nhóm sản phẩm đặt ra.

Bài thuộc chương **Thiết kế A/B test cơ bản**, trong module **DATA_ANALYTICS**. Người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đề xuất khuyến nghị có căn cứ. Ở đây, trọng tâm là **thiết kế thử nghiệm trước khi thu thập kết quả**, vì mã kiểm định đúng không thể cứu một thí nghiệm bị gán nhóm hoặc chọn mẫu sai.

**Sau bài học, bạn có thể:**

1. Viết một **experiment contract** nêu treatment, control, biến kết quả, quần thể mục tiêu và mục tiêu quyết định.
2. Định nghĩa **eligibility** bằng điều kiện đo **trước can thiệp**, tách rõ eligible, assigned, exposed và converted.
3. Chọn và biện hộ **đơn vị ngẫu nhiên** (người dùng, tài khoản, đặt chỗ, chủ nhà/cụm hay khung thời gian).
4. Phân biệt **đơn vị gán**, **đơn vị đo** và **đơn vị phân tích**; tránh đếm nhiều phiên của cùng một người như nhiều người độc lập.
5. Thiết kế phân bổ 50:50, phân tầng thị trường, giữ nhóm ổn định, kiểm tra cân bằng/SRM và ghi log đủ để kiểm toán.
6. Tính một ví dụ A/B có phân tầng theo thị trường; giải thích **ITT**, độ bất định, ngưỡng tác động kinh doanh và các giới hạn khi triển khai.
7. Nhận biết rủi ro **post-treatment selection**, *spillover*, *contamination*, thiếu dữ liệu, thời gian theo dõi chưa đủ và nghiệm thu chất lượng thử nghiệm.

## 1. Bắt đầu từ quyết định, không phải nút “Start experiment”

Một ứng dụng cho thuê muốn giảm sự do dự ở bước xác nhận đặt chỗ. Nhóm sản phẩm dự kiến hiển thị **khung tóm tắt phí và điều khoản hủy** ngay tại bước xác nhận.

**Câu hỏi kinh doanh:**

> “Nếu áp dụng khung tóm tắt này cho những người dùng đủ điều kiện, tỷ lệ hoàn tất đặt chỗ trong bảy ngày có tăng đủ để triển khai, mà không làm tăng hủy đơn và yêu cầu hỗ trợ không?”

Để kiểm tra, cần chốt ba nhóm khái niệm:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| **Treatment** | Nhóm thử nghiệm sẽ nhìn thấy **đúng thay đổi nào**, phiên bản nào, ở đâu và khi nào? |
| **Control** | Nhóm so sánh nhận trải nghiệm nền nào? Có cùng luồng thanh toán, giá, ưu đãi và cách logging không? |
| **Eligibility** | Người dùng **nào được phép tham gia** theo thông tin xác định trước khi treatment có thể ảnh hưởng hành vi? |
| **Randomization unit** | Nhãn control/treatment được gán **cho người, phiên, thiết bị, booking hay chủ nhà**? |
| **Primary outcome** | Chuyển đổi được tính bằng biến nào, trên đơn vị nào và trong cửa sổ nào? |
| **Estimand** | Ta ước lượng tác động của **được gán phiên bản mới** hay của **thực sự nhìn thấy/click**? |
| **Guardrails** | Khiếu nại, hoàn tiền, tỷ lệ hủy, độ trễ trang và lỗi thanh toán có bị ảnh hưởng xấu không? |
| **Decision rule** | Hiệu ứng tối thiểu đáng triển khai là bao nhiêu? Kết quả và bất định nào sẽ thay đổi quyết định? |

**Dữ liệu và số liệu ở bài này đều là giả định để học**, không phải kết quả thử nghiệm thực tế của doanh nghiệp. Các ví dụ thị trường HCM/HN chỉ là hai tầng của bộ dữ liệu minh họa.

## 2. Treatment: định nghĩa biến thể đủ chính xác để có thể kiểm tra

Giả định treatment của thử nghiệm là **một gói thay đổi UI đã chốt**:

| Thuộc tính | **Control (A)** | **Treatment (B)** |
|---|---|---|
| Màn hình | Luồng xác nhận đặt chỗ đang sử dụng | **Cùng luồng**, thêm khung tóm tắt phí và điều khoản hủy ở vị trí đã định |
| Giá và khuyến mãi | Chính sách đang sử dụng | **Không thay đổi** so với control |
| Phương thức thanh toán | Giống hiện tại | **Giữ nguyên** |
| Cửa sổ chuyển đổi | 7 ngày từ mốc gán hợp lệ | **Cùng 7 ngày** |
| Tracking | Ghi assignment, hành vi, chuyển đổi và guardrail | **Ghi tương đương** |
| Thời gian phát hành | Cùng giai đoạn thử nghiệm | **Cùng giai đoạn thử nghiệm** |

### 2.1. Treatment không chỉ là tên cột

Viết `group = "treatment"` là chưa đủ. Cần mô tả:

- **Ai thấy** khung tóm tắt: tài khoản đủ điều kiện trên phiên bản ứng dụng hỗ trợ.
- **Khi nào** khung xuất hiện: tại bước xác nhận, sau khi đã xác định eligibility và gán nhóm.
- **Nội dung và thứ tự hiển thị**: các mục phí, điều khoản, vị trí, bản dịch, điều kiện lỗi.
- **Phiên bản tính năng**: feature flag, phiên bản giao diện, thời điểm thay đổi và rollback.
- **Trường hợp không load được khung**: hệ thống vẫn phải biết người đó **đã được gán treatment** dù màn hình có thể lỗi.
- **Thành phần giữ nguyên**: giá, ưu đãi, chính sách và tracking để giảm số nguyên nhân thay đổi đồng thời.

Nếu treatment **đồng thời** thêm khung thông tin, đổi giá và giảm bước thanh toán, thí nghiệm chỉ ước lượng tác động của **gói thay đổi kết hợp**. Nó **không tách riêng** được phần đóng góp của từng thay đổi nếu không có thiết kế nhiều nhánh/factorial phù hợp.

### 2.2. Control phải là một đối chứng có thể so sánh

Control không có nghĩa “không làm gì” trong mọi thí nghiệm; đó là **điều kiện tham chiếu được định nghĩa trước**. Với ví dụ này, control là luồng đang hoạt động, không có khung tóm tắt mới. Hai nhóm vẫn cần chịu các điều kiện đo lường giống nhau.

Không nên để treatment có tracking conversion mới còn control tiếp tục tracking cũ với định nghĩa khác, rồi xem chênh lệch như tác động sản phẩm. **Instrumentation là một phần của thiết kế**, không chỉ vấn đề kỹ thuật sau thí nghiệm.

Khi cần kiểm tra xem bản thân thao tác triển khai có làm méo số liệu không, có thể chạy **A/A test**: hai nhóm đều dùng cùng trải nghiệm nhưng vẫn phân nhóm và đo như một thí nghiệm. A/A giúp kiểm tra phân bổ và logging, **không chứng minh** mọi thí nghiệm A/B sau này sẽ hợp lệ.

## 3. Eligibility: xác định ai đủ điều kiện trước treatment

### 3.1. Định nghĩa quần thể mục tiêu

Trong ví dụ minh họa, một tài khoản được xem là **đủ điều kiện tại lần đầu đi vào bước xác nhận đặt chỗ** trong kỳ thử nghiệm nếu đồng thời thỏa:

1. Là **tài khoản người dùng thực** đã có `user_id` ổn định, không phải tài khoản kiểm thử, bot hoặc tài khoản nhân viên phục vụ QA.
2. Đang sử dụng một phiên bản ứng dụng **có hỗ trợ cả hai biến thể** tại thời điểm kiểm tra đủ điều kiện.
3. Thuộc **một trong hai thị trường HCM hoặc HN** theo thuộc tính nền được ghi nhận **tại mốc kiểm tra đủ điều kiện**.
4. Chưa bị gán vào **một thí nghiệm xung đột** đã được quy định trước.
5. Đã phát sinh **sự kiện bước xác nhận hợp lệ**, xảy ra **trước khi** khung treatment có khả năng xuất hiện.

**Mốc eligibility phải có trước treatment.** Sự kiện vào bước xác nhận không được là hành vi **chỉ một nhóm treatment mới có thể tạo ra**, nếu không cơ chế lựa chọn sẽ phụ thuộc vào treatment.

Người đã được gán **chính thí nghiệm này** từ lượt trước không được xem là “người mới để randomize lần nữa”. Hệ thống phải **đọc lại nhóm đã gán**, không tạo một nhóm mới vì họ quay lại ứng dụng.

### 3.2. Điều kiện không nên dùng để chọn mẫu ban đầu

| Điều kiện đề xuất | Có phù hợp làm eligibility trước gán? | Lý do |
|---|---|---|
| `market` tại thời điểm vào bước xác nhận, trước tính năng | **Có thể** | Là thuộc tính nền cần thiết để xác định phạm vi và phân tầng. |
| Phiên bản ứng dụng đã biết **trước gán** | **Có thể** | Tránh gán người vào biến thể không thể hiển thị, nếu quy tắc giống hai nhóm. |
| Tài khoản bot/QA xác định trước gán | **Có thể** | Loại khỏi quần thể nghiên cứu theo kế hoạch. |
| “Đã click vào khung tóm tắt” | **Không** | Click chỉ có thể phát sinh **sau treatment**, và control không có cùng khung. |
| “Đã hoàn tất đặt chỗ” | **Không** | Đây chính là **outcome**; chọn theo outcome làm sai mẫu số. |
| “Đã quay lại ứng dụng ít nhất một lần sau gán” | **Không**, nếu dùng làm lọc ITT | Treatment có thể thay đổi khả năng quay lại. |
| “Chỉ giữ những người load khung thành công” | **Không** cho phân tích ITT chính | Loại người lỗi load theo treatment tạo chọn lọc hậu can thiệp. |
| “Chỉ những người có tracking đầy đủ” | **Không tự động** | Logging thiếu có thể phụ thuộc nhóm và outcome; cần đánh giá missingness. |

**Không nhầm eligibility với exposure.** Eligibility là quyền **được vào thí nghiệm** theo điều kiện trước gán; exposure là sự kiện **thực sự tiếp xúc** với biến thể sau gán.

### 3.3. Bốn mốc trạng thái cần lưu riêng

```mermaid
flowchart TD
    A["Người dùng vào bước xác nhận"] --> B{"Đủ điều kiện trước gán?"}
    B -->|Không| C["Không vào thí nghiệm; ghi lý do"]
    B -->|Có| D["Kiểm tra assignment đã tồn tại"]
    D --> E["Gán hoặc đọc lại control/treatment cố định"]
    E --> F["Ghi assignment và thời gian"]
    F --> G["Có thể phát sinh exposure sau gán"]
    F --> H["Theo dõi outcome của mọi người đã gán"]
    G --> H
    H --> I["Phân tích ITT và guardrails"]
```

Bốn nhãn khái niệm thường dùng:

- **Eligible:** đạt tiêu chí đầu vào tại mốc xác định.
- **Assigned:** được gán control hoặc treatment theo cơ chế ngẫu nhiên hóa.
- **Exposed:** thật sự nhận/nhìn biến thể, nếu đo được đáng tin.
- **Converted:** đạt biến kết quả theo định nghĩa trong cửa sổ đo.

Chúng **không có cùng mẫu số**. Không được suy rằng `assigned=exposed=converted` hoặc tự thay mẫu số bằng số exposed để p-value nhỏ hơn.

## 4. Chọn đơn vị ngẫu nhiên: đơn vị nào thực sự nhận chính sách?

### 4.1. Đơn vị gán, đo và phân tích không bắt buộc trùng nhau

Một người có thể mở ba phiên, xem năm tin nhắn và tạo hai đặt chỗ. Nếu người đó chỉ được chọn **một phiên bản UI cho toàn bộ trải nghiệm**, đơn vị ngẫu nhiên hóa hợp lý thường là **`user_id`**.

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Randomization unit** | `user_id` | Đơn vị nhận nhãn control/treatment. |
| **Exposure event** | Một lần render màn hình xác nhận | Giúp kiểm tra delivery/funnel, nhưng có thể có nhiều event cho một user. |
| **Raw outcome event** | Một `booking_id` được xác nhận | Có thể nhiều event hoặc nhiều booking trên một người. |
| **Primary analysis unit** | `user_id` | `converted_i=1` nếu **ít nhất một** booking hợp lệ trong 7 ngày. |
| **Stratification unit** | Thị trường nền của người dùng | Nhóm dùng để cân bằng phân bổ, **không phải** đơn vị được gán. |

Nếu tính chuyển đổi bằng `COUNT(booking_id)/COUNT(session_id)`, ta đã đổi KPI thành tỷ lệ theo booking/session, không còn là tỷ lệ **người dùng được gán có ít nhất một booking**. Có thể báo các KPI bổ sung đó, nhưng phải ghi rõ estimand và đơn vị, và xử lý tương quan khi một người có nhiều quan sát.

### 4.2. Khi nào dùng đơn vị nào?

| Thay đổi đang thử | Đơn vị gán có thể phù hợp | Rủi ro phải kiểm tra |
|---|---|---|
| UI xác nhận dùng trên nhiều phiên/thiết bị của cùng tài khoản | **Người dùng/tài khoản ổn định** | Một người nhận hai nhóm nếu đăng nhập nhiều thiết bị, guest ID đổi sau login. |
| Thông báo theo người dùng đã đăng ký | **Người dùng** | Nhiều push token/thiết bị phải kế thừa một nhóm. |
| Một thay đổi **độc lập cho từng giao dịch** và không có carryover thực tế | Có thể là **booking** | Người dùng học từ booking đầu, nên booking sau **không độc lập**; treatment có thể ảnh hưởng hành vi tương lai. |
| Công cụ quản lý giá cho chủ nhà, ảnh hưởng mọi listing của chủ | **Chủ nhà / cụm** | Nhiều listing/booking của cùng chủ phải cùng nhóm; ít cụm làm giảm power. |
| Chính sách ảnh hưởng nguồn cung chung hoặc giá thị trường | **Cụm thị trường/khung thời gian** theo thiết kế | Spillover giữa người, cân bằng mùa vụ và hiệu ứng tồn dư (*carryover*). |
| Giao diện riêng cho từng phiên truy cập | **Phiên**, chỉ nếu phù hợp câu hỏi | Người cùng tài khoản nhận trải nghiệm khác nhau, kết quả phiên trước ảnh hưởng phiên sau. |

**Quy tắc thực hành:** Chọn đơn vị **nhỏ nhất mà treatment có thể được gán nhất quán, không gây giao thoa không kiểm soát giữa hai nhóm**. “Nhỏ nhất” không có nghĩa luôn chọn dòng event. Khi có tương tác mạng lưới/thị trường, cần cân nhắc **cluster randomization**, **switchback** hoặc thiết kế đo interference.

### 4.3. Số dòng không phải số đơn vị độc lập

Ví dụ 600 người treatment tạo 3.000 lượt vào màn hình. **600** mới là số đơn vị đã gán nếu randomize theo người. Không được xem 3.000 lượt là 3.000 người độc lập khi tính sai số chuẩn cho tỷ lệ chuyển đổi theo người.

Nếu thử nghiệm ngẫu nhiên hóa **theo chủ nhà**, 20 chủ nhà mỗi bên có thể tạo hàng chục nghìn booking, nhưng số đơn vị ngẫu nhiên hóa chỉ là **40 chủ nhà**. Phải chọn phương pháp phân tích phản ánh cấu trúc cụm và số cụm; không biến volume event thành power ảo.

## 5. Đơn vị ngẫu nhiên và interference trong thị trường hai phía

Một nền tảng cho thuê có **người thuê, chủ nhà, inventory và giá** cùng tác động lẫn nhau. Chọn user-level randomization hợp lý cho thay đổi UI cá nhân **không bảo đảm** luôn không có interference:

- Người treatment đặt nhiều hơn có thể **giảm tồn kho** còn lại cho người control.
- Chủ nhà nhìn thấy nhu cầu tăng có thể đổi giá, ảnh hưởng cả hai nhóm.
- Một tài khoản chia sẻ thông tin/thiết bị cho người khác có thể làm control gián tiếp tiếp xúc treatment.
- Một campaign nhắm vào nhóm treatment có thể làm thay đổi traffic hoặc cạnh tranh đấu giá của nhóm control.

Giả định đơn giản thường dùng là không có spillover: kết quả của người `i` chỉ phụ thuộc **nhóm gán của chính i** chứ không phụ thuộc nhóm của người khác. Khi điều đó sai, chênh lệch A/B người dùng có thể phản ánh **tác động trong một môi trường có pha trộn chính sách**, không đồng nhất tác động nếu triển khai 100%.

### 5.1. Khi nào cần đổi thiết kế?

```mermaid
flowchart TD
    A["Biến thể tác động ở cấp nào?"] --> B{"Có thể tác động đến người/đơn vị ở nhóm kia?"}
    B -->|Hầu như không, có cơ sở| C["Randomize user/account, gán ổn định"]
    B -->|Có hoặc chưa rõ| D["Xác định mạng tương tác / inventory dùng chung"]
    D --> E{"Có cụm đủ độc lập?"}
    E -->|Có| F["Cluster randomization và phân tích theo cụm"]
    E -->|Không| G["Thiết kế switchback, exposure mapping hoặc phương pháp riêng"]
    F --> H["Tính lại cỡ mẫu/power và giới hạn ngoại suy"]
    G --> H
```

Nếu **gán theo thành phố**, một thử nghiệm chỉ có **hai thành phố** là rất yếu để suy luận chắc chắn về tác động trên nhiều thị trường: không thể xem hàng trăm nghìn người trong hai thành phố như hàng trăm nghìn đơn vị gán độc lập. Cần đủ cụm, tính tương đồng và cách phân bố ngẫu nhiên có thể kiểm toán.

### 5.2. Cluster làm giảm lượng thông tin độc lập

Trong xấp xỉ đơn giản cho các cụm **cùng kích thước trung bình** `m` và intra-cluster correlation `\rho\geq0`:

\[
DE\approx1+(m-1)\rho.
\]

`DE` là **design effect**: một chỉ báo mức phương sai tăng so với thiết kế IID cùng số quan sát, trong những điều kiện xấp xỉ thích hợp.

Ví dụ `m=20` quan sát/cụm và `\rho=0{,}05`:

\[
DE\approx1+19\times0{,}05=\boxed{1{,}95}.
\]

Một cách trực giác, cỡ mẫu hiệu dụng có thể gần `n/1{,}95` trong công thức thiết kế tương ứng. Đây **không** phải phép tính power chuẩn cho mọi thí nghiệm phân cụm: kích thước cụm không đều, số cụm ít, phân tầng và phương pháp suy luận còn quan trọng.

## 6. Ba cách phân bổ phổ biến và điều cần giữ nguyên

### 6.1. Phân bổ ngẫu nhiên hoàn toàn 50:50

Nếu chọn **độc lập** treatment với xác suất 0,5 cho từng người đủ điều kiện, số người treatment trong `N` người có phân phối nhị thức `\operatorname{Binomial}(N,0{,}5)` theo thiết kế, **không bắt buộc đúng một nửa** trong mỗi đợt.

Một hàm hash ổn định cho mỗi `(experiment_id,user_id)` có thể làm nhãn **giữ nguyên khi người quay lại**. Cần dùng nguồn bucket nhất quán và lưu assignment theo phiên bản; hash phải được kiểm tra phân bố và không được dùng lại `salt`/namespace thiếu kiểm soát gây liên hệ giữa các thử nghiệm.

### 6.2. Phân bổ cố định số treatment

Trong **một cohort hữu hạn đã biết đầy đủ**, có thể chọn đúng `n_T` người treatment từ `N` người theo phân bổ đồng xác suất; số người được gán ở mỗi nhóm là **cố định**, không phải kết quả ngẫu nhiên của Bernoulli.

Nếu cohort liên tục phát sinh theo thời gian, không thể giả định biết trước tổng `N`. Có thể dùng **randomized blocks** nhỏ được định nghĩa từ trước, hoặc hash/Bernoulli với chênh lệch số lượng ngẫu nhiên. Các lựa chọn có phân phối tham chiếu và cách kiểm soát SRM khác nhau.

### 6.3. Phân tầng (*stratified/block randomization*)

Nếu nền chuyển đổi khác mạnh giữa thị trường HCM và HN, có thể **ngẫu nhiên hóa riêng trong mỗi thị trường**, với tỷ lệ phân bổ đã chốt, để giảm nguy cơ mất cân bằng cơ cấu.

Trong ví dụ chính ở phần sau, chúng ta có một **cohort cố định 1.200 người**:

- **HCM:** 800 người đủ điều kiện; chọn đều **400 treatment** và **400 control**.
- **HN:** 400 người đủ điều kiện; chọn đều **200 treatment** và **200 control**.

Thị trường là **khối phân bổ**, còn **mỗi người dùng** vẫn là đơn vị gán. Hai khối có thể ngẫu nhiên hóa độc lập. Việc giữ 50:50 mỗi khối **không biến hai thị trường thành hai cụm được gán**.

**Không hoán vị toàn bộ 1.200 người bỏ qua khối** nếu sau này thực hiện randomization inference cho một thiết kế có quota cố định theo thị trường. Không thể giả định mọi cách chọn 600 trong 1.200 là phương án có thể xảy ra trong thiết kế đã chốt.

## 7. Ví dụ chính: cohort 1.200 người đủ điều kiện

Đây là **bộ dữ liệu giả định duy nhất của ví dụ chính**, mỗi người được gán một lần vào A hoặc B. Cửa sổ chuyển đổi là **bảy ngày đủ quan sát sau mốc gán** của người đó.

### 7.1. Kết quả minh họa sau phân bổ theo thị trường

| Thị trường (khối) | Nhóm | Người được gán | Người có ≥1 booking hợp lệ trong 7 ngày | Tỷ lệ chuyển đổi |
|---|---|---:|---:|---:|
| HCM | Control | 400 | 80 | **20%** |
| HCM | Treatment | 400 | 100 | **25%** |
| HN | Control | 200 | 20 | **10%** |
| HN | Treatment | 200 | 30 | **15%** |
| **Tổng** | **Control** | **600** | **100** | **16,67%** |
| **Tổng** | **Treatment** | **600** | **130** | **21,67%** |

Tổng số người được gán `600+600=1200`, tổng số người chuyển đổi `100+130=230`. Một người có thể tạo nhiều booking nhưng chỉ được đếm **một lần** ở tử số conversion theo người.

Đây là **số đếm được đặt giả định sau thiết kế**, không phải dữ liệu quan sát thật hoặc bằng chứng nhân quả về tính năng.

### 7.2. Chênh lệch quan sát

Tỷ lệ control:

\[
\hat p_C=\frac{80+20}{400+200}
=\frac{100}{600}
\approx0{,}1667=16{,}67\%.
\]

Tỷ lệ treatment:

\[
\hat p_T=\frac{100+30}{400+200}
=\frac{130}{600}
\approx0{,}2167=21{,}67\%.
\]

Chênh lệch trên thang **tỷ lệ tuyệt đối**:

\[
\widehat\Delta
=\hat p_T-\hat p_C
=\frac{30}{600}
=\boxed{0{,}05
=+5\ \text{điểm phần trăm}}.
\]

Mức tăng **tương đối** so với control:

\[
\frac{\hat p_T-\hat p_C}{\hat p_C}
=\frac{0{,}05}{100/600}
=0{,}30=\boxed{+30\%}.
\]

**Không gọi +5 điểm phần trăm là “tăng 5%”.** Một kết quả có thể được diễn đạt là **+5 điểm phần trăm tuyệt đối** hoặc **+30% tương đối**; đây là hai thang đo khác nhau.

### 7.3. Kiểm tra theo từng tầng

| Khối | Treatment | Control | Chênh lệch tuyệt đối |
|---|---:|---:|---:|
| HCM | 100/400 = 25% | 80/400 = 20% | **+5 điểm phần trăm** |
| HN | 30/200 = 15% | 20/200 = 10% | **+5 điểm phần trăm** |

Vì hai nhóm được chia 50:50 **ngay trong mỗi khối**, phân bố thị trường trong hai nhóm cùng là HCM `400/600=2/3` và HN `200/600=1/3`. Do đó chênh lệch gộp trùng chênh lệch chuẩn hóa theo phân bố cohort:

\[
\widehat\Delta_{\text{strat}}
=\frac23(0{,}25-0{,}20)
+\frac13(0{,}15-0{,}10)
=\boxed{0{,}05}.
\]

Trong dữ liệu thật, hai tầng có thể có hiệu ứng khác nhau; khi đó **trọng số quần thể mục tiêu** và cách phân tích phân tầng phải được xác định trước. Đừng chọn trọng số sau khi thấy khối nào có kết quả tốt hơn.

### 7.4. Bất định vẫn quan trọng dù phân bổ đúng

Nếu muốn minh họa khoảng tin cậy cho hiệu số, dưới giả định outcome nhị phân độc lập giữa người dùng, lấy tỷ lệ trong từng nhóm/khối và dùng **Wald approximation cho ước lượng phân tầng**:

\[
\widehat{\operatorname{Var}}(\widehat\Delta_{\text{strat}})
=\sum_{s\in\{HCM,HN\}}w_s^2
\left[
\frac{\hat p_{T,s}(1-\hat p_{T,s})}{n_{T,s}}
+
\frac{\hat p_{C,s}(1-\hat p_{C,s})}{n_{C,s}}
\right].
\]

Với `w_{HCM}=2/3` và `w_{HN}=1/3`:

\[
\begin{aligned}
\widehat{SE}
&=\sqrt{
\left(\frac23\right)^2
\left(\frac{0{,}25(0{,}75)}{400}
+\frac{0{,}20(0{,}80)}{400}\right)
+
\left(\frac13\right)^2
\left(\frac{0{,}15(0{,}85)}{200}
+\frac{0{,}10(0{,}90)}{200}\right)
}\\
&\approx\boxed{0{,}0225}.
\end{aligned}
\]

Khoảng Wald hai phía 95% minh họa:

\[
\widehat\Delta_{\text{strat}}\pm1{,}96\widehat{SE}
\approx0{,}05\pm0{,}0441
\approx\boxed{[0{,}0059;\ 0{,}0941]}.
\]

Tức khoảng **+0,59 đến +9,41 điểm phần trăm**. Đây chỉ là **xấp xỉ mô hình**, không phải kết luận của một thử nghiệm thật hoặc bảo đảm coverage cho mọi thiết kế/cỡ mẫu. Với thử nghiệm phân tầng, cụm, tỷ lệ nhỏ hoặc yêu cầu nghiêm ngặt, hãy chọn phương pháp suy luận phù hợp với **cơ chế gán và estimand**, thay vì máy móc dùng Wald.

Giả sử **mức tăng tối thiểu đáng cân nhắc triển khai** được định trước là **+3 điểm phần trăm**. Khoảng trên loại trừ 0 theo xấp xỉ đã nêu, nhưng **còn chứa các hiệu ứng dương nhỏ hơn +3 điểm phần trăm**. Vì vậy không được đồng nhất “có bằng chứng khác 0” với “đã chắc chắn vượt ngưỡng kinh tế”.

**Mục tiêu bài này là thiết kế treatment/control/eligibility/randomization**, không khẳng định tính năng thực tế đạt significance; phần công thức chỉ cho thấy vì sao thiết kế đúng phải đi cùng phân tích đúng.

## 8. ITT: đo tác động của việc được gán

### 8.1. Estimand theo nhóm gán

Gọi `Z_i=1` nếu người dùng đủ điều kiện `i` được **gán** treatment, `Z_i=0` nếu gán control. Với `Y_i(z)` là biến chuyển đổi của người dùng trong bảy ngày nếu được gán `z`, tác động trung bình của **chính sách gán** trong quần thể đủ điều kiện có dạng:

\[
\Delta_{ITT}
=E[Y_i(1)-Y_i(0)\mid E_i=1],
\]

trong đó `E_i=1` được xác định từ thông tin **trước treatment** theo hợp đồng eligibility.

Khi quá trình gán thực sự ngẫu nhiên theo thiết kế, outcome đầy đủ và các giả định (consistency, không interference chưa xử lý...) phù hợp, so sánh hai nhóm **theo assignment ban đầu** có thể nhận diện tác động của việc **được gán** treatment, còn gọi là **intention-to-treat (ITT)**.

### 8.2. ITT khác “effect among exposed”

Giả sử một số người được gán treatment nhưng ứng dụng mất kết nối và **không hiện khung**. Trong ITT, người đó vẫn thuộc **treatment**: chính sách triển khai thực tế bao gồm cả xác suất không được nhận tính năng như đã định.

Nếu chỉ giữ những người **thật sự thấy khung**, ta đã chọn mẫu dựa trên một sự kiện **sau assignment**. Việc thấy khung có thể liên quan thiết bị, tốc độ mạng, động lực mua, thời gian hoạt động hoặc lỗi logging; các yếu tố này cũng có thể liên quan conversion. So nhóm “exposed treatment” với “exposed control” không còn là so sánh ngẫu nhiên tương đương.

**Per-protocol**, **treatment-on-treated** hoặc **complier average causal effect** có thể là các mục tiêu riêng, nhưng cần thiết kế/giả định riêng (ví dụ công cụ biến `assignment` trong một số bối cảnh), **không** được lấy bằng cách đơn giản lọc các dòng treatment đã load.

### 8.3. Trường hợp chưa đủ bảy ngày theo dõi

Giả sử dashboard được chốt ngày `D`. Một người mới được gán vào ngày `D-2` **chưa có đủ bảy ngày** để đánh giá outcome theo cùng quy tắc.

Phương pháp đơn giản khi báo **cohort đã trưởng thành** (*matured cohort*) là **định trước** ngày cutoff và chỉ xét assignment có `assigned_at\leq D-7\text{ ngày}`, áp dụng **giống nhau cho hai nhóm**, dựa vào **thời gian gán** chứ không dựa outcome.

Không được coi “chưa ghi nhận booking trong hai ngày” là chuyển đổi thất bại của cả bảy ngày. Cũng không được loại những người đã đủ cửa sổ chỉ vì treatment gây lỗi telemetry; đó là **missing outcome cần kiểm tra riêng**.

## 9. Sơ đồ trách nhiệm: một thí nghiệm có bốn cấp độ đơn vị

```text
LEVEL 1 — ELIGIBILITY (trước tác động)
  user_id + thuộc tính nền tại thời điểm vào bước xác nhận
  → eligible_flag, reason_code, eligible_at

LEVEL 2 — ASSIGNMENT (một lần theo user)
  experiment_id + user_id → control / treatment
  → assigned_at, arm, randomization_version, stratum

LEVEL 3 — EXPOSURE & EVENTS (có thể nhiều dòng)
  screen_view, panel_render, tap, booking_event, errors
  → ghi theo user_id + event_id + thời điểm

LEVEL 4 — ANALYSIS (một dòng/user cho primary metric)
  đủ 7 ngày theo dõi?
  converted_7d = 1 nếu >=1 booking hợp lệ, ngược lại = 0
  → tổng hợp theo arm/stratum và phân tích ITT
```

Một bảng event có **nhiều dòng/người** không phải bảng phân tích đã đúng grain. Cần tạo bảng **một dòng/user được gán** bằng cách kết hợp assignment với outcome theo **left join**, giữ cả người **không có booking event**.

Tuy nhiên, **không có event** chỉ tương đương `converted=0` khi hệ thống quan sát đủ bảy ngày và logging outcome đáng tin. Nếu telemetry bị lỗi hoặc user mất liên kết danh tính, hãy đánh dấu trạng thái dữ liệu thiếu để phân tích độ nhạy, không tự động thay bằng zero.

## 10. Phân bổ ổn định trong sản phẩm đang chạy

### 10.1. Gán một lần, giữ nguyên khi quay lại

Người dùng U001 đến bước xác nhận lúc 10:00 và được gán treatment. Lúc 15:00 họ mở cùng tài khoản từ một thiết bị khác. **Họ vẫn phải nhận treatment.**

Nếu mỗi lần mở màn hình lại gọi random mới, một người có thể thấy cả hai phiên bản; hành vi từ phiên trước ảnh hưởng phiên sau và phá định nghĩa treatment theo người.

Các nguyên tắc vận hành:

- Khóa assignment theo **`experiment_id` và `user_id` ổn định** (kèm phiên bản/namespace có chính sách rõ).
- Ưu tiên **read-existing-assignment** trước khi tạo assignment mới.
- Một tài khoản đã gán nhóm **không đổi nhóm** chỉ vì rollout/ramp thay đổi.
- Theo dõi **`assigned_at`, `eligibility_at`, `experiment_version` và `stratum` tại mốc gán**.
- Tránh dùng `hash(user_id)` tích hợp Python, vì giá trị hash trong runtime có thể khác giữa các tiến trình; dùng hàm băm ổn định hoặc dịch vụ gán được quản trị.
- Không dùng mã ID thô trong dữ liệu công khai; hash ID trong ví dụ không đồng nghĩa mã hóa/bảo vệ dữ liệu cá nhân đầy đủ.

### 10.2. Hash 50:50 không bảo đảm đúng quota

Mẫu Python dưới đây minh họa **stable bucketing** cho một thử nghiệm 50:50 **không cố định số lượng**:

```python
import hashlib

def stable_arm(
    user_id: str,
    experiment_id: str,
    namespace: str,
) -> str:
    # namespace: cấu hình được quản lý ngoài mã phân tích.
    # Mỗi (experiment_id, user_id) phải ổn định theo thời gian.
    payload = (
        f"{namespace}:{experiment_id}:{user_id}"
    ).encode("utf-8")

    digest = hashlib.sha256(payload).digest()
    bucket = int.from_bytes(digest[:8], "big") / 2**64
    return "treatment" if bucket < 0.5 else "control"

arm_a = stable_arm("U001", "checkout-summary-v1", "demo")
arm_b = stable_arm("U001", "checkout-summary-v1", "demo")
assert arm_a == arm_b
print("Assignment ổn định:", arm_a)
```

**Đây là minh họa thuật toán**, không phải đặc tả đầy đủ của hệ thống feature flag sản xuất. Cần quản lý phân bổ, namespace, xung đột giữa thí nghiệm, định danh thay đổi khi đăng nhập, phiên bản hash và quá trình rollout. Hash 50:50 **không tạo chính xác 400/400 hoặc 200/200** trong từng thị trường: nếu thiết kế đòi quota chính xác như mục 7, phải dùng một **cơ chế quota/block randomization khác**.

### 10.3. Khi định danh không ổn định

Một người dùng chưa đăng nhập có cookie tạm, sau đó đăng nhập và nhận `user_id` mới, có thể bị gán hai nhãn nếu không có quy tắc hợp nhất. Cần chốt **đơn vị thực** và chiến lược định danh **trước thí nghiệm**; nếu không thể nhận diện user ổn định, có thể phải giới hạn eligibility hoặc thiết kế theo phiên/thiết bị với estimand và rủi ro contamination tương ứng.

Đừng tự dùng dữ liệu nhạy cảm để “ghép định danh tốt hơn”; mọi giải pháp identity phải tuân thủ chính sách quyền riêng tư và bảo mật của sản phẩm.

## 11. Python: tạo cohort phân tầng đúng quota và tính KPI

Ví dụ này mô phỏng **phân bổ offline trong một cohort hữu hạn đã biết trước**, khác với hash stream ở mục 10. Mục tiêu là tạo chính xác 400/400 trong HCM, 200/200 trong HN, theo seed tái lập được.

### 11.1. Randomize người dùng trong từng thị trường

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)

def assign_fixed_half(market: str, n_users: int) -> pd.DataFrame:
    """Một cohort cố định n chẵn, chọn đúng n/2 treatment."""
    if n_users <= 0 or n_users % 2 != 0:
        raise ValueError("n_users phải là số chẵn dương")

    user_ids = [
        f"{market}-{i:04d}"
        for i in range(1, n_users + 1)
    ]

    labels = np.array(["control"] * n_users, dtype=object)
    selected_positions = rng.choice(
        n_users, size=n_users // 2, replace=False
    )
    labels[selected_positions] = "treatment"

    return pd.DataFrame({
        "user_id": user_ids,
        "market": market,
        "arm": labels,
    })

cohort = pd.concat(
    [
        assign_fixed_half("HCM", 800),
        assign_fixed_half("HN", 400),
    ],
    ignore_index=True,
)

assert cohort["user_id"].is_unique
assert len(cohort) == 1200

quota = pd.crosstab(cohort["market"], cohort["arm"])
assert quota.loc["HCM", "control"] == 400
assert quota.loc["HCM", "treatment"] == 400
assert quota.loc["HN", "control"] == 200
assert quota.loc["HN", "treatment"] == 200

print("Quota gán đúng thiết kế:")
print(quota)
```

**Đọc đúng ví dụ:** Seed giúp tái tạo phân bổ **trong mô phỏng**, không chứng minh kết quả của thử nghiệm thật đáng tin. Không gán lại người đã có assignment khi seed hoặc phiên bản phần mềm thay đổi. Quota **chính xác** thích hợp với cohort hữu hạn/batch được xác định trước; không tự suy toàn bộ stream người dùng mới trong sản phẩm sẽ được cân chính xác theo cách này.

### 11.2. Tổng hợp kết quả giả định, tách riêng khỏi thuật toán randomize

Bảng dưới đây **được dựng theo số đếm mục 7** để người học luyện tính KPI. Đây không phải kết quả thực sự được sinh từ một mô hình potential outcomes trên 1.200 người của đoạn code ở mục 11.1.

```python
import math
import numpy as np
import pandas as pd

results = pd.DataFrame({
    "market": ["HCM", "HCM", "HN", "HN"],
    "arm": ["control", "treatment", "control", "treatment"],
    "assigned_users": [400, 400, 200, 200],
    "converted_users": [80, 100, 20, 30],
})

assert results["assigned_users"].sum() == 1200
assert results["converted_users"].sum() == 230
assert (
    results["converted_users"] <= results["assigned_users"]
).all()

results["conversion_rate"] = (
    results["converted_users"] / results["assigned_users"]
)

overall = results.groupby("arm")[
    ["assigned_users", "converted_users"]
].sum()
overall["conversion_rate"] = (
    overall["converted_users"] / overall["assigned_users"]
)

rate_c = float(overall.loc["control", "conversion_rate"])
rate_t = float(overall.loc["treatment", "conversion_rate"])
absolute_lift = rate_t - rate_c
relative_lift = absolute_lift / rate_c

assert math.isclose(rate_c, 100 / 600)
assert math.isclose(rate_t, 130 / 600)
assert math.isclose(absolute_lift, 0.05)
assert math.isclose(relative_lift, 0.30)

# Cùng trọng số thị trường cho hai nhóm.
weights = (
    results.groupby("market")["assigned_users"].sum()
    / results["assigned_users"].sum()
)
rate_pivot = results.pivot(
    index="market", columns="arm", values="conversion_rate"
)
deltas = rate_pivot["treatment"] - rate_pivot["control"]
strat_lift = float((weights * deltas).sum())

assert math.isclose(strat_lift, 0.05)

# Xấp xỉ Wald phân tầng, chỉ trong ví dụ độc lập theo user.
n_pivot = results.pivot(
    index="market", columns="arm", values="assigned_users"
)
var_by_market = (
    rate_pivot["treatment"] * (1 - rate_pivot["treatment"])
    / n_pivot["treatment"]
    +
    rate_pivot["control"] * (1 - rate_pivot["control"])
    / n_pivot["control"]
)
se_strat = math.sqrt(float((weights**2 * var_by_market).sum()))
ci_strat_wald = (
    strat_lift - 1.96 * se_strat,
    strat_lift + 1.96 * se_strat,
)

assert math.isclose(se_strat, 0.022515, abs_tol=0.0001)
assert math.isclose(ci_strat_wald[0], 0.00587, abs_tol=0.001)
assert math.isclose(ci_strat_wald[1], 0.09413, abs_tol=0.001)

print(results)
print(overall)
print("Absolute lift:", absolute_lift)   # +5 percentage points
print("Relative lift:", relative_lift)   # +30%
print("Stratified Wald SE (illustrative):", se_strat)
print("Stratified Wald 95% CI:", ci_strat_wald)
```

### 11.3. Đừng kiểm định kết quả trước khi kiểm định dữ liệu

Các `assert` ở đây chỉ xác minh **số học và quota của bộ dữ liệu dựng**. Với dữ liệu production cần thêm: assignment một lần theo user, kiểm tra phiên bản tính năng, xung đột thí nghiệm, trạng thái đủ 7 ngày, dữ liệu chuyển đổi đến muộn, event duplicate, tỷ lệ mất log và tình trạng nhiễm chéo.

**Không chạy tự động thí nghiệm lại** cho đến khi có p-value thuận lợi. Quy tắc thời điểm xem, số lần xem, dừng sớm và phương pháp suy luận tuần tự cần được xác định theo kế hoạch.

## 12. R: kiểm tra phân bổ và tính conversion theo cohort

R cơ bản có đủ hàm `sample.int()`, `table()` và `aggregate()` cho ví dụ. Hai phần dưới là **phân bổ giả lập** và **bảng kết quả giả định**, không phải dữ liệu từ cùng một lần chạy A/B thật.

```r
set.seed(2026)

assign_fixed_half <- function(market, n_users) {
  stopifnot(
    length(n_users) == 1,
    n_users > 0,
    n_users %% 2 == 0
  )

  user_ids <- sprintf("%s-%04d", market, seq_len(n_users))
  treatment_positions <- sample.int(
    n_users, size = n_users / 2, replace = FALSE
  )

  arm <- rep("control", n_users)
  arm[treatment_positions] <- "treatment"

  data.frame(
    user_id = user_ids,
    market = market,
    arm = arm,
    stringsAsFactors = FALSE
  )
}

cohort <- rbind(
  assign_fixed_half("HCM", 800),
  assign_fixed_half("HN", 400)
)

quota <- table(cohort$market, cohort$arm)
stopifnot(
  nrow(cohort) == 1200,
  !anyDuplicated(cohort$user_id),
  quota["HCM", "control"] == 400,
  quota["HCM", "treatment"] == 400,
  quota["HN", "control"] == 200,
  quota["HN", "treatment"] == 200
)

print(quota)

# Một bảng outcome tổng hợp được giả định riêng.
results <- data.frame(
  market = c("HCM", "HCM", "HN", "HN"),
  arm = c("control", "treatment", "control", "treatment"),
  assigned_users = c(400, 400, 200, 200),
  converted_users = c(80, 100, 20, 30)
)
results$rate <- results$converted_users / results$assigned_users

overall <- aggregate(
  cbind(assigned_users, converted_users) ~ arm,
  data = results, FUN = sum
)
overall$rate <- overall$converted_users / overall$assigned_users

rate_c <- overall$rate[overall$arm == "control"]
rate_t <- overall$rate[overall$arm == "treatment"]

absolute_lift <- rate_t - rate_c
relative_lift <- absolute_lift / rate_c

by_market <- split(results, results$market)
weights <- vapply(
  by_market,
  function(s) sum(s$assigned_users) / sum(results$assigned_users),
  numeric(1)
)
deltas <- vapply(
  by_market,
  function(s) {
    s$rate[s$arm == "treatment"] -
      s$rate[s$arm == "control"]
  },
  numeric(1)
)
strat_lift <- sum(weights * deltas)

stratum_var <- vapply(
  by_market,
  function(s) {
    t <- s[s$arm == "treatment", ]
    c <- s[s$arm == "control", ]
    t$rate * (1 - t$rate) / t$assigned_users +
      c$rate * (1 - c$rate) / c$assigned_users
  },
  numeric(1)
)
se_strat <- sqrt(sum(weights^2 * stratum_var))
ci_strat <- strat_lift + c(-1, 1) * 1.96 * se_strat

stopifnot(
  isTRUE(all.equal(as.numeric(rate_c), 100 / 600)),
  isTRUE(all.equal(as.numeric(rate_t), 130 / 600)),
  isTRUE(all.equal(as.numeric(absolute_lift), 0.05)),
  isTRUE(all.equal(as.numeric(relative_lift), 0.30)),
  isTRUE(all.equal(as.numeric(strat_lift), 0.05)),
  abs(se_strat - 0.022515) < 0.0001
)

print(results)
print(overall)
print(c(
  absolute_lift = absolute_lift,
  relative_lift = relative_lift,
  stratified_se = se_strat,
  ci_low = ci_strat[1],
  ci_high = ci_strat[2]
))
```

**Ghi chú:** Seed trong R và Python không bảo đảm tạo **cùng các user được gán** vì bộ sinh số ngẫu nhiên và cách chọn khác nhau; **quota và công thức phân tích** mới là những đối tượng cần đối chiếu. Không dùng `prop.test()` mặc định rồi cho rằng đó là cùng một CI với **Wald phân tầng** ở đây: phương pháp và cách phản ánh tầng có thể khác.

## 13. SRM, A/A test và kiểm tra chất lượng phân bổ

**Sample ratio mismatch (SRM)** là sự lệch đáng ngờ giữa số đơn vị quan sát được ở các nhóm với **tỷ lệ được thiết kế**. Nó thường là tín hiệu lỗi triển khai, logging hoặc eligibility, **không phải** bằng chứng treatment có hoặc không có tác dụng.

### 13.1. Cần phân biệt cách randomize khi kiểm tra SRM

| Thiết kế | Số treatment kỳ vọng | Cách kiểm tra |
|---|---|---|
| **Bernoulli 50:50** theo từng user | Gần 50%, có dao động nhị thức | Kiểm tra số assigned theo nhóm và tầng liên quan; có thể dùng `binomtest` theo mô hình gán được dùng. |
| **Quota cố định 400/400 HCM, 200/200 HN** | Chính xác theo từng khối | Kiểm tra **bất biến quota ở assignment**. Kiểm định binomial ngẫu nhiên cho quota đã cố định **không phải** phương pháp kiểm tra thiết kế đó. |
| **Phân bổ 90:10** | Gần hoặc đúng 90:10 tùy cơ chế | So với **0,9/0,1**, không so máy móc 50:50. |
| **Cluster/blocked randomization** | Số cụm và quota theo khối | Đối soát **cụm được gán và strata**; không dùng số người/event như đơn vị randomization. |

Ví dụ **riêng** về kiểm tra SRM dưới một thiết kế Bernoulli 50:50 với `n=1000` người được gán và `x=550` treatment:

```python
from scipy.stats import binomtest

n_assigned = 1000
n_treatment = 550
result = binomtest(
    k=n_treatment,
    n=n_assigned,
    p=0.5,
    alternative="two-sided",
)

print("SRM check p-value (Bernoulli design):", result.pvalue)
```

Đây chỉ là **bài kiểm tra chất lượng dưới mô hình Bernoulli đã nêu**, không dùng chung với ví dụ quota cố định ở mục 7. Chọn ngưỡng cảnh báo SRM và quy trình điều tra **trước khi đọc hiệu ứng**; một p-value lớn không bảo đảm không có lỗi phân bổ, còn một p-value nhỏ cần điều tra chứ không phải tự sửa bằng cách loại người.

### 13.2. A/A và đối soát pipeline

Trong một A/A test, cả nhóm A và nhóm B **nhìn cùng một trải nghiệm**, nhưng hệ thống vẫn phân bổ, logging và tổng hợp như thí nghiệm thật. Một quy trình kiểm tra trước A/B cần:

1. Xác minh assignment được tạo **chỉ sau eligibility**, đúng version và đúng đơn vị.
2. Xác minh **stickiness**: cùng `user_id` không tự đổi arm qua phiên/thiết bị.
3. Đối soát **số eligible → assigned → exposed → outcome available** theo từng nhóm, phiên bản app, thị trường và mốc thời gian.
4. Kiểm tra **SRM** bằng quy tắc thích hợp với **cơ chế ngẫu nhiên hóa thực**.
5. Kiểm tra tỷ lệ missing, logging delay, crash, duplicate và guardrails.
6. Kiểm tra tính nhất quán của **cách tính KPI**, grain, cửa sổ bảy ngày và mẫu số.
7. Kiểm tra **covariate nền trước gán** để tìm bất thường lớn, nhưng không đòi hai nhóm có mọi biến nền bằng nhau tuyệt đối trong một mẫu ngẫu nhiên hữu hạn.

A/A không phải phép chứng minh hoàn hảo. Nó có thể không phát hiện lỗi chỉ phát sinh khi treatment thực sự hiển thị (ví dụ UI mới khiến tracking bị rơi). Cần theo dõi chất lượng dữ liệu **trong suốt** A/B test.

## 14. Những lỗi thiết kế và phân tích thường gặp

| Lỗi | Vì sao nguy hiểm? | Cách xử lý |
|---|---|---|
| “Treatment” có nhiều thay đổi không tài liệu hóa | Không biết phần nào tạo khác biệt; khả năng lặp lại thấp. | Đóng băng treatment package và mô tả phiên bản. |
| Control có giá/ưu đãi khác | Tạo chênh lệch ngoài thay đổi cần kiểm tra. | Cố gắng giữ điều kiện khác tương đương. |
| Randomize mỗi lần mở màn hình | Một người chuyển giữa A/B, carryover, contamination. | Gán theo đơn vị đã chọn và lưu assignment cố định. |
| Dùng `session_id` thay `user_id` khi hiệu ứng kéo dài | Cùng người nhận nhiều nhóm và đóng góp nhiều quan sát. | Chọn unit phù hợp tính năng và hành vi. |
| Exclude người không click treatment | Chọn theo biến hậu can thiệp, mất tính so sánh ngẫu nhiên. | Primary analysis theo ITT; exposure analysis riêng với giả định. |
| Lọc chỉ người đã chuyển đổi | Đổi mẫu số theo outcome; không còn đo conversion. | Giữ đủ tất cả eligible assigned. |
| Chỉ tính người đủ tracking | Missingness có thể phụ thuộc arm/outcome. | Đánh giá dữ liệu thiếu, sửa logging và phân tích độ nhạy. |
| Người treatment không có đủ 7 ngày được xem là 0 | Sai lệch thời gian theo dõi và đánh giá thấp conversion. | Chốt matured cohort cùng quy tắc cho hai nhóm. |
| Mỗi booking là một “mẫu độc lập” trong thử nghiệm user-level | SE quá nhỏ; người có nhiều booking bị nặng trọng số. | Tổng hợp outcome ở grain user hoặc mô hình phụ thuộc phù hợp. |
| Cho rằng 600/600 toàn mẫu là đủ, nhưng strata lệch | Cơ cấu người dùng có thể khác nếu không phân tầng hoặc quan sát/logging lệch. | Kiểm tra cân bằng theo thiết kế, strata và assignment thực. |
| Kiểm định SRM bằng binomial khi quota cố định | Sai mô hình ngẫu nhiên và kỳ vọng phương sai. | Kiểm tra bất biến quota, log assignment và mất dữ liệu. |
| Randomize user khi supply chia sẻ giữa hai nhóm | Spillover làm hiệu ứng pha trộn khó ngoại suy sang rollout toàn bộ. | Xem cluster/switchback và giả định interference. |
| Chỉ có hai cụm nhưng phân tích hàng nghìn người như IID | Power ảo, SE quá nhỏ. | Tăng số cụm hoặc đổi thiết kế/phương pháp. |
| Ước lượng “hiệu ứng đã thấy UI” từ subset exposed | Exposure bị treatment và hành vi nền ảnh hưởng. | Phân biệt ITT và estimand khác, dùng phương pháp phù hợp. |
| Nhiều metric/phân khúc rồi chọn kết quả tốt nhất | Tăng false positives/selection bias. | Chốt primary metric, báo exploratory và kiểm soát multiplicity. |
| Dừng ngay khi p-value < 0,05 | Sequential peeking làm sai mức lỗi nếu vẫn dùng kiểm định cố định. | Fixed horizon hoặc thiết kế sequential từ trước. |
| Dùng thông tin tương lai làm eligibility | Leakage hoặc điều kiện hóa theo outcome sau gán. | Gate theo dữ liệu đã có **trước** treatment. |
| Không đánh giá guardrails | Uplift conversion nhưng tăng hủy, lỗi hoặc chi phí. | Ra quyết định theo lợi ích ròng và guardrails đã chốt. |

## 15. Lập kế hoạch cỡ mẫu và thời gian thử nghiệm

Một thiết kế tốt phải tính trước **lượng thông tin cần để ra quyết định**, không quyết định `n` bằng “chạy một tuần xem sao”.

Thông tin cần để ước lượng cỡ mẫu/power:

- **Baseline conversion** theo quần thể eligible, có thể khác theo thị trường.
- **MDE hoặc hiệu ứng tối thiểu có giá trị kinh doanh**: ví dụ +3 điểm phần trăm, định nghĩa trên thang **tuyệt đối**.
- **Mức ý nghĩa `\alpha`**, power mong muốn, giả thuyết một/hai phía và phương pháp phân tích.
- **Phân bổ traffic** (50:50, 90:10, nhiều arm) và khả năng giữ đồng thời hai nhóm.
- **Strata/cluster**: tỷ trọng thị trường, số cụm, tương quan nội cụm, spillover và design effect nếu cần.
- **Eligibility volume** thực: lượng người vào bước xác nhận đủ điều kiện, không phải tổng session của ứng dụng.
- **Cửa sổ conversion** bảy ngày, tỷ lệ logging đủ, độ trễ dữ liệu và mùa vụ (ngày thường/cuối tuần).
- **Guardrail và safety policy**: tỷ lệ lỗi/hủy, latency, mức phơi nhiễm khi ramp.

### 15.1. Vì sao không lấy số event làm n?

Nếu 1.200 người eligible tạo 6.000 `screen_view`, số người ngẫu nhiên hóa vẫn là **1.200**. Đổi `n` thành 6.000 sẽ đánh giá quá cao lượng thông tin độc lập và có thể làm thời gian thử nghiệm có vẻ ngắn giả tạo.

Nếu triển khai theo cụm, cỡ mẫu được quyết định nhiều bởi **số cụm độc lập**, không chỉ tổng người. Nếu có nhiều stratum, kế hoạch có thể tối ưu phân bổ để vừa bảo vệ power tổng, vừa có đủ thông tin cho các nhóm quan trọng — nhưng không hứa hẹn mọi phân khúc sẽ có kết quả chính xác như nhau.

### 15.2. Ramp và dừng vì an toàn không giống dừng vì significance

Bắt đầu thử nghiệm ở mức traffic thấp để kiểm tra crash, latency, lỗi thanh toán là **quy trình an toàn sản phẩm** hợp lý. Nhưng nếu thay đổi tỷ lệ traffic, cửa sổ, phiên bản và quy tắc ngừng theo kết quả, phân tích cuối phải phản ánh **quá trình thử nghiệm thực tế**.

- Có thể dừng vì **guardrail nghiêm trọng** theo tiêu chí đã được phê duyệt.
- Không xem dashboard liên tục rồi tự tuyên bố thắng lần đầu `p<0,05` nếu đang dùng kiểm định fixed-horizon thông thường.
- Nếu chủ đích phân tích nhiều đợt, hãy dùng **thiết kế sequential** có kiểm soát lỗi phù hợp và đã xác định từ trước.
- Báo rõ những lần thay đổi ramp, kết quả đo, eligibility và treatment version; không gộp âm thầm các cohort theo luật gán khác nhau.

## 16. Checklist nghiệm thu thiết kế trước khi mở A/B test

### 16.1. Experiment contract tối thiểu

| Trường cần ghi | Giá trị minh họa |
|---|---|
| `experiment_id` | `checkout-summary-v1` |
| **Mục tiêu** | Tăng tỷ lệ người đủ điều kiện có ≥1 booking trong 7 ngày mà không xấu guardrails. |
| **Treatment** | Luồng xác nhận hiện hành **cộng khung tóm tắt phí/điều khoản hủy**. |
| **Control** | Luồng hiện hành, không có khung mới. |
| **Eligibility** | User thực, identity ổn định, app hỗ trợ, HCM/HN, vào bước xác nhận hợp lệ **trước hiển thị**, không xung đột thí nghiệm. |
| **Randomization unit** | `user_id`, sticky qua phiên và thiết bị. |
| **Strata** | `market_at_assignment` ∈ {HCM, HN}. |
| **Allocation** | Ví dụ cohort batch 50:50 **cố định trong từng stratum**; không nhầm với hash 50:50 streaming. |
| **Primary metric** | `converted_7d` = 1 nếu có ≥1 booking hợp lệ trong 7 ngày sau assignment. |
| **Denominator** | Tất cả người eligible đã được gán, trong cohort có đủ 7 ngày quan sát theo cutoff định trước. |
| **Estimand** | ITT theo assignment đối với eligible cohort/quần thể đã định. |
| **Guardrails** | Tỷ lệ hủy, yêu cầu hỗ trợ, lỗi thanh toán, độ trễ, tác động nguồn cung. |
| **MDE kinh doanh** | Ví dụ **+3 điểm phần trăm** tuyệt đối, giả định cho bài học. |
| **Kế hoạch phân tích** | Phân tích phân tầng theo thiết kế, CI/kiểm định phù hợp, kiểm tra multiplicity và các độ nhạy. |
| **Dừng và thay đổi** | Cửa sổ, kế hoạch xem kết quả, quy tắc safety stop, rollback, kiểm soát phiên bản. |
| **Logging** | Eligibility, assignment, stratum, exposure, outcome, missingness, event timestamps và version. |

### 16.2. Cửa kiểm soát chất lượng (*go/no-go*) trước và sau triển khai

**Trước khi mở traffic:**

- Có câu hỏi kinh doanh, primary metric và guardrail được chốt.
- Treatment/control **được mô tả đủ để tái lập**.
- Eligibility **không dùng thông tin sau treatment**.
- Unit randomization được chọn theo cơ chế can thiệp và nguy cơ spillover.
- Assignment lưu ổn định, phân tầng/quota đúng, có cơ chế xử lý cross-device.
- Dữ liệu đo đủ để dựng bảng **một dòng/đơn vị đã gán**.
- Kế hoạch cỡ mẫu, thời gian, cửa sổ maturity và phương pháp suy luận hợp lý.
- Pipeline đã được đối soát bằng QA/A/A hoặc test instrumentation phù hợp.

**Khi theo dõi thử nghiệm:**

- Đối soát eligible/assigned/exposed/converted theo ngày, arm, stratum.
- Điều tra SRM theo **thiết kế gán**, không chỉ xem tổng 50:50.
- Theo dõi missingness, lỗi render, crash, thay đổi phiên bản và guardrail.
- Không loại user hậu can thiệp để làm metric đẹp hơn.
- Giữ audit trail của mọi thay đổi về feature flag, phân bổ và dữ liệu.

**Khi công bố kết quả:**

- Báo tử số/mẫu số/đơn vị của mỗi nhóm; số người bị loại trước gán và lý do.
- Báo uplift tuyệt đối/tương đối, bất định, hiệu ứng theo strata đã chốt.
- Giải thích rõ ITT hay estimand khác; không gán nhãn “tác động đã nhận treatment” cho chênh lệch theo assignment.
- Ghi nhận bias tiềm năng do interference, thiếu dữ liệu, noncompliance hoặc logging.
- So kết quả với **ngưỡng kinh doanh và guardrails**, không chỉ “p dưới 0,05”.

## 17. Mẫu báo cáo A/B dựa trên ví dụ minh họa

> “Thử nghiệm giả định so **control là luồng xác nhận hiện tại** với **treatment là luồng có thêm khung tóm tắt phí và điều khoản hủy**. Eligibility được xác định **trước phân bổ**, tại lần đầu người dùng đủ điều kiện vào bước xác nhận; đơn vị ngẫu nhiên hóa là **user_id**. Cohort 1.200 người được gán cố định 50:50 **trong mỗi thị trường HCM/HN**, tạo 600 control và 600 treatment. Trong cửa sổ chuyển đổi bảy ngày, control có **100/600 = 16,67%** người chuyển đổi; treatment có **130/600 = 21,67%**; chênh lệch quan sát **+5 điểm phần trăm** (**+30% tương đối**). Với xấp xỉ Wald phân tầng theo giả định độc lập, CI 95% minh họa cho chênh lệch là khoảng **+0,59 đến +9,41 điểm phần trăm**. Khoảng này **chưa loại trừ mức tăng nhỏ hơn ngưỡng kinh doanh +3 điểm phần trăm**; quyết định thật còn cần kiểm tra guardrails, tính hợp lệ của assignment, chất lượng logging, tác động nguồn cung và phương pháp phân tích theo thiết kế.”

**Không** gọi đây là thử nghiệm đã được triển khai hay kết luận kinh doanh thật. Số liệu được dựng để người học đối soát thiết kế và số học.

## 18. Bài tập tự kiểm tra

Các bài sử dụng **tình huống ví dụ A/B 1.200 người** trong bài, trừ khi nêu một **kịch bản độc lập**. Hãy tự giải trước khi mở gợi ý.

**Bài 1 — Treatment/control.** Viết một câu mô tả treatment và một câu mô tả control cho thử nghiệm khung tóm tắt. Vì sao phải giữ giá và chính sách khuyến mãi giống nhau nếu chỉ muốn đo hiệu ứng của khung?

**Bài 2 — Eligibility.** Chọn ba điều kiện eligibility **trước treatment** trong ví dụ. Vì sao “đã click khung tóm tắt” không thể là eligibility chung cho cả hai nhánh?

**Bài 3 — Assignment vs exposure.** Một user được gán treatment nhưng ứng dụng lỗi và không hiện khung. Trong ITT, user ấy được tính vào nhóm nào? Vì sao?

**Bài 4 — Randomization unit.** Một người có ba phiên truy cập, hai thiết bị và hai booking. Nếu cần một trải nghiệm UI nhất quán, nên randomize ở `user_id`, `session_id` hay `booking_id`? Nêu rủi ro của hai lựa chọn còn lại.

**Bài 5 — Khối và cụm.** Vì sao “randomize user **trong từng thành phố**” không giống “randomize **cả thành phố**”? Hai thiết kế có số đơn vị gán và cách tính uncertainty khác ra sao?

**Bài 6 — Quota phân tầng.** Cohort có 800 eligible HCM và 400 eligible HN. Với quota cố định 50:50 theo từng khối, mỗi nhóm có bao nhiêu người HCM, HN và tổng cộng?

**Bài 7 — Tính conversion.** Control có 100/600 conversion, treatment 130/600. Tính tỷ lệ mỗi nhóm, uplift tuyệt đối theo **điểm phần trăm** và uplift tương đối.

**Bài 8 — Standardization.** Tại HCM, uplift = 25%−20%; tại HN, uplift =15%−10%. Với trọng số cohort HCM 2/3 và HN 1/3, uplift chuẩn hóa bằng bao nhiêu?

**Bài 9 — CI và quyết định.** Nếu một CI Wald minh họa là **+0,59 đến +9,41 điểm phần trăm**, nó có loại trừ 0 không? Có loại trừ được mọi giá trị **dưới ngưỡng +3 điểm phần trăm** không? Có đủ để quyết định rollout mà không xem guardrails không?

**Bài 10 — Hash vs quota.** Một hàm hash ổn định phân treatment với xác suất gần 0,5 cho mỗi user. Nó có bảo đảm đúng 400/400 HCM và 200/200 HN không? Nếu muốn quota cố định, cần điều gì khác?

**Bài 11 — SRM.** Tại sao không nên dùng kiểm định Bernoulli 50:50 để suy “SRM bất thường” cho cohort mà thiết kế đã cố định chính xác số treatment trong từng khối?

**Bài 12 — Denominator.** 600 user được gán treatment nhưng tạo 2.400 screen views. Có được dùng 2.400 làm mẫu số conversion theo người không? Khi nào `COUNT(booking)` cũng không thay được số người converted?

**Bài 13 — Maturity.** Báo cáo chốt ngày `D` và outcome 7 ngày. User mới được gán ngày `D-2` có đủ quan sát không? Nên xác định cohort đủ tuổi thế nào để hai nhóm so sánh công bằng?

**Bài 14 — Spillover.** Nếu treatment làm tăng tốc đặt chỗ và giảm inventory dành cho control, giả định nào bị đe dọa? Nêu một phương án thiết kế thay thế và hạn chế của nó.

**Bài 15 — Fixed unit.** Người đã gán control ở điện thoại, đăng nhập máy tính rồi nhận treatment. Điều gì đã xảy ra với định nghĩa unit/assignment và nên xử lý trong hệ thống ra sao?

**Bài 16 — ITT và per-protocol.** Vì sao so control với riêng treatment đã nhìn thấy khung có thể gây selection bias? Nếu thực sự muốn đo effect of receipt, cần ít nhất một thay đổi nào về thiết kế hoặc giả định suy luận?

**Bài 17 — Rủi ro logging.** Nhóm treatment bị lỗi tracking conversion trên app cũ, còn control không lỗi. Vì sao chênh lệch conversion đo được không thể được coi ngay là causal uplift? Cần kiểm tra gì?

**Bài 18 — Viết hợp đồng thử nghiệm.** Trong 8–10 dòng, hãy ghi treatment, control, eligibility, randomization unit, stratum, primary metric, estimand, guardrails và điều kiện ra quyết định.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Treatment là cùng luồng xác nhận **thêm khung tóm tắt phí/điều khoản**; control là luồng hiện tại không có khung. Giữ giá/khuyến mãi như nhau để chênh lệch có thể gắn với **gói thay đổi đang kiểm tra**, không với các can thiệp đồng thời.
- **Bài 2:** Ví dụ user thật có ID ổn định, ứng dụng hỗ trợ cả hai biến thể, ở HCM/HN trước gán, vào bước xác nhận hợp lệ trước khi hiện khung. Click xảy ra **sau gán**, chỉ treatment có khung; dùng nó làm eligibility làm hai nhóm không cùng quần thể.
- **Bài 3:** Vẫn ở **treatment** theo assignment. ITT hỏi tác động của **chính sách được gán**, bao gồm trường hợp không nhận được đầy đủ.
- **Bài 4:** Thường chọn **user_id** cho tính năng kéo dài trên nhiều phiên/thiết bị. Randomize theo session hoặc booking có thể khiến một người nhận hai nhóm và làm outcome phụ thuộc giữa các lần.
- **Bài 5:** Trường hợp đầu, **user** là đơn vị gán, thành phố chỉ là **stratum**; trường hợp sau, **thành phố** là **cluster** được gán. SE/power phải phản ánh cấp độ gán, không coi người trong thành phố là các đơn vị randomize độc lập.
- **Bài 6:** HCM **400 control/400 treatment**; HN **200 control/200 treatment**; tổng **600 control/600 treatment**.
- **Bài 7:** `p_C=100/600≈16,67\%`, `p_T=130/600≈21,67\%`, uplift **+5 điểm phần trăm**, tương đối **+30%**.
- **Bài 8:** `(2/3)\times0,05+(1/3)\times0,05=\boxed{0,05}`, tức **+5 điểm phần trăm**.
- **Bài 9:** Khoảng **loại trừ 0** theo xấp xỉ đã tính, nhưng **không loại trừ +0,59 đến +3 điểm phần trăm**, nên chưa khẳng định hiệu ứng vượt ngưỡng +3. Còn cần xem guardrail/chất lượng và quyết định tổng thể.
- **Bài 10:** **Không.** Hash 50:50 là phân bổ theo bucket gần đều, không bảo đảm quota chính xác ở mẫu hữu hạn. Quota cần cơ chế chọn có ràng buộc hoặc blocked assignment thích hợp.
- **Bài 11:** Trong fixed quota, số treatment theo khối **không** là biến nhị thức tự do; kiểm tra **đúng quota ở assignment và chênh lệch log/attrition**, thay vì giả vờ số nhóm được sinh Bernoulli.
- **Bài 12:** **Không.** Randomization/analysis unit là user, nên mẫu số là **600** user; tử số converted theo user là số user có **≥1** booking, không phải tổng booking hay screen view.
- **Bài 13:** Chưa đủ 7 ngày. Dùng cutoff đã định trước dựa trên **assigned_at**, áp dụng như nhau cho hai nhóm, không dựa việc người đó đã chuyển đổi sớm hay chưa.
- **Bài 14:** **Interference/SUTVA** bị đe dọa. Có thể cân nhắc cluster/switchback, nhưng cần đủ cụm, chống carryover, kiểm soát thời gian và đánh giá power theo thiết kế.
- **Bài 15:** Assignment không **sticky theo user** hoặc identity bị phân tách. Cần hợp nhất định danh theo chính sách phù hợp và đọc assignment có sẵn, theo dõi contamination; không đổi nhóm đã lưu tùy tiện.
- **Bài 16:** Exposure bị ảnh hưởng bởi treatment, thiết bị, hoạt động và mạng; lọc theo exposure có thể mở selection/collider bias. Muốn đo receipt cần estimand và phương pháp như instrumental variables/CACE trong điều kiện thích hợp, hoặc thiết kế khác.
- **Bài 17:** Measurement khác nhóm, outcome missing có thể không ngẫu nhiên. Kiểm tra telemetry, phiên bản ứng dụng, tỷ lệ missing theo arm, đối soát backend đáng tin và phân tích độ nhạy trước khi kết luận.
- **Bài 18:** Nêu đầy đủ gói UI mới vs hiện tại, người đủ điều kiện trước gán, unit=user, phân tầng theo market, conversion=user có ≥1 booking trong 7 ngày, ITT theo assignment, guardrails hủy/lỗi/latency, ngưỡng kinh doanh và quy tắc phân tích/dừng đã định.

</details>

## Ghi nhớ

- **Treatment và control phải là hai điều kiện được mô tả đủ để tái lập**, chỉ khác ở thay đổi cần đo hoặc gói treatment đã khai báo.
- **Eligibility phải chốt trước khi treatment ảnh hưởng người dùng**; không dùng click, exposure thành công, booking hoàn tất hay dữ liệu tracking hậu can thiệp để chọn mẫu ITT.
- **Đơn vị randomization do cơ chế can thiệp và khả năng giao thoa quyết định**, không do số lượng event sẵn có. Phải phân biệt user, session, booking, host/cluster và stratum.
- **Giữ assignment ổn định theo đơn vị**, lưu log đúng, kiểm tra quota/SRM theo **thiết kế gán thực** và theo dõi dữ liệu đủ cửa sổ.
- **ITT tính theo nhóm gán ban đầu** và quần thể eligible định trước; chỉ phân tích exposed/per-protocol là câu hỏi khác, có nguy cơ selection bias.
- Trong ví dụ 1.200 người, tỷ lệ control **16,67%**, treatment **21,67%**, chênh lệch quan sát **+5 điểm phần trăm**; đó là **dữ liệu học tập**, không phải bằng chứng một tính năng thực tế đã có tác động.
- **Thiết kế tốt, dữ liệu đúng grain, uncertainty, guardrails và ngưỡng kinh tế** phải được xem cùng nhau trước khi quyết định triển khai, không chỉ p-value hay một tỷ lệ uplift đẹp.

