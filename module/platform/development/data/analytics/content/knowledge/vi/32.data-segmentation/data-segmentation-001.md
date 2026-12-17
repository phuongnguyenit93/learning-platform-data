# Xác định mục tiêu phân khúc và hành động dự kiến cho từng nhóm

“Hãy phân khúc khách hàng thành bốn nhóm” nghe như một yêu cầu phân tích rõ ràng, nhưng thực chất còn thiếu thông tin quan trọng nhất: **sau khi biết một khách thuộc nhóm nào, doanh nghiệp sẽ làm gì khác đi?** Nếu chỉ đặt các nhãn như “giá trị cao”, “rủi ro”, “trung bình”, rồi vẽ biểu đồ số lượng mà không có quyết định, chủ sở hữu hành động hoặc cách kiểm tra kết quả, phân khúc có thể đẹp về mặt hình thức nhưng không tạo thêm giá trị.

Trong chương **Phân khúc dữ liệu** của **DATA_ANALYTICS**, bài này hướng dẫn chuyển câu hỏi kinh doanh thành một **kế hoạch phân khúc có thể hành động (*actionable segmentation plan*)**. Kế hoạch cần nối **mục tiêu → đơn vị được chia nhóm → dữ liệu có trước quyết định → quy tắc phân nhóm → hành động cụ thể → chỉ số đánh giá → guardrail → cách học từ kết quả**. Người học sẽ xây một ví dụ bằng Python/pandas, xem xét SQL, phân tích những rủi ro như thiên lệch chọn mẫu, dùng dữ liệu tương lai, nhóm quá nhỏ, và đánh giá tác động bằng thí nghiệm khi thích hợp.

Ví dụ chính là một dịch vụ SaaS cộng tác giả định với **2.400 tài khoản team đang trả phí** tại thời điểm chốt. Theo hành vi có ý nghĩa gần đây, tài khoản được chia thành **900 đang cộng tác**, **600 sử dụng chủ yếu một người**, **540 giảm nhịp hoạt động** và **360 không có hoạt động trong 30 ngày gần nhất**. Đây là các **nhóm mô tả tại một thời điểm**, không phải nhãn bản chất vĩnh viễn của khách hàng, cũng **không mặc định** rằng mọi tài khoản ít hoạt động đều sắp hủy gói.

> **Giả định học tập:** tất cả dữ liệu, tên nhóm, tỷ lệ, chi phí, thiết kế thử nghiệm và kết quả minh họa trong bài đều là **giả định**, không phải dữ liệu thật của Rental App hay bất kỳ doanh nghiệp cụ thể nào. Các ca thử nghiệm được nêu riêng không được xem là bằng chứng production đã xác nhận.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển một yêu cầu mơ hồ như “tìm nhóm khách có vấn đề” thành **mục tiêu kinh doanh, quyết định dự kiến và KPI cụ thể**.
2. Phân biệt phân khúc để **mô tả**, để **dự báo kết quả** và để **lựa chọn can thiệp có tác động**.
3. Chọn đúng **grain**: người dùng, tài khoản, tổ chức, đăng ký trả phí, giao dịch hay sản phẩm.
4. Khóa **quần thể đủ điều kiện, mốc chụp dữ liệu, cửa sổ tính feature và cửa sổ đo outcome**.
5. Thiết kế nhóm theo quy tắc **rõ nghĩa, loại trừ nhau và bao phủ toàn bộ quần thể** khi mục tiêu cần phân bổ mỗi đơn vị vào một nhóm duy nhất.
6. Giải thích sự khác nhau giữa **feature**, **điều kiện đủ điều kiện can thiệp**, **kết quả mong muốn** và **guardrail**.
7. Thiết lập **một hành động khả thi, owner và thước đo thành công** cho từng nhóm; biết khi nào lựa chọn phù hợp là **không can thiệp**.
8. Ưu tiên công việc theo **quy mô, khả năng tiếp cận, giá trị kỳ vọng, độ tin cậy, chi phí và rủi ro**, không chỉ tỷ lệ có vẻ cao.
9. Dùng **pandas** dựng snapshot 2.400 tài khoản từ event log, tính recency, số người đóng góp và gán nhóm có kiểm tra.
10. Thiết kế đo lường kết quả bằng **holdout/A/B**, diễn giải uplift theo điểm phần trăm và tránh gọi tương quan là nhân quả.
11. Kiểm tra các lỗi phân khúc: **data leakage, thay đổi định nghĩa, missingness, snapshot drift, nhóm nhỏ và quyền riêng tư**.
12. Viết báo cáo hành động đủ rõ để người phụ trách sản phẩm, vận hành và dữ liệu cùng thực hiện và đánh giá.

## 2. Phân khúc không phải một đích đến

**Phân khúc dữ liệu** là chia một quần thể thành các nhóm có đặc điểm hoặc nhu cầu khác nhau **theo một quy tắc có thể giải thích**. Từ khóa quan trọng là **“khác nhau ở điều gì có liên quan tới quyết định?”**, không phải chỉ “nhóm này có tỷ lệ 25%”.

Hai cách đặt bài toán:

| Yêu cầu chưa đủ | Câu hỏi có thể triển khai |
| --- | --- |
| “Chia khách ra bốn nhóm.” | “Với 2.400 tài khoản team đang trả phí, nhóm nào cần hướng dẫn hợp tác, nhóm nào nên nhận hỗ trợ quay lại, và tác động đo thế nào?” |
| “Tìm nhóm có churn cao.” | “Với khách đang trả phí tại mốc t0, những đặc điểm **đã biết tại t0** có liên quan tới hủy gia hạn trong 30 ngày tới? Can thiệp nào có thể thay đổi kết quả?” |
| “Tạo nhiều persona.” | “Các nhóm nhu cầu nào đòi hỏi **lộ trình onboarding khác nhau** và có thể nhận biết trước khi chọn lộ trình?” |
| “Dùng K-means để tìm insight.” | “Một phân nhóm học máy có đem lại hành động khác, ổn định và dễ hiểu hơn quy tắc hiện tại không?” |

Một mục tiêu phân khúc tốt cần trả lời: **Ai? Trong thời gian nào? Dựa trên thông tin nào? Để chọn hành động gì? Đo thành công ra sao?**

### 2.1. Chuỗi quyết định nên được ghi ngay từ đầu

~~~text
Câu hỏi kinh doanh
       │
       ▼
Mục tiêu thay đổi hành vi / hiệu quả
       │
       ▼
Quần thể đủ điều kiện và đơn vị phân tích
       │
       ▼
Đặc trưng biết được tại thời điểm quyết định
       │
       ▼
Quy tắc phân khúc và kiểm tra tính ổn định
       │
       ▼
Hành động cho từng nhóm + điều kiện được tiếp cận
       │
       ▼
KPI chính + metric cơ chế + guardrail
       │
       ▼
Holdout / thử nghiệm / đánh giá và cập nhật quy tắc
~~~

**Không đảo ngược quy trình** thành “thử nhiều thuật toán, chọn nhóm đẹp nhất, rồi tự nghĩ câu chuyện để giải thích”.

## 3. Ba mục đích khác nhau của segmentation

Một nhãn nhóm có thể phục vụ các câu hỏi khác nhau:

### 3.1. Phân khúc mô tả (*descriptive*)

“Tại ngày 01/12/2026, có bao nhiêu tài khoản trả phí đang hoạt động đều hoặc ít hoạt động?” Đây là **thống kê trạng thái hiện tại**; chưa dự báo ai sắp hủy và không nói hành động nào hiệu quả.

Ví dụ feature: **số ngày từ core action cuối, số người cùng tham gia, số lần hoàn thành hành động có giá trị**.

### 3.2. Phân khúc dự báo (*prognostic / predictive*)

“Những tài khoản nào có xác suất **không gia hạn trong 30 ngày tới** cao hơn?” Cần **nhãn outcome trong tương lai**, dữ liệu huấn luyện, đánh giá theo thời gian, calibration, drift và kiểm soát leakage.

Khả năng có kết quả xấu **cao** không đồng nghĩa can thiệp có **hiệu quả**. Có khách rất có nguy cơ rời đi nhưng không muốn nhận tin nhắn, hoặc tình trạng không thể cải thiện bằng hành động dự kiến.

### 3.3. Phân khúc phục vụ quyết định tác động (*decision / treatment*)

“Nhóm nào **được lợi thêm** từ hướng dẫn cộng tác, nhắc quay lại hoặc hỗ trợ kỹ thuật so với không can thiệp?” Câu hỏi liên quan đến **hiệu ứng nhân quả khác nhau theo nhóm**, không trả lời được chỉ bằng tỷ lệ quan sát.

Ví dụ: hai nhóm cùng có **20%** quay lại tự nhiên, nhưng một nhóm tăng lên **30%** khi được hướng dẫn, nhóm kia không tăng. Với nguồn lực hạn chế, **mức tăng thêm do can thiệp** thường hữu ích hơn mức rủi ro ban đầu.

**Ghi nhớ:** phân khúc mô tả là khởi điểm tốt để thiết kế hành động; phân khúc dự báo giúp ước lượng nguy cơ; phân khúc tác động cần dữ liệu thử nghiệm hoặc giả định nhận diện mạnh hơn.

## 4. Chốt đơn vị phân tích (*grain*) trước khi tạo feature

Giả sử sản phẩm phục vụ tổ chức. Một tổ chức có:

- Một `account_id` cho dịch vụ trả phí.
- Nhiều `user_id` là thành viên.
- Nhiều workspace, dự án hoặc tác vụ.
- Nhiều phiên và event trong cùng một ngày.
- Một hoặc nhiều `subscription_id` và hóa đơn.

Nếu hành động dự kiến là **hướng dẫn người quản trị tài khoản** để cả nhóm cộng tác, đơn vị hợp lý thường là **tài khoản**. Nếu muốn cá nhân hóa màn hình cho từng thành viên, đơn vị có thể là **user**. Nếu muốn xử lý giao dịch lỗi, đơn vị là **payment attempt** hoặc **booking**.

| Câu hỏi | Đơn vị phù hợp | Bẫy thường gặp |
| --- | --- | --- |
| Account có đang sử dụng giá trị cốt lõi? | `account_id` | Một account có 10 thành viên bị đếm thành 10 khách. |
| Ai cần hướng dẫn thao tác? | `user_id` với vai trò phù hợp | Người dùng thuộc nhiều account, context khác nhau. |
| Hóa đơn nào bị lỗi? | `invoice_id` / `payment_attempt_id` | Một account có nhiều lần retry. |
| Số người tham gia cộng tác trong account? | `COUNT(DISTINCT actor_user_id)` theo `account_id` | Dùng `COUNT(*)` event thành số người. |
| Có nên gửi chiến dịch cho account? | `account_id` cộng quy tắc contact/consent | Gửi cho mọi thành viên làm quá tải thông báo. |

Trong ví dụ chính, **mọi tỷ lệ nhóm sử dụng mẫu số 2.400 `account_id` duy nhất**. Event count và số thành viên là **thuộc tính**, không thay đổi grain của mẫu số.

## 5. Khóa quần thể và thời điểm quyết định

Một kế hoạch phân khúc hành động cần có **snapshot**; không được ghép dữ liệu trước và sau can thiệp như thể chúng đều đã biết khi ra quyết định.

Quy ước minh họa:

- **Snapshot \(t_0\):** `2026-12-01T00:00:00Z`.
- **Quần thể:** đúng **2.400 account** đang có gói **team trả phí** tại \(t_0\), không phải nội bộ/test, được phép dùng tính năng cộng tác.
- **Tenure:** mỗi account đã tồn tại **ít nhất 90 ngày tại \(t_0\)**. Đây là điều kiện quần thể, không lọc theo outcome tương lai.
- **Cửa sổ hành vi:** **90 ngày trước \(t_0\)** theo khoảng nửa mở `[2026-09-02T00:00:00Z, 2026-12-01T00:00:00Z)`.
- **Core action:** `core_action_completed` do backend xác nhận; không lấy đăng nhập, click hoặc mở trang thay cho giá trị cốt lõi.
- **Số người cộng tác:** `COUNT(DISTINCT actor_user_id)` hoàn thành core action trong **30 ngày trước \(t_0\)** trên cùng `account_id`.
- **Dữ liệu tương lai:** mọi kết quả sau \(t_0\), như quay lại trong 14 ngày, chỉ dùng để **đánh giá sau quyết định**, không dùng phân nhóm tại \(t_0\).

Với sản phẩm khác, **90 ngày tenure** có thể không phù hợp nếu phần lớn khách rất mới; có thể thiết kế riêng nhánh **new accounts** với cohort và hành động onboarding. Điều quan trọng là **nêu rõ đối tượng đang không được phân khúc** thay vì gọi mọi khách hàng của sản phẩm đều thuộc bốn nhóm này.

### 5.1. Quy tắc thời gian nửa mở

\[
[t_0-7\text{ ngày},t_0)
\]

là cửa sổ 7 ngày gần nhất; một event đúng **7 ngày trước \(t_0\)** thuộc cửa sổ. Một event đúng \(t_0\) **không thuộc** snapshot trước quyết định.

\[
[t_0-30\text{ ngày},t_0)
\]

là cửa sổ 30 ngày. Một event đúng **30 ngày trước \(t_0\)** **không thuộc** cửa sổ này; nó có **recency = 30 ngày**.

Nhất quán biên `>= start` và `< end` giúp tránh đếm một event trong hai kỳ liên tiếp hoặc tạo hành động dựa trên dữ liệu phát sinh **sau phân bổ**.

## 6. Phác thảo mục tiêu thành metric và ràng buộc

Mục tiêu kinh doanh rộng: **tăng số tài khoản trả phí tiếp tục nhận giá trị từ sản phẩm**, không đánh đổi bằng tin nhắn làm phiền hoặc hoạt động ảo.

Ví dụ một mục tiêu có thể đo được:

> “Trong quý thử nghiệm, tìm cách tăng **tỷ lệ tài khoản có core action trong 30 ngày tiếp theo**, trên các account đủ điều kiện tại snapshot, với guardrail không tăng complaint/opt-out hoặc hoạt động kém chất lượng.”

Tuy vậy, **không nên dùng một KPI cho mọi hành động**. Nhóm đã hoạt động đều có nhu cầu khác nhóm chưa dùng lâu; vì vậy kế hoạch có:

1. **North-star/đích chung:** continued meaningful account engagement, cùng một định nghĩa lõi và cửa sổ chuẩn.
2. **KPI chính theo từng can thiệp:** phản ánh hành vi cụ thể mà hành động đó có thể làm thay đổi.
3. **Metric cơ chế:** xác nhận người dùng đã nhìn, dùng hoặc hoàn thành bước trung gian.
4. **Guardrail:** bảo vệ trải nghiệm, ngân sách, quyền riêng tư và chất lượng sản phẩm.

Một tỷ lệ notification-open có thể là **metric cơ chế** nhưng không nên là thước đo duy nhất của thành công khi mục tiêu là tài khoản tiếp tục tạo giá trị.

## 7. Chọn feature có ý nghĩa và biết được tại t0

Các feature dễ giải thích trong bài:

| Feature | Grain | Quy tắc tại snapshot | Cách dùng |
| --- | --- | --- | --- |
| `days_since_last_core` | account | Số ngày từ core action backend cuối cùng **trước \(t_0\)**; nếu không có event trong 90 ngày, ghi **không quan sát được trong cửa sổ**, không tùy tiện gán 0 | Recency, nhận diện giảm nhịp. |
| `contributors_30d` | account | Số **actor_user_id khác nhau** hoàn tất core action 30 ngày trước \(t_0\) | Độ rộng cộng tác. |
| `core_actions_30d` | account | Số business actions hợp lệ trong 30 ngày, dedup event | Độ sâu sử dụng, phụ trợ. |
| `is_paid_as_of` | account | Billing đang active paid tại \(t_0\) | Điều kiện quần thể. |
| `tenure_days` | account | Tuổi account tại \(t_0\) | Điều kiện đủ và biến điều chỉnh. |
| `plan_type` | account | Gói tại \(t_0\) | Đảm bảo sản phẩm hỗ trợ hành động. |
| `contact_allowed` | account | Quyền nhận thông báo theo loại kênh tại lúc gửi | **Điều kiện thực thi**, không đồng nhất với phân khúc. |

**Không** đưa `reactivated_next_14d`, `renewed_next_30d` hoặc hành vi sau khi gửi thông báo vào điều kiện phân nhóm tại \(t_0\): đó là **data leakage**. Trong phân tích mô hình dự báo, leakage có thể tạo điểm đánh giá ảo rất cao; trong phân bổ can thiệp, leakage khiến quyết định **không thể lặp lại trong thời gian thực**.

### 7.1. Feature thiếu thông tin khác với không sử dụng

Nếu không thấy `core_action_completed` trong 90 ngày:

- Có thể account **thực sự không làm gì** trong cửa sổ.
- Có thể event bị **thiếu do lỗi pipeline hoặc schema đổi**.
- Có thể hành vi cốt lõi diễn ra ở một hệ thống khác chưa tích hợp.

Chỉ diễn giải là **“không ghi nhận core action”** khi đã đối soát nguồn, watermark và phạm vi đo; không tự tuyên bố “khách này chưa bao giờ sử dụng”.

## 8. Chọn phương pháp phân nhóm theo mục tiêu

### 8.1. Phân nhóm quy tắc (*rule-based*)

Định nghĩa trực tiếp bằng ngưỡng hoạt động, ví dụ “core action trong 7 ngày gần đây” và “ít nhất hai người đóng góp trong 30 ngày”. Ưu điểm:

- Dễ giải thích và giao cho hệ thống sản phẩm.
- Có thể kiểm thử bằng điều kiện rõ ràng.
- Dễ gắn hành động và owner cho từng nhóm.
- Phù hợp làm **baseline** trước khi nghĩ tới mô hình phức tạp.

Giới hạn: ngưỡng 7/30 ngày có thể **chủ quan** và không phù hợp mọi ngành; cần xác minh với chu kỳ hành vi, độ ổn định và giá trị kinh doanh.

### 8.2. RFM và phân nhóm theo hành vi

**RFM** thường gồm:

- **Recency:** lần gần nhất có sự kiện phù hợp.
- **Frequency:** số lần hoạt động hoặc mua trong cửa sổ.
- **Monetary:** giá trị giao dịch hoặc đóng góp tài chính theo định nghĩa.

RFM hợp với một số quyết định CRM/commerce, nhưng không mặc định dùng doanh thu nhiều hơn đồng nghĩa **lợi nhuận tăng thêm từ tiếp cận**. Với sản phẩm cộng tác, **số người thực sự đóng góp** có thể quan trọng hơn tổng số phiên.

### 8.3. Clustering không giám sát

K-means hoặc thuật toán gom nhóm có thể tìm cấu trúc trong dữ liệu đa chiều, nhưng **mỗi cluster không tự chứa một chiến lược hành động**. Phải xem:

- Feature có phù hợp mục tiêu và được scale đúng không.
- Kết quả có ổn định qua kỳ và giữa mẫu không.
- Nhóm có đủ kích thước để triển khai không.
- Có thể giải thích bằng hành vi và xây hành động khác biệt không.
- Có mang thuộc tính nhạy cảm hoặc proxy gây hại không.
- Thử nghiệm tác động theo nhóm có khả thi không.

**Không ép dùng K-means chỉ để có đúng bốn nhóm.** Nếu bốn nhóm quy tắc đã rõ mục tiêu, dễ vận hành và đủ hiệu quả, phương pháp đơn giản có thể tốt hơn.

## 9. Thiết kế bốn nhóm loại trừ nhau của ví dụ

Quy tắc ưu tiên xét tại \(t_0\):

1. **A — Đang cộng tác:** có core action trong **7 ngày gần nhất**, và **ít nhất hai người khác nhau** hoàn tất core action trong 30 ngày.
2. **B — Đang dùng chủ yếu một người:** có core action trong **7 ngày gần nhất**, nhưng **ít hơn hai người** hoàn tất core action trong 30 ngày.
3. **C — Giảm nhịp hoạt động:** **không** có core action trong 7 ngày gần nhất, **có** ít nhất một core action trong 30 ngày.
4. **D — Không ghi nhận hoạt động 30 ngày:** không có core action trong **30 ngày gần nhất**, bao gồm account có event cũ hơn hoặc không có event quan sát được trong 90 ngày.

Viết bằng điều kiện:

~~~text
                          Account đủ điều kiện tại t0
                                      │
                            Core action <7 ngày?
                               /             \
                             Có              Không
                             │                 │
               >=2 contributors/30d?       Core action <30 ngày?
                   /       \                   /       \
                 Có        Không             Có       Không
                 │           │                │          │
                 A           B                C          D
~~~

Trong sơ đồ, ký hiệu `<7 ngày` nghĩa là **số ngày kể từ lần core action cuối dưới 7**, không phải một phép so sánh ngày lịch chưa thống nhất. Một account ở đúng biên 7 ngày vào **nhóm C** nếu vẫn hoạt động trong vòng 30 ngày; ở đúng biên 30 ngày vào **nhóm D**.

### 9.1. Vì sao A và B không mâu thuẫn?

A và B đều đã active gần đây, nhưng tách bằng **độ rộng người đóng góp**. Một account có 50 core actions do **một người** hoàn tất vẫn thuộc B, không tự thuộc A.

### 9.2. Vì sao nhóm D không được gọi ngay là churn?

Một account vẫn có gói trả phí tại \(t_0\) nhưng đã không ghi nhận core action 30 ngày. Họ có thể có chu kỳ công việc hàng quý, đang tạm nghỉ, dùng khác kênh hoặc gặp vấn đề tracking. **Churn** phải có định nghĩa nghiệp vụ riêng (hủy gói, không gia hạn, mất khách, hoặc ngưỡng inactivity đã được kiểm chứng). Nhóm D là **trạng thái sử dụng**, chưa phải kết luận đã mất khách.

### 9.3. Tính bao phủ và loại trừ nhau

Với dữ liệu hoàn chỉnh, mọi tài khoản tại \(t_0\) có:

- Có hoạt động trong 7 ngày ⇒ A hoặc B.
- Không hoạt động trong 7 ngày nhưng có trong 30 ngày ⇒ C.
- Không hoạt động trong 30 ngày ⇒ D.

Mỗi account nằm **đúng một** nhóm, và **tổng số nhóm phải bằng 2.400**. Nếu không có dữ liệu tin cậy do lỗi hệ thống, có thể cần thêm nhóm **“unknown — data quality hold”** thay vì cưỡng ép người dùng vào D. Trong fixture học tập, dữ liệu được giả định đã qua QA nên không có unknown.

## 10. Quy mô các nhóm trong ví dụ 2.400 tài khoản

| Nhóm | Quy tắc chính | Account | Tỷ trọng trên 2.400 |
| --- | --- | ---: | ---: |
| **A — Đang cộng tác** | Recent <7 ngày, contributors 30d ≥2 | **900** | **37,50%** |
| **B — Đang dùng chủ yếu một người** | Recent <7 ngày, contributors 30d <2 | **600** | **25,00%** |
| **C — Giảm nhịp hoạt động** | 7 ≤ recency <30 ngày | **540** | **22,50%** |
| **D — Không ghi nhận hoạt động 30 ngày** | Recency ≥30 ngày hoặc không quan sát event trong 90 ngày | **360** | **15,00%** |
| **Tổng** | Một tài khoản chỉ thuộc một nhóm | **2.400** | **100,00%** |

Các phép kiểm tra:

\[
900+600+540+360=\boxed{2400}.
\]

\[
\begin{aligned}
P(A)&=900/2400=\boxed{37{,}50\%},\\
P(B)&=600/2400=\boxed{25{,}00\%},\\
P(C)&=540/2400=\boxed{22{,}50\%},\\
P(D)&=360/2400=\boxed{15{,}00\%}.
\end{aligned}
\]

Tài khoản có core action trong 7 ngày gần nhất:

\[
(900+600)/2400
=1500/2400
=\boxed{62{,}50\%}.
\]

Tài khoản có core action trong 30 ngày gần nhất:

\[
(900+600+540)/2400
=2040/2400
=\boxed{85{,}00\%}.
\]

Tài khoản không có core action trong 7 ngày gần nhất:

\[
(540+360)/2400
=900/2400
=\boxed{37{,}50\%}.
\]

**Không suy ngay** rằng 37,50% “có nguy cơ churn” theo một mô hình đã được kiểm chứng. Đây chỉ là tỷ lệ **không ghi nhận core action trong bảy ngày**.

### 10.1. Nhóm D có hai tình huống cần phân biệt

Trong fixture học tập của nhóm D (360 account):

- **180 account** có core action gần nhất **50 ngày trước \(t_0\)**.
- **180 account** không có core action được ghi nhận trong **90 ngày** của cửa sổ quan sát.

Cả hai thuộc D theo quy tắc **không active trong 30 ngày**, nhưng có thể cần **chiến lược điều tra khác nhau**. Không gọi 180 account thứ hai là “chưa bao giờ dùng”; dữ liệu chỉ quan sát 90 ngày.

## 11. Một bảng “phân khúc → hành động” phải ghi đủ trách nhiệm

| Nhóm | Nhu cầu/giả thuyết cần kiểm tra | Hành động gợi ý | Owner đề xuất | KPI chính sau phân bổ | Guardrail |
| --- | --- | --- | --- | --- | --- |
| **A — 900** | Nhóm đang cộng tác; có thể được lợi từ workflow nâng cao | Gợi ý tính năng nâng cao **khi có ngữ cảnh phù hợp**, không spam | Product adoption / CS | Tỷ lệ account **duy trì core action có ý nghĩa trong 30 ngày tới**, hoặc adoption của tính năng đã chọn | Số ticket, thao tác lỗi, thời gian hoàn thành việc, opt-out |
| **B — 600** | Dùng gần đây nhưng ít người cùng tham gia; có thể chưa hiểu cách mời/cộng tác | Onboarding mẫu dự án + hướng dẫn mời người phù hợp | Product onboarding | Tỷ lệ account có **≥2 contributors thực sự hoàn tất core action trong 21 ngày tiếp theo** | Lời mời rác, khiếu nại, tỷ lệ chấp nhận, core action chất lượng |
| **C — 540** | Vắng hoạt động 7–29 ngày; có thể gặp ma sát hoặc tạm thời hết nhu cầu | Gợi ý quay lại theo công việc dang dở **nếu được phép liên hệ** | Lifecycle / CS | Tỷ lệ account có **≥1 core action hợp lệ trong 14 ngày tiếp theo** | Opt-out, complaint, spam, retention chất lượng sau quay lại |
| **D — 360** | Không ghi nhận core action ≥30 ngày; lý do chưa rõ | Khảo sát tùy chọn hoặc CS kiểm tra rào cản theo **ngân sách và consent**, có thể **không gửi gì** | Research / CS | Tỷ lệ account **có hoạt động giá trị trở lại trong 30 ngày**, cùng tỷ lệ xác nhận nhu cầu | Complaint, support burden, chi phí/contact, quyền riêng tư |

**Hành động trên là giả thuyết sản phẩm**, không phải chính sách đã chứng minh sẽ tăng KPI. Đặc biệt, **nhóm A không phải nhóm phải liên hệ nhiều nhất** chỉ vì có vẻ “giá trị cao”; tăng tương tác marketing có thể làm họ phiền. Một nhóm không có can thiệp là lựa chọn kinh doanh hợp lệ nếu lợi ích kỳ vọng thấp hoặc rủi ro cao.

### 11.1. Segment membership khác campaign eligibility

Giả sử B có **600 account**, nhưng một số người quản trị đã opt-out email. Họ **vẫn là B** về hành vi; chỉ **không đủ điều kiện nhận email**. Không xóa các account opt-out khỏi mẫu số phân tích gốc rồi báo rằng “B có tỷ lệ thành công cao hơn”.

Nên lưu riêng:

- `segment_at_t0`: đặc trưng hành vi tại snapshot.
- `eligible_for_treatment`: được phép nhận loại can thiệp theo chính sách lúc phân bổ.
- `assigned_arm`: điều trị/đối chứng theo randomization.
- `delivered` hoặc `exposed`: hành động có thực sự đến nơi không.
- `outcome`: kết quả sau cửa sổ quan sát.

Lọc người đã được giao/lựa chọn nhận thông điệp sau phân bổ để đánh giá **hiệu ứng của phân bổ** có thể tạo selection bias.

## 12. KPI theo nhóm phải có tử số, mẫu số và cửa sổ

Một nhãn metric như `engagement_rate` chưa đủ. Ví dụ:

| Nhóm | Ký hiệu | Định nghĩa đo |
| --- | --- | --- |
| A | `meaningful_engagement_30d` | Account đủ điều kiện tại \(t_0\) có ≥1 core action hợp lệ trong **[t0,t0+30 ngày)** / số account được phân bổ |
| B | `second_contributor_21d` | Account có **ít nhất hai actor khác nhau** đóng góp core action trong **[t0,t0+21 ngày)** / số account được phân bổ |
| C | `reactivation_14d` | Account có ≥1 core action trong **[t0,t0+14 ngày)** / số account được phân bổ |
| D | `reactivation_30d` | Account có ≥1 core action trong **[t0,t0+30 ngày)** / số account được phân bổ |

Mẫu số primary cho A/B **tác động của gán can thiệp** nên là **account được phân bổ đủ điều kiện theo quy tắc trước gán**, không chỉ account đã mở hướng dẫn hoặc hoàn thành click.

### 12.1. Khi nào dùng retention và khi nào dùng activation?

- A đã hoạt động gần đây: KPI **tiếp tục có hành động có giá trị** phù hợp với mục tiêu duy trì.
- B hoạt động gần đây nhưng ít cộng tác: KPI có **thành viên thứ hai thực sự đóng góp** phản ánh giá trị cộng tác, không chỉ invite đã gửi.
- C/D ít hoạt động: KPI **quay lại có hành động có giá trị**; nếu chỉ đo “mở email” là chưa đủ.

Nếu cần mục tiêu chung để so lợi ích giữa các hành động, có thể bổ sung **active paid accounts next 30 days** trên cùng quần thể và cùng cửa sổ, nhưng phải tách khỏi **primary hành vi cụ thể** của từng can thiệp.

### 12.2. Kết quả nào còn chưa trưởng thành?

Snapshot \(t_0\) là 01/12/2026:

- KPI 14 ngày cần dữ liệu đến hết **15/12/2026 00:00 UTC**, cộng thời gian nạp.
- KPI 21 ngày cần đến hết **22/12/2026 00:00 UTC**, cộng thời gian nạp.
- KPI 30 ngày cần đến hết **31/12/2026 00:00 UTC**, cộng thời gian nạp.

Không được đối chiếu một nhóm có đủ 14 ngày với một nhóm mới được quan sát 5 ngày rồi kết luận nhóm nào hiệu quả hơn; cũng không được gọi các outcome chưa xảy ra trong tương lai là **thất bại cuối kỳ**.

## 13. Đặt giả thuyết cần điều tra cho từng hành động

Ví dụ ở nhóm B:

**Quan sát:** có **600 account** hoạt động trong 7 ngày nhưng **dưới hai contributor** trong 30 ngày.

**Giả thuyết:** một phần account không biết cách mời thành viên hoặc tổ chức công việc chung.

**Cơ chế kỳ vọng:** hướng dẫn theo ngữ cảnh giúp người quản trị mời đúng người và thành viên thứ hai thực hiện **core action thật**.

**KPI cần kiểm chứng:** `second_contributor_21d`, không chỉ `invite_cta_clicked`.

**Điều chưa biết:** một account chỉ có **một người dùng thực sự** hoặc nhu cầu hoàn toàn cá nhân có thể không cần hai contributor. Vì vậy phải kiểm tra **nhu cầu và quyền sử dụng tính năng**, không cố ép mọi account B chuyển thành A.

Tương tự ở nhóm C, nhắc quay lại có thể làm tăng số lần mở app nhưng **không tăng core action**; cần kiểm soát chất lượng hành vi và dấu hiệu làm phiền.

## 14. Ưu tiên hành động theo khả năng mang lại giá trị

Một bảng xếp hạng chỉ dựa vào `n` có thể sai. Với nguồn lực hạn chế, hãy xem:

1. **Quy mô nhóm:** có bao nhiêu account phù hợp.
2. **Reachability:** có bao nhiêu account thực sự được phép/khả thi tiếp cận.
3. **Mức độ liên quan:** hành động có giải quyết cơ chế có thể thay đổi không.
4. **Tác động tăng thêm ước lượng:** đo bằng thử nghiệm, **không lấy baseline response làm uplift**.
5. **Giá trị của outcome:** hành động thật có mang lại lợi nhuận/chất lượng dịch vụ không.
6. **Chi phí:** nhân sự, hạ tầng, contact, rủi ro trải nghiệm.
7. **Độ tin cậy:** chất lượng dữ liệu, bất định của hiệu ứng và khả năng lặp lại.
8. **Tính công bằng/quyền riêng tư:** có gây loại trừ hoặc khai thác thông tin nhạy cảm không.

### 14.1. Công thức giá trị kỳ vọng đơn giản

Với một can thiệp trên nhóm \(g\):

\[
\mathrm{ExpectedNetValue}_g
\approx N_g^{\mathrm{reachable}}
\times\Delta p_g
\times V_g
-C_g.
\]

Trong đó:

- \(N_g^{\mathrm{reachable}}\): số account có thể tiếp cận hợp lệ, **không nhất thiết bằng toàn bộ nhóm**.
- \(\Delta p_g\): chênh xác suất outcome **do can thiệp gây ra** so với không can thiệp, ước lượng có bất định.
- \(V_g\): giá trị đóng góp **thực sự tăng thêm** từ mỗi outcome theo giả định tài chính hợp lệ.
- \(C_g\): tổng chi phí can thiệp.

**Không tự dùng** “doanh thu bình quân của người đã quay lại” làm \(V_g\) nếu doanh thu đó vẫn xảy ra khi không can thiệp. Giá trị biên có thể khác giá trị trung bình; có thể cần đo outcome lợi nhuận trực tiếp và hiệu ứng dài hạn.

### 14.2. Nhiều hành động có thể cạnh tranh nguồn lực

Nếu nhóm lifecycle chỉ có năng lực gửi **200 hướng dẫn cá nhân hóa mỗi tuần**, không thể lập kế hoạch gửi ngay cho toàn bộ C 540 account rồi gọi đó là khả thi. Cần thiết kế:

- **Phân bổ ngẫu nhiên trong tập đủ điều kiện** nếu đang học hiệu quả.
- Hoặc ưu tiên theo quy tắc **định trước, minh bạch** nếu mục tiêu vận hành và đã có bằng chứng.
- Lưu nhóm **không được tiếp cận do giới hạn công suất** để tránh nhầm selection với tác động.
- Không chọn tùy tiện người có outcome tốt sau khi thấy kết quả.

## 15. Ví dụ thí nghiệm giả định riêng cho nhóm C

Giả sử **toàn bộ 540 account nhóm C** tại snapshot đều đủ điều kiện nhận một thông điệp theo chính sách. Ta phân bổ ngẫu nhiên theo `account_id`:

- **Đối chứng:** 270 account không nhận thông điệp mới, vẫn dùng sản phẩm bình thường.
- **Can thiệp:** 270 account nhận gợi ý quay lại theo công việc trước đó.
- **Outcome:** có ≥1 core action backend hợp lệ trong **14 ngày sau \(t_0\)**.
- **Tất cả account** có đủ 14 ngày quan sát trong **tình huống giả định độc lập này**; không dùng số bên dưới làm dữ liệu thật đã xảy ra.

| Nhánh | Account phân bổ | Account có core action trong 14 ngày | Tỷ lệ |
| --- | ---: | ---: | ---: |
| **Control** | **270** | **54** | **20,00%** |
| **Treatment** | **270** | **81** | **30,00%** |
| **Chênh treatment − control** | — | — | **+10,00 điểm phần trăm** |

Risk difference:

\[
\widehat{\Delta}
=\frac{81}{270}-\frac{54}{270}
=0{,}30-0{,}20
=\boxed{+10{,}00\text{ điểm phần trăm}}.
\]

Uplift tương đối trên control:

\[
\frac{0{,}30-0{,}20}{0{,}20}
=\boxed{+50{,}00\%}.
\]

**+10 pp và +50% tương đối là hai cách diễn đạt khác nhau của cùng chênh lệch**, không được cộng chúng. Nếu được randomize đúng, không có nhiễm chéo và được quan sát đầy đủ theo kế hoạch, đây là **ước lượng ITT** của việc phân bổ thông điệp cho **nhóm C đủ điều kiện**, không phải tác động đối với A/B/D.

### 15.1. Khoảng bất định của hiệu ứng minh họa

Với giả định account độc lập, dùng xấp xỉ sai số chuẩn của hai tỷ lệ:

\[
SE(\widehat{\Delta})
\approx\sqrt{
\frac{0{,}30(1-0{,}30)}{270}
+
\frac{0{,}20(1-0{,}20)}{270}
}
\approx0{,}0370.
\]

Khoảng Wald 95% minh họa:

\[
0{,}10\pm1{,}96(0{,}0370)
\approx\boxed{[+2{,}74;+17{,}26]\text{ điểm phần trăm}}.
\]

Đây chỉ là **minh họa kỹ thuật** trên dữ liệu giả định, chưa tính điều chỉnh theo thiết kế, nhiều mục tiêu, thiếu dữ liệu, sai lệch triển khai hoặc clustering thực tế. Một thí nghiệm sản xuất cần xác định trước **sample size/power, thời gian, đơn vị randomize, một primary KPI, SRM và guardrail**, rồi dùng phương pháp phân tích phù hợp.

### 15.2. Chi phí trên một kết quả tăng thêm

Giả sử **chỉ trong tình huống thử nghiệm này**, mỗi account được gửi thông điệp tốn **3.000 VND**. Chi phí cho 270 account treatment:

\[
270\times3000
=\boxed{810.000\text{ VND}}.
\]

Theo tỷ lệ control 20%, nếu không có thông điệp, trong 270 account treatment ta kỳ vọng:

\[
270\times20\%=54\text{ account quay lại}.
\]

Số account quay lại **tăng thêm ước lượng**:

\[
81-54=\boxed{27\text{ account}}.
\]

Chi phí ước tính trên một account quay lại **tăng thêm**:

\[
\frac{810000}{27}
=\boxed{30.000\text{ VND/account tăng thêm}}.
\]

Không gọi đây là lợi nhuận, ROI hay CAC đầy đủ. Cần biết **quay lại có đem lại giá trị tài chính tăng thêm và kéo dài hay không**, cùng chi phí vận hành/phiền nhiễu trước khi kết luận nên mở rộng.

### 15.3. Không ngoại suy thẳng sang nhóm D

Nhóm D có **recency ≥30 ngày**, khác C về hành vi và có thể cả nhu cầu. Dù C có ITT dương trong ví dụ, không có cơ sở nói **D cũng tăng 10 pp**. Một chính sách gửi mạnh cho D có thể tạo complaint, bị đánh dấu spam hoặc không phù hợp. Nên đánh giá **riêng theo quần thể** và chỉ triển khai khi có bằng chứng/điều kiện phù hợp.

## 16. Phân khúc là snapshot động, không phải nhãn vĩnh viễn

Tài khoản có thể di chuyển:

~~~text
B: đang dùng một người
       │ mời được thành viên và người đó thực sự làm core action
       ▼
A: đang cộng tác

A hoặc B: đang dùng gần đây
       │ vắng core action 7 ngày
       ▼
C: giảm nhịp
       │ vắng core action tới mốc 30 ngày
       ▼
D: không ghi nhận hoạt động 30 ngày
       │ quay lại làm core action
       ▼
B hoặc A, tùy contributors trong 30 ngày mới
~~~

Việc một account chuyển **C → B** sau chiến dịch có thể là do can thiệp, **hoặc chỉ là biến động tự nhiên**. Khi đánh giá, phải giữ **segment tại \(t_0\)** làm baseline, không lọc lại “nhóm C hiện tại” sau 14 ngày rồi so tỷ lệ; làm vậy sẽ **loại những người đã quay lại khỏi nhóm C** và tạo sai lệch nghiêm trọng.

### 16.1. Bản lịch sử cần lưu

Mỗi snapshot nên có:

- `account_id`.
- `snapshot_at`, `feature_window_start`, timezone.
- `segment_id`, `segment_definition_version`.
- Các feature chính đủ để giải thích vì sao vào nhóm.
- `eligibility_at_assignment`, trạng thái consent và phiên bản policy khi cần.
- `assigned_arm`, `assignment_time` cho thí nghiệm.

Chỉ dùng **nhãn tại thời điểm quyết định** để phân tích kết quả sau đó; dùng nhãn mới sau outcome để **phân tích sự chuyển dịch**, không thay ngược nhãn baseline.

## 17. Kiểm tra độ ổn định và hữu ích của nhóm

Một nhóm tồn tại trong SQL không đồng nghĩa thực sự hữu ích. Nên kiểm tra:

| Tiêu chí | Câu hỏi | Cách đánh giá |
| --- | --- | --- |
| **Distinctness** | A và B có nhu cầu/hành vi khác nhau đủ để cần hành động khác? | Phân bố hành vi, phỏng vấn, test cơ chế. |
| **Coverage** | Có account không được gán hoặc gán nhiều nhãn? | Uniqueness, tổng count bằng cohort. |
| **Stability** | Kết quả có thay đổi vô lý từ ngày này sang ngày khác? | Tỷ lệ dịch chuyển snapshot, drift feature. |
| **Actionability** | Có thể nhận biết và tiếp cận nhóm trước khi chọn hành động? | Khả dụng data as-of, consent, channel reach. |
| **Value** | Nhóm có khác biệt về nhu cầu hay tác động can thiệp? | Outcome và A/B/holdout. |
| **Interpretability** | Product/CS hiểu điều kiện và dùng nhất quán không? | Data contract, test cases, tài liệu. |
| **Operational capacity** | Có đủ nguồn lực để thực hiện không? | Ngân sách, người phụ trách, giới hạn contact. |
| **Safety/privacy** | Có dùng thông tin nhạy cảm, nhỏ hoặc tạo phân biệt đối xử? | Review quyền truy cập, chính sách và tác dụng phụ. |

### 17.1. Không dùng “tương quan giữa nhóm và outcome” làm đủ bằng chứng

Nếu nhóm A có 70% core activity kỳ sau, C chỉ 25%, điều này chủ yếu phản ánh **A đã hoạt động gần đây**. Nó giúp **dự báo** một phần nhưng không nói gợi ý tính năng sẽ tạo nhiều giá trị hơn ở A hay C. Muốn biết hành động nào hiệu quả, cần đo **chênh lệch so với counterfactual** trong từng tập phù hợp.

### 17.2. Ngưỡng 7/30 ngày cần được kiểm định

Nếu chu kỳ công việc là mỗi **45 ngày**, nhóm D có thể chứa rất nhiều khách sử dụng bình thường. Hãy xem phân phối khoảng cách giữa các core actions, đặc trưng ngành, gói và kỳ sử dụng; có thể thử threshold 14/45 ngày **theo kế hoạch** để đánh giá tính ổn định, rồi lưu **version**. Không đổi ngưỡng âm thầm sau khi nhìn outcome để tạo nhóm trông có lợi.

## 18. Data QA trước khi tính phân khúc

| Kiểm tra | Điều kiện và cách kiểm chứng | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| **Population** | 2.400 account paid team đủ 90 ngày tại \(t_0\), loại test/bot | Mẫu số sai. |
| **One row/account** | `account_id` duy nhất trong snapshot | Nhân account do nhiều subscription/actor. |
| **Valid event** | `core_action_completed` là backend success, không dùng click | Đếm sử dụng giả. |
| **Event ID** | Dedupe retry giữ event logic, quarantine payload mâu thuẫn | Counts bị phồng. |
| **Event time** | UTC, event chỉ trước \(t_0\), đúng `[start,end)` | Leakage hoặc gán nhầm nhóm biên. |
| **Actor identity** | `COUNT(DISTINCT actor_user_id)` trong account | Một thành viên nhiều action bị gọi là nhiều người. |
| **Null vs 0** | Không quan sát event sau QA ≠ dữ liệu pipeline thiếu | Đưa account unknown vào D sai. |
| **Late arrivals** | Watermark/billing/product đối soát trước chốt | Nhóm thay đổi do event về muộn. |
| **Eligibility** | `paid_as_of`, `tenure`, `collaboration_allowed` lấy tại t0 | Dùng trạng thái tương lai lọc nhóm. |
| **Version** | Schema, core definition, ngưỡng và snapshot ghi rõ | Xu hướng thay đổi giả. |
| **Reachability** | Consent và chính sách riêng theo kênh | Liên hệ sai quyền hoặc bias. |
| **Small groups** | Kiểm soát n và quyền công bố nhóm chi tiết | Lộ thông tin hoặc tỷ lệ dao động lớn. |

### 18.1. Quy tắc xử lý nhóm “unknown”

Nếu service phát hiện mất dữ liệu một ngày, account không có event tuần đó **không thể được xem như chủ động ngừng dùng**. Có thể thiết kế trạng thái `data_quality_hold` và **không gửi chiến dịch** cho tới khi sự cố được kiểm tra. Bốn nhóm A–D trong ví dụ chỉ được xem là **bao phủ toàn bộ** khi điều kiện dữ liệu đã qua kiểm tra.

## 19. Python: tạo snapshot và event log giả định

Các khối mã dùng **pandas** và **NumPy**, có thể chạy **tuần tự trong một phiên Python** nếu thư viện đã cài. Chúng chỉ tạo dữ liệu học tập trong bộ nhớ, không truy cập sản xuất hoặc tải dữ liệu ngoài.

### 19.1. Tạo 2.400 account đủ điều kiện tại t0

~~~python
import pandas as pd
import numpy as np

as_of = pd.Timestamp("2026-12-01T00:00:00Z")
window_start_90d = as_of - pd.Timedelta(days=90)

accounts = pd.DataFrame({
    "account_id": [f"acct_{i + 1:04d}" for i in range(2400)],
    "created_at": [pd.Timestamp("2026-07-01T00:00:00Z")] * 2400,
    "plan_type": ["team"] * 2400,
    "billing_status": ["active_paid"] * 2400,
    "is_internal": [False] * 2400,
    "collaboration_allowed": [True] * 2400,
})

eligible = (
    accounts["created_at"].le(as_of - pd.Timedelta(days=90))
    & accounts["plan_type"].eq("team")
    & accounts["billing_status"].eq("active_paid")
    & ~accounts["is_internal"]
    & accounts["collaboration_allowed"]
)
accounts = accounts.loc[eligible].copy()

assert len(accounts) == 2400
assert accounts["account_id"].is_unique
assert (accounts["created_at"] < window_start_90d).all()
print("Eligible account count:", len(accounts))
~~~

Trong dữ liệu thật, `billing_status` và quyền cộng tác phải đến từ **snapshot có hiệu lực tại \(t_0\)**, không join bảng “trạng thái hiện tại” được đọc vào một ngày khác.

### 19.2. Sinh core action events theo bốn mẫu hành vi

Fixture dùng mỗi `actor_user_id` giả gắn với một account:

- **900 account đầu:** core actions cách \(t_0\) lần lượt **2, 4, 8 ngày**, từ ba thành viên khác nhau ⇒ có action gần đây và ≥2 contributors/30d.
- **600 account tiếp:** một core action cách \(t_0\) **3 ngày**, bởi một thành viên.
- **540 account tiếp:** một core action cách \(t_0\) **16 ngày**, bởi một thành viên.
- **180 account tiếp:** một core action cách \(t_0\) **50 ngày**.
- **180 account cuối:** không có core action được ghi nhận trong **90 ngày**.

Số event logic trong fixture:

\[
900\times3+600+540+180=\boxed{4020}.
\]

~~~python
event_rows = []

for i, account_id in enumerate(accounts["account_id"]):
    if i < 900:
        specs = [(2, "member_1"), (4, "member_2"), (8, "member_3")]
    elif i < 1500:
        specs = [(3, "member_1")]
    elif i < 2040:
        specs = [(16, "member_1")]
    elif i < 2220:
        specs = [(50, "member_1")]
    else:
        specs = []

    for j, (days_ago, member) in enumerate(specs):
        event_at = as_of - pd.Timedelta(days=days_ago)
        event_rows.append({
            "event_id": f"{account_id}:core:{j+1}",
            "account_id": account_id,
            "actor_user_id": f"{account_id}:{member}",
            "event_name": "core_action_completed",
            "event_time": event_at,
            "received_at": event_at + pd.Timedelta(minutes=2),
            "source_system": "product_backend",
            "environment": "prod",
            "schema_version": 1,
        })

events = pd.DataFrame(event_rows)
assert len(events) == 4020
assert events["event_id"].is_unique
assert events["account_id"].isin(accounts["account_id"]).all()
assert events["source_system"].eq("product_backend").all()
assert events["environment"].eq("prod").all()
assert events["event_time"].ge(window_start_90d).all()
assert events["event_time"].lt(as_of).all()
print("Canonical business events in fixture:", len(events))
~~~

### 19.3. Retry của collector không được đếm thành hành động mới

~~~python
retry = events.iloc[[0]].copy()
retry["received_at"] += pd.Timedelta(minutes=3)

raw = pd.concat([events, retry], ignore_index=True)
assert len(raw) == 4021
assert raw["event_id"].duplicated().sum() == 1

# Trong sản xuất phải kiểm tra bản cùng event_id
# có cùng payload nghiệp vụ; nếu khác thì quarantine.
canonical = (
    raw.sort_values(["received_at", "event_id"])
       .drop_duplicates("event_id", keep="first")
       .reset_index(drop=True)
)

assert canonical["event_id"].is_unique
assert len(canonical) == 4020
~~~

**Phân biệt hai khái niệm:** có 4.020 business events logic, nhưng chỉ **2.220 account** có ít nhất một event trong cửa sổ 90 ngày; còn **180 account** không có event được quan sát. **Event count không phải account count**.

## 20. Python: dựng feature as-of và gán đúng bốn nhóm

### 20.1. Last action và số contributors trong 30 ngày

~~~python
features = accounts.set_index("account_id").copy()

last_core = (
    canonical.groupby("account_id")["event_time"]
             .max()
             .rename("last_core_at")
)
features = features.join(last_core)

features["days_since_last_core"] = (
    (as_of - features["last_core_at"])
    .dt.total_seconds()
    .div(86400)
    .fillna(np.inf)
)

events_30d = canonical.loc[
    canonical["event_time"].ge(as_of - pd.Timedelta(days=30))
    & canonical["event_time"].lt(as_of)
]
contributors_30d = (
    events_30d.groupby("account_id")["actor_user_id"]
              .nunique()
              .rename("contributors_30d")
)
features = features.join(contributors_30d).fillna({
    "contributors_30d": 0,
})
features["contributors_30d"] = (
    features["contributors_30d"].astype(int)
)

assert np.isinf(features["days_since_last_core"]).sum() == 180
assert int(features["contributors_30d"].ge(2).sum()) == 900
assert int(features["last_core_at"].notna().sum()) == 2220
~~~

**Giải thích quan trọng:** `np.inf` ở đây chỉ là **sentinel kỹ thuật** cho “không có event quan sát trong 90 ngày”, không phải một **số ngày có thật** hoặc khẳng định người dùng chưa từng hoạt động. Trong bảng báo cáo nên hiển thị `last_core_at = NA` và trạng thái quan sát rõ ràng, không đưa giá trị vô cực vào trung bình recency.

### 20.2. Phân loại có ưu tiên và kiểm tra coverage

~~~python
recent_7d = features["days_since_last_core"].lt(7)
recent_30d = features["days_since_last_core"].lt(30)
multi_contributor = features["contributors_30d"].ge(2)

conditions = [
    recent_7d & multi_contributor,
    recent_7d & ~multi_contributor,
    ~recent_7d & recent_30d,
    ~recent_30d,
]
labels = ["A", "B", "C", "D"]

features["segment"] = np.select(
    conditions, labels, default="UNMAPPED"
)
counts = features["segment"].value_counts().reindex(labels)

assert features["segment"].ne("UNMAPPED").all()
assert not features.index.duplicated().any()
np.testing.assert_array_equal(
    counts.to_numpy(), [900, 600, 540, 360]
)
assert counts.sum() == len(features) == 2400
assert (recent_7d <= recent_30d).all()

segment_summary = pd.DataFrame({
    "accounts": counts,
    "share": counts / len(features),
})
print(segment_summary)
~~~

Đây là minh họa **một nhãn/account**, không phải thuật toán học máy. Nếu các điều kiện không loại trừ nhau mà dùng `np.select`, thứ tự ưu tiên có thể tạo kết quả bất ngờ; phải ghi **hợp đồng ưu tiên**, kiểm tra tổng và các test cases ở biên trước khi đưa vào production.

### 20.3. Bốn test cases biên cần có

~~~python
def classify(recency_days, contributors_30d):
    if recency_days < 7:
        return "A" if contributors_30d >= 2 else "B"
    if recency_days < 30:
        return "C"
    return "D"

assert classify(6.999, 2) == "A"
assert classify(6.999, 1) == "B"
assert classify(7.000, 3) == "C"
assert classify(30.000, 0) == "D"
assert classify(float("inf"), 0) == "D"
~~~

Để phân khúc thực tế, cũng cần kiểm tra account nằm sát ngưỡng, timezone, event đến muộn và trường hợp `contributors_30d` bằng 0 do lỗi identity/đồng bộ.

## 21. Python: mô phỏng đánh giá tác động nhóm C

Đây là **một ví dụ thử nghiệm giả định riêng** sử dụng đúng tổng nhóm C 540 account; không thêm 540 account vào cohort 2.400 và không coi kết quả là đã chạy trên hệ thống.

~~~python
pilot = pd.DataFrame({
    "arm": ["control", "treatment"],
    "assigned_accounts": [270, 270],
    "reactivated_14d": [54, 81],
})
pilot["reactivation_rate"] = (
    pilot["reactivated_14d"] / pilot["assigned_accounts"]
)

p0 = float(pilot.loc[pilot["arm"] == "control",
                     "reactivation_rate"].iloc[0])
p1 = float(pilot.loc[pilot["arm"] == "treatment",
                     "reactivation_rate"].iloc[0])
n0 = 270
n1 = 270

rd = p1 - p0
relative_lift = rd / p0
se = np.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
ci_low = rd - 1.96 * se
ci_high = rd + 1.96 * se

assert np.isclose(p0, 0.20)
assert np.isclose(p1, 0.30)
assert np.isclose(rd, 0.10)
assert np.isclose(relative_lift, 0.50)
assert np.isclose(se, 0.03702, atol=0.0001)
assert np.isclose(ci_low, 0.0274, atol=0.0002)
assert np.isclose(ci_high, 0.1726, atol=0.0002)

estimated_incremental = (p1 - p0) * n1
treatment_cost_vnd = n1 * 3000
cost_per_incremental = treatment_cost_vnd / estimated_incremental

assert np.isclose(estimated_incremental, 27)
assert treatment_cost_vnd == 810000
assert np.isclose(cost_per_incremental, 30000)

print({
    "treatment_minus_control_pp": round(100 * rd, 2),
    "relative_lift_percent": round(100 * relative_lift, 2),
    "approx_95ci_pp": (
        round(100 * ci_low, 2),
        round(100 * ci_high, 2),
    ),
    "cost_per_incremental_reactivation_vnd": cost_per_incremental,
})
~~~

**Không giả định** test `np.isclose` thay được kiểm tra phân bổ ngẫu nhiên thật, cân bằng biến đầu kỳ, sample ratio mismatch, theo dõi thiếu, quyền nhận thông báo hay tác dụng phụ. Ví dụ này chỉ kiểm tra **số học minh họa**.

## 22. SQL mẫu: phân khúc tại snapshot không dùng dữ liệu tương lai

Đoạn sau gần cú pháp PostgreSQL, với các tên bảng giả định:

- `accounts_snapshot`: **một dòng/account** cho mỗi `snapshot_at`, chứa trạng thái tại đúng thời điểm.
- `canonical_product_events`: đã dedup business events, có `event_time` dạng `timestamptz`, `account_id`, `actor_user_id`, `event_name`, `environment`.
- `core_action_completed` chỉ được phát khi backend xác nhận hành động giá trị thành công.

~~~sql
-- Pseudocode khung PostgreSQL:
-- Sử dụng đúng snapshot t0 và history [t0-90d, t0).
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-01 00:00:00+00' AS t0
),
eligible_accounts AS (
    SELECT a.account_id
    FROM accounts_snapshot a
    CROSS JOIN params p
    WHERE a.snapshot_at = p.t0
      AND a.billing_status = 'active_paid'
      AND a.plan_type = 'team'
      AND a.collaboration_allowed = TRUE
      AND a.is_internal = FALSE
      AND a.created_at <= p.t0 - INTERVAL '90 days'
),
core_events AS (
    SELECT
        e.account_id, e.actor_user_id, e.event_time
    FROM canonical_product_events e
    JOIN eligible_accounts a ON a.account_id = e.account_id
    CROSS JOIN params p
    WHERE e.environment = 'prod'
      AND e.event_name = 'core_action_completed'
      AND e.event_time >= p.t0 - INTERVAL '90 days'
      AND e.event_time < p.t0
),
feature_agg AS (
    SELECT
        a.account_id,
        MAX(e.event_time) AS last_core_at,
        COUNT(DISTINCT CASE
            WHEN e.event_time >= p.t0 - INTERVAL '30 days'
                THEN e.actor_user_id
        END) AS contributors_30d
    FROM eligible_accounts a
    CROSS JOIN params p
    LEFT JOIN core_events e ON e.account_id = a.account_id
    GROUP BY a.account_id
),
segmented AS (
    SELECT
        f.account_id,
        f.last_core_at,
        f.contributors_30d,
        CASE
          WHEN f.last_core_at >= p.t0 - INTERVAL '7 days'
           AND f.contributors_30d >= 2 THEN 'A'
          WHEN f.last_core_at >= p.t0 - INTERVAL '7 days'
           AND f.contributors_30d < 2 THEN 'B'
          WHEN f.last_core_at >= p.t0 - INTERVAL '30 days'
            THEN 'C'
          ELSE 'D'
        END AS segment
    FROM feature_agg f
    CROSS JOIN params p
)
SELECT
    segment,
    COUNT(*) AS accounts
FROM segmented
GROUP BY segment
ORDER BY segment;
~~~

**Lưu ý:** query trên giả định `accounts_snapshot` unique theo `(snapshot_at, account_id)`, `canonical_product_events` đã qua dedup và không thiếu dữ liệu. Nếu nguồn `accounts_snapshot` chứa nhiều hàng do phiên bản lịch sử, cần chọn **bản hợp lệ as-of** một cách tường minh; nếu không sẽ nhân số account. Phải kiểm tra `COUNT(*)` của bốn nhóm bằng số eligible accounts, không chỉ tin `CASE` đã tự bảo đảm mọi điều kiện.

### 22.1. Lưu kết quả phân khúc, không chỉ query dashboard

Khi triển khai:

~~~text
segment_snapshots(
  account_id, snapshot_at, segment_id, definition_version,
  days_since_last_core, contributors_30d, qa_status
)

experiment_assignments(
  account_id, experiment_id, assignment_time, arm,
  segment_at_assignment, eligible_at_assignment
)

outcome_events(
  account_id, outcome_time, outcome_type, event_id
)
~~~

Lưu `segment_at_assignment` giúp trả lời “đề xuất có cải thiện kết quả cho **nhóm đã được chọn ban đầu** hay không?”, thay vì vô tình chỉ giữ các account chưa chuyển nhóm sau can thiệp.

## 23. Giám sát hiệu quả và feedback loop

Sau khi nhóm được dùng để gửi thông điệp, hành vi người dùng thay đổi; chính điều đó có thể làm **nhãn nhóm tháng sau khác đi**. Một hệ thống vận hành cần tách:

1. **Hiệu quả phân nhóm:** quy tắc có ổn định, giải thích được và bao phủ đúng không?
2. **Hiệu quả can thiệp:** so với đối chứng, action tạo ra bao nhiêu core outcomes **tăng thêm**?
3. **Chi phí và guardrail:** có tạo nhiều liên hệ, khiếu nại, lỗi hoặc churn về sau không?
4. **Tái sử dụng tri thức:** những giả thuyết nào được xác nhận, bác bỏ hoặc còn thiếu bằng chứng?

### 23.1. Tránh vòng lặp tự củng cố

Nếu chỉ gửi hỗ trợ cho nhóm C và sau đó mô hình học rằng “người nhóm C quay lại nhiều vì thuộc C”, dữ liệu đã chịu ảnh hưởng của **chính sách phân bổ**, không còn phản ánh hành vi tự nhiên đơn thuần.

Cần lưu **assignment/eligibility/exposure**, cân nhắc holdout có kiểm soát và thiết kế đánh giá để tránh mô hình “học” sự khác biệt do chính sách cũ rồi biến nó thành lý do tiếp tục chính sách đó.

### 23.2. Drift của ngưỡng và quy mô nhóm

Theo dõi tỷ trọng A/B/C/D theo snapshot tuần hoặc tháng; nếu D tăng đột biến, kiểm tra:

- Mất sự kiện core action hoặc phiên bản app mới.
- Chu kỳ khách thay đổi do mùa vụ.
- Sản phẩm có tính năng mới làm dịch chuyển sự kiện cốt lõi.
- Billing snapshot có thêm account trả phí không thuộc thị trường cũ.

**Không** tự đổi ngưỡng 30 ngày lên 60 chỉ để giữ kích thước D ổn định. Đó sẽ là **thay đổi metric contract** cần version và giải thích.

## 24. Công bằng, quyền riêng tư và giới hạn của hành động

Một kế hoạch phân khúc có thể ảnh hưởng cách khách hàng được hỗ trợ, tính năng họ thấy và số lần họ bị liên hệ. Do vậy:

- **Thu thập tối thiểu:** chỉ dùng event/feature phục vụ mục đích đã nêu, không thu PII thô trong analytics nếu không cần.
- **Không suy đặc tính nhạy cảm** từ hành vi để cá nhân hóa theo cách xâm phạm quyền riêng tư; tuân thủ pháp luật và chính sách hiện hành.
- **Kiểm soát quyền truy cập:** khác nhau giữa quyền phân tích tổng hợp và quyền xem account cụ thể.
- **Consent theo kênh:** đủ điều kiện phân khúc không có nghĩa được phép gửi email/push/CS call.
- **Tần suất liên hệ:** chống spam, giới hạn số thông điệp và cho phép tắt nhận.
- **Nhóm nhỏ:** hạn chế công bố số chi tiết nếu có nguy cơ tái nhận dạng hay suy ra thông tin qua phép trừ tổng.
- **Tác động không đồng đều:** nếu thay đổi quy trình hỗ trợ hoặc ưu đãi, cần kiểm tra không gây loại trừ không hợp lý cho nhóm khách nào.
- **Chính sách lưu trữ/xóa:** áp dụng vòng đời dữ liệu, không giữ snapshot và event nhận dạng vô hạn.

### 24.1. Một account có thể cần được miễn can thiệp

Các trường hợp ví dụ:

- Người quản trị opt-out thông báo.
- Account có ticket hỗ trợ đang mở hoặc đang giải quyết lỗi nhạy cảm.
- Đã nhận thông điệp tương tự trong thời gian giới hạn.
- Hệ thống dữ liệu đang bị sự cố và nhãn segment chưa tin cậy.

Quy tắc miễn can thiệp **không nên xóa nhãn hành vi gốc**; nó là một lớp **policy eligibility** riêng để bảo đảm triển khai đúng và đánh giá được.

## 25. Bảng bàn giao cho Product, Analytics và vận hành

Một kế hoạch không nên dừng ở bốn hàng segment. Bản bàn giao tối thiểu:

| Hạng mục | Cần ghi rõ |
| --- | --- |
| **Business question** | Tăng mức sử dụng có giá trị của account team trả phí theo hành động phù hợp từng nhóm. |
| **Population** | 2.400 account paid team tồn tại ≥90 ngày tại `2026-12-01T00:00Z`, loại nội bộ/test. |
| **Source** | Account/billing snapshot và canonical backend `core_action_completed`. |
| **Feature windows** | Last core action trong 90 ngày, contributors trong 30 ngày, recent 7/30 ngày. |
| **Definition version** | Ví dụ `segmentation_account_v1`, có lịch thay đổi. |
| **Segment rules** | A/B/C/D, ưu tiên CASE, boundary và unknown xử lý riêng. |
| **Action owners** | Product adoption, onboarding, lifecycle, customer research/CS. |
| **Eligibility** | Consent, contact cap, khả năng cộng tác, tài khoản có ticket mở. |
| **Metrics** | Primary theo nhóm, metric cơ chế, outcome chung và guardrails. |
| **Evaluation** | Randomization/holdout, ITT, SRM, cửa sổ trưởng thành, CI và chi phí. |
| **Quality gate** | Uniqueness, đủ dữ liệu as-of, dedup, đối soát nguồn và nhóm quá nhỏ. |
| **Report as-of** | Snapshot, thời điểm chốt outcome, phụ thuộc ETL, trạng thái QA. |

### 25.1. Ví dụ báo cáo ngắn cho quản lý

> “Tại snapshot giả định **01/12/2026**, quần thể **2.400 tài khoản team đang trả phí và có tuổi đời ≥90 ngày** được chia loại trừ nhau thành: **900 đang cộng tác (37,50%)**, **600 gần đây chủ yếu một người sử dụng (25,00%)**, **540 giảm nhịp 7–29 ngày (22,50%)** và **360 không ghi nhận core action 30 ngày gần nhất (15,00%)**. Đây là **phân khúc mô tả**, chưa chứng minh bất kỳ nhóm nào sắp churn hay cần một loại thông điệp nhất định. Đề xuất kiểm tra onboarding cộng tác cho B, gợi ý quay lại có kiểm soát cho C và nghiên cứu nhu cầu ở D; A cần hỗ trợ theo ngữ cảnh thay vì liên hệ đại trà. Với mỗi hành động, cần chốt primary KPI, guardrail, quyền liên hệ và **thử nghiệm/holdout** để đo tác động tăng thêm trước khi mở rộng.”

Đoạn báo cáo nêu **mẫu số, ý nghĩa nhóm, giới hạn và hành động dự kiến**, thay vì chỉ tô màu một phân khúc “rủi ro cao”.

## 26. Những sai lầm thường gặp

1. **Phân nhóm xong mới nghĩ xem dùng để làm gì**, nên nhãn không phục vụ quyết định.
2. **Chọn số nhóm theo sở thích hoặc thuật toán**, không kiểm tra hành động khác biệt.
3. **Trộn user, account, session và event**, làm tỷ trọng nhóm không cộng về quần thể.
4. **Dùng số lần core action làm số contributors**; một người làm 100 việc vẫn là một contributor.
5. **Gọi nhóm D là churn chắc chắn**, dù chỉ có thông tin không có event 30 ngày.
6. **Gọi nhóm B là “thất bại cộng tác”**, dù một số account hợp lệ chỉ có một người cần dùng.
7. **Coi thiếu event do lỗi tracking là không hoạt động**, đưa nhầm account vào C/D.
8. **Dùng feature sau can thiệp để quyết định nhóm trước can thiệp**, gây leakage.
9. **Thay điều kiện nhóm giữa hai lần báo cáo** nhưng giữ nguyên tên và so như cùng metric.
10. **Bỏ trường hợp biên 7/30 ngày**, gây đếm hai nhóm hoặc bỏ sót.
11. **Lấy tỷ lệ mở email làm KPI cuối**, không đo core action hay giá trị dài hạn.
12. **Chỉ xem tỷ lệ phản hồi của người được gửi**, không có holdout và không có counterfactual.
13. **Gọi tỷ lệ phản hồi treatment 30% là uplift 30%**, bỏ qua control 20%.
14. **Đọc uplift +10 pp thành +10% tương đối**, dù so với control 20% là +50% tương đối.
15. **Dùng tỷ lệ reactivation như lợi nhuận**, bỏ qua chi phí và đóng góp tài chính thực tế.
16. **Áp hiệu ứng ở nhóm C cho nhóm D** mà không xem khác biệt cơ chế/eligibility.
17. **Chỉ báo khách còn thuộc C sau can thiệp**, vô tình loại người đã quay lại khỏi phân tích C.
18. **Gửi thông điệp tới mọi account trong nhóm** dù contact consent, ticket hoặc policy không cho phép.
19. **Đánh đồng xác suất churn cao với uplift cao**, dẫn đến ưu tiên sai khi nguồn lực hạn chế.
20. **Chọn phân khúc cực nhỏ rồi kết luận chắc chắn** từ vài account và hàng chục phép so sánh.
21. **Không kiểm tra drift/sự cố pipeline** trước khi diễn giải thay đổi tỷ trọng nhóm.
22. **Chỉ tìm sự khác biệt trên dashboard** mà không làm nghiên cứu định tính, đối soát và thử nghiệm khi cần chứng minh nguyên nhân.

## 27. Bài tập vận dụng

**Bài 1–15** dùng quần thể **2.400 account** ở snapshot và bốn nhóm A/B/C/D. **Bài 16–20** dùng tình huống độc lập hoặc thử nghiệm giả định đã ghi rõ; không cộng thêm account vào tổng 2.400.

1. Viết lại mục tiêu “hãy chia khách thành bốn nhóm” thành một câu hỏi có **quần thể, hành động và KPI**.
2. Vì sao đơn vị phân khúc chính là **account** chứ không phải số event hoặc user trong ví dụ?
3. Xác định \(t_0\), cửa sổ hành vi 90 ngày và cửa sổ contributors 30 ngày. Vì sao event đúng \(t_0\) không thuộc feature trước quyết định?
4. Viết lại quy tắc A, B, C, D bằng **recency** và **contributors** sao cho loại trừ nhau.
5. Tính tỷ trọng từng nhóm A, B, C, D trên 2.400 account.
6. Tính số/tỷ lệ account có core action trong **7 ngày** và trong **30 ngày** gần nhất.
7. Tính số account **không có core action 7 ngày gần nhất**; tại sao không gọi toàn bộ họ đã churn?
8. Một account có core action gần nhất **6,5 ngày** và **3 contributors** trong 30 ngày thuộc nhóm nào? Nếu chỉ có **1 contributor** thì sao?
9. Một account có core action gần nhất **đúng 7 ngày** và **4 contributors trong 30 ngày** thuộc nhóm nào? Vì sao?
10. Một account có core action gần nhất **đúng 30 ngày** thuộc nhóm nào? Một account không có event quan sát trong 90 ngày thuộc nhóm nào nếu QA đã đạt?
11. Hãy nêu hành động và **primary KPI** phù hợp cho **B và C**; không dùng metric click thay outcome chính.
12. Vì sao `contact_allowed` nên là **eligibility riêng**, không phải điều kiện làm thay đổi tên nhóm A/B/C/D?
13. Nêu bốn lỗi dữ liệu có thể làm số account nhóm D tăng giả.
14. Giải thích khác biệt giữa **phân khúc mô tả**, **phân khúc dự báo** và **phân khúc theo tác động can thiệp**.
15. Một account từ C được gửi gợi ý rồi quay lại hoạt động, chuyển sang B ở snapshot sau. Khi đánh giá thí nghiệm nhóm C phải dùng nhãn nào làm baseline?
16. **Tình huống thí nghiệm giả định ở mục 15:** control 54/270, treatment 81/270. Tính từng tỷ lệ, chênh điểm phần trăm và uplift tương đối.
17. **Tình huống chi phí giả định ở mục 15:** giá 3.000 VND/treatment account. Tính chi phí 270 account, số reactivations tăng thêm ước lượng và chi phí trên một kết quả tăng thêm. Vì sao chưa phải lợi nhuận?
18. **Tình huống độc lập:** 100 tài khoản thuộc phân khúc hành vi C nhưng 25 account không được phép nhận email theo chính sách. Số account **thuộc C** là bao nhiêu; số account **có thể gửi email** tối đa là bao nhiêu nếu không có điều kiện khác?
19. **Tình huống độc lập:** một account có 12 core actions trong tuần nhưng tất cả do cùng một `actor_user_id`. Có bao nhiêu contributors? Vì sao không thuộc A nếu recent <7 ngày?
20. Viết một đoạn báo cáo 4–6 câu nêu **mục tiêu, quy mô bốn nhóm, hành động ưu tiên, giới hạn và cách đo tác động**.

### Tự đối chiếu

1. Ví dụ: “Tại snapshot 01/12/2026, với account team trả phí tuổi đời ≥90 ngày, nhóm nào cần hướng dẫn cộng tác hoặc hỗ trợ quay lại để **tăng core activity có ý nghĩa trong kỳ tiếp theo**, và đo được tác động bằng đối chứng cùng guardrail?”
2. Một account có nhiều thành viên/event, nhưng sản phẩm trả phí và hành động quản trị triển khai theo account; dùng `account_id` duy nhất để tránh nhân người dùng thành nhiều khách.
3. \(t_0\) là **01/12/2026 00:00 UTC**. Cửa sổ 90 ngày: **[02/09,01/12)**; contributors: **[01/11,01/12)** theo UTC. Event đúng \(t_0\) là ở **sau mốc chụp**, phải loại để tránh leakage.
4. **A:** recency <7, contributors ≥2. **B:** recency <7, contributors <2. **C:** 7≤recency<30. **D:** recency≥30 hoặc không ghi nhận event trong cửa sổ 90 ngày khi dữ liệu hợp lệ.
5. A \(900/2400=\boxed{37,50\%}\), B \(600/2400=\boxed{25,00\%}\), C \(540/2400=\boxed{22,50\%}\), D \(360/2400=\boxed{15,00\%}\); tổng 100%.
6. Trong 7 ngày: **A+B = 1.500/2.400 = 62,50%**. Trong 30 ngày: **A+B+C = 2.040/2.400 = 85,00%**.
7. **C+D = 900/2.400 = 37,50%**. Không ghi nhận hoạt động 7 ngày **không đồng nghĩa** đã hủy gói, không gia hạn hoặc không có nhu cầu theo chu kỳ dài.
8. Recent 6,5<7 và 3 contributors ⇒ **A**; nếu 1 contributor ⇒ **B**.
9. Recent **đúng 7** không thuộc `<7`, vẫn `<30` ⇒ **C** theo hợp đồng thời gian nửa mở, bất kể 4 contributors.
10. Recency đúng **30** ⇒ **D**. Không ghi nhận event trong 90 ngày sau QA ⇒ **D**, nhưng không được gọi “chưa bao giờ dùng”.
11. **B:** onboarding mời/cộng tác theo ngữ cảnh; KPI **≥2 contributors hoàn thành core action trong 21 ngày** / account phân bổ đủ điều kiện. **C:** gợi ý quay lại có consent; KPI **≥1 core action trong 14 ngày** / account được phân bổ đủ điều kiện. Guardrail gồm spam/complaint và chất lượng hoạt động.
12. Segment phản ánh **hành vi tại t0**; contact consent phản ánh **quyền triển khai** theo kênh. Một account B opt-out vẫn thuộc B để không tạo thiên lệch thành phần khi đánh giá.
13. Ví dụ: backend ngừng phát `core_action_completed`; timestamp/timezone sai; event đến muộn chưa backfill; account identity thiếu `account_id`; schema version thay đổi; pipeline lọc nhầm platform.
14. **Mô tả:** trạng thái nhóm hiện có. **Dự báo:** rủi ro/outcome tương lai theo dữ liệu trước quyết định. **Tác động:** nhóm nào nhận lợi ích tăng thêm do can thiệp, cần so với counterfactual hoặc thiết kế phù hợp.
15. Dùng **nhãn C tại \(t_0\)** trong ITT và báo kết quả cho tập account được phân bổ khi còn là C. Chuyển B là **outcome/di chuyển nhóm**, không thay nhãn baseline.
16. Control \(54/270=\boxed{20,00\%}\), treatment \(81/270=\boxed{30,00\%}\). Chênh **+10,00 điểm phần trăm**; uplift tương đối \(10/20=\boxed{+50,00\%}\). Khoảng Wald 95% minh họa khoảng **[+2,74;+17,26] pp** theo giả định account độc lập.
17. Chi phí \(270\times3000=\boxed{810.000\text{ VND}}\). Số tăng thêm \(81-270(54/270)=\boxed{27}\). Chi phí trên incremental reactivation \(810000/27=\boxed{30.000\text{ VND}}\). Chưa biết giá trị tăng thêm hay tác dụng phụ nên **chưa phải lợi nhuận**.
18. **100** account vẫn thuộc phân khúc C; số account được phép gửi email tối đa **75** nếu chỉ có 25 account opt-out và không còn điều kiện hạn chế nào khác.
19. Chỉ **1 contributor** vì `COUNT(DISTINCT actor_user_id)=1`; với recent <7, account thuộc **B**, không phải A dù có 12 event.
20. Ví dụ: “Trong snapshot giả định **2.400 tài khoản team đang trả phí**, có **900 account A (37,50%)**, **600 B (25,00%)**, **540 C (22,50%)** và **360 D (15,00%)**. Mục tiêu là tăng hoạt động cốt lõi có giá trị và hợp tác thực sự, không tăng click bề mặt. Đề xuất hỗ trợ cộng tác ở B, thử gợi ý quay lại cho C, nghiên cứu nguyên nhân của D và giới thiệu tính năng nâng cao có ngữ cảnh cho A. Các nhóm chỉ mô tả hành vi tại 01/12/2026, không chứng minh churn hay hiệu ứng của thông điệp. Cần kiểm tra chất lượng data, consent, ngân sách và đo **primary KPI với holdout/A/B cùng guardrail** trước khi mở rộng.”

## Ghi nhớ

**Phân khúc hữu ích phải dẫn tới một quyết định có thể kiểm chứng.** Bắt đầu từ mục tiêu kinh doanh, khóa **quần thể và grain**, dùng feature **đã biết tại thời điểm phân bổ**, định nghĩa nhóm **rõ, bao phủ và không chồng lấn**, rồi gắn **hành động, KPI, owner và guardrail** cho từng nhóm. Trong ví dụ **2.400 tài khoản**, bốn nhóm A/B/C/D lần lượt có **900/600/540/360 account**, nhưng đây chỉ là **nhãn mô tả tại snapshot**, không phải lời tiên tri về churn hoặc bằng chứng nhóm nào sẽ hưởng lợi từ can thiệp. Khi quyết định triển khai, hãy tách **membership khỏi quyền được liên hệ**, tránh **outcome leakage**, lưu nhãn tại \(t_0\), dùng **đối chứng để đo tác động tăng thêm** và luôn kiểm soát chi phí, chất lượng hành vi, tính công bằng và quyền riêng tư.
