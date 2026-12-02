# Dùng dữ liệu ẩn danh cho phân tích

Phân tích dữ liệu giúp tổ chức hiểu hành vi sử dụng sản phẩm, đo lường chất lượng dịch vụ và đưa ra quyết định. Tuy nhiên, báo cáo phân tích thường không cần biết **một người cụ thể là ai**. Dùng dữ liệu đã được ẩn danh phù hợp có thể đáp ứng nhu cầu đó, đồng thời giảm lượng dữ liệu cá nhân mà nhà phân tích, đối tác hoặc hệ thống báo cáo được tiếp cận.

Trong thực hành bảo vệ quyền riêng tư, mục tiêu không đơn thuần là xóa tên và số điện thoại. Cần thiết kế đầu ra phân tích theo mục đích sử dụng, hạn chế khả năng nhận ra một cá nhân, liên kết các bản ghi về cùng cá nhân hoặc suy luận thông tin riêng tư từ kết quả. Đây là một ứng dụng của **Privacy by Design** xuyên suốt vòng đời dữ liệu: thu thập tối thiểu, phân quyền, xử lý, chia sẻ, lưu giữ và xóa đúng hạn.

Sau bài học, người học có thể:

- Phân biệt dữ liệu đã loại định danh trực tiếp, dữ liệu giả danh và dữ liệu được đánh giá là ẩn danh trong một bối cảnh sử dụng cụ thể.
- Chọn mức tổng hợp, kỹ thuật giảm khả năng tái nhận dạng và cách kiểm tra rủi ro phù hợp với câu hỏi phân tích.
- Thiết kế một luồng phân tích và xuất báo cáo không để lộ dữ liệu cá nhân ở mức bản ghi.
- Nhận diện giới hạn của ẩn danh hóa, đặc biệt khi chia sẻ kết quả cho bên thứ ba hoặc cho phép truy vấn lặp lại.

## 1. Hiểu đúng “dữ liệu ẩn danh” trong phân tích

**Dữ liệu cá nhân gốc** có thể chứa định danh trực tiếp như tên, email, số điện thoại, mã khách hàng, và cả các thuộc tính gián tiếp như vị trí, thời điểm hoạt động, thiết bị hoặc lịch sử giao dịch. Kết hợp nhiều thuộc tính gián tiếp đôi khi đủ để xác định một người dù đã xóa tên.

**Giả danh hóa (pseudonymization)** thay thông tin nhận dạng bằng mã thay thế, chẳng hạn đổi `user_id` thành `subject_token`. Nếu vẫn tồn tại bảng ánh xạ, khóa giải mã, khả năng liên kết nhiều sự kiện của một người hoặc nguồn dữ liệu bổ sung đủ để nhận ra người đó, tập dữ liệu vẫn có rủi ro về quyền riêng tư và thường cần được quản lý như dữ liệu cá nhân.

**Ẩn danh hóa (anonymization)** hướng tới việc một cá nhân không còn có thể được nhận dạng bằng các phương tiện có khả năng được sử dụng một cách hợp lý trong bối cảnh cụ thể. Đây là kết quả phải **đánh giá và kiểm chứng**, không phải nhãn tự động có được sau khi chạy một hàm xóa cột hoặc băm định danh. Khả năng liên kết với dữ liệu mới, thay đổi công nghệ và phạm vi công bố có thể làm mức rủi ro thay đổi theo thời gian.

| Dạng dữ liệu | Ví dụ | Khả năng dùng cho phân tích | Lưu ý quyền riêng tư |
| --- | --- | --- | --- |
| Dữ liệu gốc | Từng sự kiện có email, thời điểm và vị trí chính xác | Phân tích chi tiết nhất | Hạn chế quyền truy cập, mục đích, thời gian lưu và phạm vi sử dụng |
| Dữ liệu giả danh | Sự kiện có `subject_token`, bỏ email nhưng vẫn giữ lịch sử từng người | Phân tích chuỗi hành vi, cohort, hành trình người dùng | Có thể liên kết các sự kiện; bảo vệ khóa, bảng ánh xạ và thuộc tính phụ trợ |
| Dữ liệu tổng hợp | Số người dùng hoạt động theo tháng và vùng lớn | Dashboard, so sánh xu hướng, lập kế hoạch | Nhóm nhỏ, bảng chéo và truy vấn chồng lấn vẫn có thể làm lộ người |
| Dữ liệu đã được đánh giá ẩn danh | Đầu ra được giảm độ chi tiết và kiểm tra rủi ro theo cách sử dụng dự kiến | Phân tích hoặc chia sẻ trong phạm vi đã đánh giá | Không mặc định an toàn với mọi nguồn dữ liệu, mọi đối tượng hoặc mọi thời điểm |

**Ví dụ phản chứng:** thay `nguyen.a@example.com` bằng `8f3a...` không làm dòng dữ liệu chứa “đến một cơ sở y tế vào 09:13 tại địa chỉ cụ thể” trở nên ẩn danh. Một người biết lịch trình hoặc có dữ liệu vị trí bên ngoài vẫn có thể ghép nối để nhận ra chủ thể. Băm email không có cơ chế phù hợp cũng có thể bị dò bằng danh sách email phổ biến; mã băm ổn định còn cho phép theo dõi cùng một người giữa các bảng.

## 2. Bắt đầu từ câu hỏi phân tích, không bắt đầu từ bảng dữ liệu

Trước khi tạo tập dữ liệu cho nhà phân tích, hãy mô tả **quyết định cần đưa ra** và **chỉ số tối thiểu** đủ để trả lời. Ví dụ:

> “Chúng ta cần biết số người dùng hoạt động mỗi tháng theo vùng lớn để phân bổ năng lực vận hành.”

Câu hỏi này thường không yêu cầu email, số điện thoại, tọa độ GPS, thời điểm từng giây, hồ sơ mua hàng của từng cá nhân hoặc định danh ổn định xuyên nhiều tháng. Đầu ra có thể chỉ cần ba trường: `month`, `region`, `active_users`.

Một bản thiết kế đầu ra tốt nên ghi rõ:

1. **Mục đích và căn cứ xử lý phù hợp:** dùng dữ liệu để trả lời câu hỏi nào, ai được phép dùng, có phù hợp với thông báo quyền riêng tư và kỳ vọng của chủ thể không? Ẩn danh hóa về sau không tự động hợp thức hóa việc thu thập hoặc xử lý ban đầu.
2. **Đơn vị đo:** người dùng duy nhất, phiên truy cập, giao dịch hay thiết bị? Không đồng nhất “số sự kiện” với “số người”.
3. **Độ chi tiết thực sự cần:** tháng thay vì giây; vùng lớn thay vì địa chỉ; nhóm tuổi thay vì ngày sinh; số lượng thay vì từng bản ghi.
4. **Đối tượng nhận:** nhân viên nội bộ, nhà cung cấp xử lý, đối tác nghiên cứu hay công chúng? Phạm vi tiếp cận càng rộng, đánh giá rủi ro và kiểm soát đầu ra càng cần chặt.
5. **Thời hạn:** dữ liệu nguồn, dữ liệu trung gian, kết quả và bản sao lưu cần được lưu bao lâu, xóa hoặc tổng hợp lại khi nào?

Nếu mục tiêu thực sự cần chuỗi hành vi của từng người, có thể cần sử dụng **dữ liệu giả danh trong môi trường kiểm soát**, thay vì tuyên bố đã ẩn danh. Đối với thống kê tổng thể, ưu tiên tổng hợp càng sớm càng tốt.

## 3. Các kỹ thuật tạo đầu ra phù hợp cho phân tích

Không có kỹ thuật đơn lẻ nào bảo đảm an toàn trong mọi trường hợp. Thông thường phải kết hợp nhiều kỹ thuật và đánh giá lại sau khi kết hợp.

| Kỹ thuật | Cách áp dụng | Giá trị phân tích | Giới hạn cần kiểm tra |
| --- | --- | --- | --- |
| **Loại bỏ trường** | Không đưa email, số điện thoại, địa chỉ chi tiết, thiết bị ID vào tập phân tích | Giảm dữ liệu không cần thiết | Thuộc tính còn lại vẫn có thể nhận dạng gián tiếp |
| **Tổng hợp (aggregation)** | Đếm số người theo tháng/vùng thay cho xuất từng sự kiện | Phù hợp với KPI và xu hướng | Nhóm quá nhỏ, bảng tổng và bảng con có thể tiết lộ số liệu bị ẩn |
| **Khái quát hóa (generalization)** | Ngày → tháng; tuổi chính xác → khoảng tuổi; phường → vùng lớn | Giữ khả năng so sánh theo phân khúc | Kết hợp các thuộc tính vẫn có thể tạo tổ hợp hiếm |
| **Ẩn/gộp nhóm nhỏ (suppression)** | Không phát hành ô có ít đối tượng; gộp nhóm hiếm vào nhóm lớn hơn khi phù hợp | Giảm rủi ro lộ một người hoặc nhóm nhỏ | Có thể suy ra ô bị ẩn từ tổng, tỷ lệ hoặc bảng xuất khác |
| **Làm nhiễu có kiểm soát** | Điều chỉnh số liệu thống kê theo cơ chế và sai số được thiết kế | Hỗ trợ phát hành số liệu ở quy mô lớn | Nhiễu tùy ý không đồng nghĩa có bảo đảm quyền riêng tư |
| **Differential Privacy (DP)** | Cơ chế truy vấn/phát hành có giới hạn đóng góp, độ nhạy và ngân sách riêng tư | Có thể định lượng một bảo đảm riêng tư cho cơ chế đã thiết kế | Cần quản lý truy vấn lặp, ngân sách và sai số; không thể chỉ thêm nhiễu rồi gọi là DP |
| **Dữ liệu tổng hợp mô phỏng (synthetic data)** | Sinh tập dữ liệu giả để thử nghiệm hoặc khám phá mẫu hình | Giảm nhu cầu cấp bản ghi gốc cho người thử nghiệm | Mô hình có thể ghi nhớ hoặc làm lộ dữ liệu huấn luyện; phải đánh giá rò rỉ |

### 3.1. k-anonymity và các thước đo liên quan

**k-anonymity** kiểm tra liệu mỗi tổ hợp giá trị của các thuộc tính gần định danh (*quasi-identifiers*, ví dụ nhóm tuổi + vùng + nghề) có xuất hiện ở ít nhất `k` bản ghi tương ứng hay không. Khi áp dụng ở cấp người, phải tránh tính nhiều bản ghi của cùng một người như nhiều chủ thể khác nhau.

Ví dụ, sau khi chia tuổi thành nhóm và địa chỉ thành vùng, tổ hợp `30–39 tuổi + vùng Tây + nghề hiếm` chỉ còn một người. Dù không có tên, người đó vẫn nổi bật. Có thể cần gộp nghề, tăng độ rộng nhóm tuổi hoặc không công bố lát cắt này.

Tuy nhiên, **k-anonymity không bảo đảm bí mật thuộc tính nhạy cảm**: nếu mọi người trong cùng nhóm đều có một chẩn đoán hoặc một đặc tính riêng tư giống nhau, có thể suy ra thông tin đó dù không xác định chính xác ai là bản ghi nào. Các ý tưởng như *l-diversity* và *t-closeness* nhằm kiểm tra thêm sự đa dạng hoặc phân bố thuộc tính nhạy cảm, nhưng cũng không tạo ra bảo đảm tuyệt đối trước dữ liệu phụ trợ và truy vấn mới.

**Lưu ý:** quy tắc “chỉ xuất nhóm có từ 20 người” trong một dashboard là biện pháp chặn nhóm nhỏ; nó **không tự chứng minh** tập dữ liệu đạt k-anonymity hay đã được ẩn danh.

### 3.2. Khi nào cân nhắc Differential Privacy?

Nếu nhiều người dùng hoặc đối tác được gửi hàng loạt truy vấn thống kê, chặn nhóm nhỏ đơn thuần có thể không đủ. Họ có thể thay đổi từng điều kiện lọc, lấy hiệu giữa hai lần trả kết quả và suy ra thông tin của một cá nhân.

Differential Privacy cung cấp một khuôn khổ thiết kế cơ chế phân tích sao cho kết quả khó thay đổi đáng kể khi dữ liệu của một người được thêm vào hoặc bỏ ra, theo thông số bảo đảm đã chọn. Để áp dụng đúng cần xác định **đơn vị bảo vệ là một người**, giới hạn đóng góp của mỗi người, tính độ nhạy của truy vấn, chọn cơ chế nhiễu phù hợp, quản lý ngân sách riêng tư và xử lý các lượt truy vấn lặp. Tham số riêng tư nhỏ hơn thường cho mức bảo vệ mạnh hơn nhưng sai số lớn hơn; cần kiểm tra độ chính xác còn đủ cho quyết định kinh doanh không.

Không nên tự viết một hàm cộng/trừ số ngẫu nhiên vào mọi ô rồi khẳng định “đã bảo vệ bằng DP”. Nếu cần cơ chế này trong hệ thống vận hành, nên dùng triển khai đã được xem xét chuyên môn và thử nghiệm cả quyền riêng tư lẫn tính hữu ích.

## 4. Ví dụ xuyên suốt: báo cáo người dùng hoạt động theo tháng

Giả sử một nền tảng muốn đánh giá nhu cầu sử dụng theo vùng để bố trí hạ tầng. Bảng sự kiện nguồn được quản lý trong vùng dữ liệu hạn chế truy cập:

| Trường dữ liệu nguồn (minh họa) | Có cần đưa vào báo cáo không? | Lý do |
| --- | --- | --- |
| `person_id` | Không; chỉ dùng tạm để đếm người duy nhất | Chứa liên kết theo người |
| `occurred_at` | Không ở dạng thời gian chính xác; chuyển thành tháng | Phân tích chỉ cần xu hướng tháng |
| `macro_region` | Có, ở cấp vùng lớn | Cần cho quyết định bố trí hạ tầng |
| `gps_location` | Không | Vị trí chi tiết không phục vụ mục tiêu |
| `device_id`, `email` | Không | Không cần để tạo chỉ số |
| `event_type`, `event_metadata` | Không với câu hỏi này | Có thể chứa nhiều thông tin hành vi ngoài mục đích |

Luồng xử lý khuyến nghị:

```mermaid
flowchart LR
    A[Kho sự kiện có định danh<br/>Truy cập hạn chế] --> B[Chọn mục đích và trường tối thiểu]
    B --> C[Chuẩn hóa tháng và vùng]
    C --> D[Đếm người duy nhất trong vùng xử lý an toàn]
    D --> E[Kiểm tra nhóm nhỏ và suy diễn từ bảng liên quan]
    E --> F[Đánh giá rủi ro và phê duyệt phát hành]
    F --> G[Chỉ xuất báo cáo tổng hợp]
```

Ví dụ SQL **minh họa cho PostgreSQL** (chạy bên trong môi trường phân tích được phân quyền, trên dữ liệu nguồn đã có căn cứ xử lý phù hợp):

```sql
-- Mỗi người được gắn với vùng ở sự kiện gần nhất trong từng tháng.
-- Bảng events_private và các bản ghi trung gian không được xuất ra ngoài.
WITH user_month AS (
    SELECT DISTINCT ON (
        date_trunc('month', occurred_at)::date,
        person_id
    )
        date_trunc('month', occurred_at)::date AS report_month,
        person_id,
        macro_region
    FROM events_private
    WHERE occurred_at >= DATE '2026-01-01'
      AND occurred_at <  DATE '2027-01-01'
      AND macro_region IS NOT NULL
    ORDER BY
        date_trunc('month', occurred_at)::date,
        person_id,
        occurred_at DESC
), monthly_counts AS (
    SELECT report_month, macro_region, COUNT(*) AS active_users
    FROM user_month
    GROUP BY report_month, macro_region
)
SELECT report_month, macro_region, active_users
FROM monthly_counts
WHERE active_users >= 20
ORDER BY report_month, macro_region;
```

Đầu ra ví dụ:

| report_month | macro_region | active_users |
| --- | --- | ---: |
| 2026-10-01 | Vùng Bắc | 5.820 |
| 2026-10-01 | Vùng Nam | 7.410 |
| 2026-11-01 | Vùng Bắc | 5.970 |

*Số liệu trong bảng chỉ để minh họa, không đại diện dữ liệu thực.* Truy vấn giữ `person_id` trong phần tính toán nội bộ vì cần đếm người duy nhất, nhưng **không xuất** trường đó ở kết quả. Nếu hoạt động của một người trải qua nhiều vùng trong tháng, quy tắc lấy vùng ở sự kiện gần nhất phải được ghi rõ để tránh tính trùng. Trong trường hợp không cần phân vùng, có thể bỏ luôn `macro_region` để giảm mức chi tiết.

Truy vấn SQL trên chỉ minh họa **bước tổng hợp và lọc nhóm nhỏ**. Nó **chưa đủ** để tuyên bố kết quả ẩn danh: cần xem thêm tổng số được công bố, những bảng khác có thể truy cập, phân bố các nhóm hiếm, yêu cầu truy vấn lặp và kiến thức bên ngoài của người nhận. Không nên dùng nguyên một câu `HAVING COUNT(*) >= 20` như chứng nhận an toàn tự động.

### Tình huống: ô bị ẩn vẫn có thể bị suy ra

Giả sử báo cáo công bố `Vùng A = 120 người` và `Tổng cộng = 125 người`, trong khi giấu `Vùng B` vì có ít hơn 20 người. Bất kỳ người đọc nào cũng tính được `Vùng B = 125 - 120 = 5`. Nếu chỉ có một nhóm người rất cụ thể trong vùng đó, thông tin có thể nhạy cảm.

Đây là **suy diễn qua phép trừ (differencing)**. Các biện pháp xử lý có thể gồm ẩn cả ô bổ sung (*complementary suppression*), gộp vùng, giảm số bảng chồng lấn được phát hành, hoặc sử dụng cơ chế thống kê có bảo đảm riêng tư phù hợp. Cần đánh giá **toàn bộ tập kết quả mà người nhận có thể kết hợp**, không chỉ từng ô độc lập.

## 5. Kiểm tra rủi ro tái nhận dạng trước khi dùng hoặc chia sẻ

Việc đánh giá phải dựa trên dữ liệu, đối tượng nhận, nguồn dữ liệu phụ trợ có thể tiếp cận và tác động nếu bị nhận dạng. Có thể dùng những câu hỏi sau để rà soát:

| Kiểu rủi ro | Câu hỏi kiểm tra | Ví dụ tình huống |
| --- | --- | --- |
| **Nhận diện cá thể (singling out)** | Có bản ghi, nhóm hoặc tổ hợp thuộc tính duy nhất không? | Một nhân viên ở độ tuổi rất cao trong một chi nhánh nhỏ |
| **Liên kết (linkability)** | Có thể nối bảng này với bảng khác bằng thời gian, vùng, thiết bị, mã ổn định hay thuộc tính khác không? | Ghép báo cáo vị trí với lịch đăng sự kiện công khai |
| **Suy luận (inference)** | Có thể suy ra một thuộc tính nhạy cảm từ nhóm hoặc từ các báo cáo chồng lấn không? | Mọi người trong nhóm hiếm đều có cùng tình trạng sức khỏe |
| **Truy vấn thích nghi** | Người dùng có thể lặp lại truy vấn với điều kiện lọc thay đổi chút ít không? | So số đếm “toàn nhóm” và “nhóm trừ một người” |
| **Thay đổi bối cảnh** | Nếu báo cáo được công bố rộng hơn hoặc có tập dữ liệu mới, rủi ro có tăng không? | Đối tác nhận cả bảng tổng hợp lẫn bản đồ hoạt động chi tiết |

Một quy trình kiểm định thực tế thường gồm các bước:

1. **Kiểm tra trường và độ hạt:** liệt kê định danh trực tiếp, gần định danh, thuộc tính nhạy cảm và tổ hợp có thể nhận dạng.
2. **Thử nhóm hiếm:** thống kê các nhóm cực nhỏ, giá trị ngoại lệ, nhóm có tính đồng nhất cao; tính ở cấp người khi mục tiêu là bảo vệ cá nhân.
3. **Thử ghép nối và suy diễn:** đặt mình vào vai người nhận với các thông tin bên ngoài hợp lý; thử suy ra ô bị ẩn từ tổng, tỷ lệ, hoặc phiên bản báo cáo khác.
4. **Đánh giá độ hữu ích:** so sai số và mức mất thông tin với yêu cầu phân tích. Nếu nhóm bị gộp hoặc ẩn làm báo cáo sai lệch, hãy điều chỉnh câu hỏi hoặc chọn môi trường phân tích kiểm soát hơn.
5. **Phê duyệt theo phạm vi sử dụng:** ghi nhận giả định, rủi ro còn lại, người phê duyệt và những bên được phép nhận. Với hoạt động xử lý có rủi ro cao, cân nhắc đánh giá tác động quyền riêng tư theo quy định và quy trình áp dụng.
6. **Đánh giá lại khi thay đổi:** thêm chiều phân tích, công bố thêm bảng, mở API truy vấn hoặc chia sẻ cho đối tác mới đều có thể làm thay đổi mức rủi ro.

Một báo cáo “an toàn để xem trong nhóm nội bộ” chưa chắc đủ an toàn để đăng công khai. Cùng một bảng, quyền truy cập và dữ liệu phụ trợ của người nhận khác nhau có thể dẫn đến kết luận khác nhau.

## 6. Quản trị dữ liệu trong toàn bộ vòng đời phân tích

Việc dùng dữ liệu ẩn danh có ý nghĩa nhất khi được gắn với các điểm kiểm soát vận hành, thay vì chỉ thực hiện một bước xử lý kỹ thuật cuối cùng.

### Trước khi phân tích

- **Xác định mục đích rõ ràng và thông báo minh bạch:** giải thích phạm vi thu thập, mục đích phân tích và chia sẻ phù hợp; chỉ sử dụng dữ liệu cho mục đích và căn cứ xử lý cho phép.
- **Giảm thu thập ngay từ đầu:** không thu dữ liệu định vị chính xác hoặc định danh thiết bị nếu chỉ cần tổng số theo khu vực.
- **Phân quyền theo vai trò:** chỉ nhóm xử lý cần thiết được đọc dữ liệu nguồn; nhà phân tích thông thường dùng bảng tổng hợp hoặc môi trường có kiểm soát.

### Trong quá trình xử lý

- **Tách vùng dữ liệu:** dữ liệu gốc và bảng ánh xạ giả danh đặt trong vùng bảo vệ riêng; hạn chế sao chép sang notebook, log, tệp CSV hoặc công cụ cộng tác.
- **Kiểm soát truy vấn:** áp dụng giới hạn điều kiện lọc, mức chi tiết và số lần xuất; ghi log hoạt động phù hợp với quy định bảo vệ dữ liệu.
- **Quản lý tài liệu và phiên bản:** ghi mục đích, định nghĩa chỉ số, kỹ thuật xử lý, ngưỡng chặn nhóm nhỏ, thời điểm phát hành và bộ phận chịu trách nhiệm.
- **Bảo vệ dữ liệu trung gian:** CTE, bảng tạm, cache và bản xuất thử có thể vẫn chứa dữ liệu cá nhân. Quy định rõ quyền truy cập và thời điểm dọn dẹp.

### Khi chia sẻ và sau khi sử dụng

- **Kiểm tra lại phạm vi phát hành:** xuất đúng trường đã phê duyệt, gỡ các cột ẩn, metadata, tab phụ hoặc tệp nguồn đính kèm. Đối tác không mặc nhiên được nhận dữ liệu ở mức cá nhân.
- **Giới hạn tái sử dụng:** thỏa thuận hoặc quy định nội bộ nên xác định mục đích, quyền truy cập, việc kết hợp với nguồn khác, lưu giữ và xóa dữ liệu theo phạm vi áp dụng.
- **Lưu giữ và xóa đúng hạn:** dữ liệu gốc, bảng giả danh, bảng trung gian và báo cáo có lịch lưu riêng. Không giữ dữ liệu chi tiết vô thời hạn chỉ vì báo cáo cuối là số tổng.
- **Rà soát quyền của chủ thể dữ liệu:** xử lý yêu cầu truy cập, chỉnh sửa, xóa hoặc các quyền khác đối với dữ liệu còn nhận dạng được theo quy định áp dụng. Khả năng thực hiện một yêu cầu trên dữ liệu đã thực sự ẩn danh có thể khác với dữ liệu gốc hoặc giả danh; không lấy việc “đã băm” làm lý do bỏ qua yêu cầu.
- **Giám sát thay đổi rủi ro:** khi thêm nguồn bên ngoài, đổi phạm vi chia sẻ hoặc phát hiện phương pháp tái nhận dạng mới, đánh giá và điều chỉnh biện pháp bảo vệ.

## 7. Chọn cách phân tích theo nhu cầu

| Nhu cầu | Hướng xử lý thường phù hợp | Điều cần quyết định thêm |
| --- | --- | --- |
| Dashboard KPI hàng tháng | Đầu ra tổng hợp ít chiều, kiểm tra nhóm nhỏ và bảng liên quan | Ngưỡng công bố, quyền xem từng lát cắt |
| Phân tích hành trình người dùng | Dữ liệu giả danh trong môi trường bảo mật, giới hạn lưu giữ | Ai được truy cập mã ổn định, khi nào xóa bảng liên kết |
| Chia sẻ số liệu cho đối tác | Báo cáo tổng hợp được đánh giá rủi ro theo bối cảnh nhận; cân nhắc DP nếu có nhiều truy vấn | Có được ghép với dữ liệu khác hoặc công bố lại không |
| Mở tập dữ liệu nghiên cứu | Đánh giá riêng khả năng liên kết, tính nhạy cảm, nhóm hiếm, mô hình truy cập | Công khai hoàn toàn hay cấp quyền qua môi trường an toàn |
| Tạo dữ liệu thử nghiệm | Dữ liệu giả lập/synthetic được kiểm tra rò rỉ, hoặc bộ dữ liệu tạo thủ công | Độ giống dữ liệu thực cần đến đâu, có ghi nhớ bản ghi gốc không |

Nếu dữ liệu ở mức bản ghi vẫn cần cho mô hình hoặc nghiên cứu, có thể chọn **môi trường truy cập kiểm soát** và chỉ đưa kết quả được kiểm tra ra ngoài. Mức chi tiết cần thiết cho phân tích không nhất thiết phải trở thành mức chi tiết được chia sẻ.

## 8. Những sai lầm thường gặp

**“Đã xóa cột tên nên đã ẩn danh.”** Địa điểm, thời gian, tuổi chính xác hoặc chuỗi hành vi có thể đủ để nhận dạng gián tiếp. Cần rà soát tổ hợp thuộc tính và dữ liệu phụ trợ.

**“Đổi mã người dùng bằng hash là đủ.”** Hash ổn định vẫn cho phép nối lịch sử; dữ liệu đầu vào dự đoán được có thể bị dò. Đây thường chỉ là bước giảm lộ định danh trực tiếp, không phải bằng chứng ẩn danh.

**“Chỉ xuất số đếm nên không có rủi ro.”** Ô ít người, số tổng và nhiều lát cắt chồng nhau có thể tiết lộ thông tin. Kiểm tra cả hệ thống báo cáo và khả năng truy vấn lặp.

**“Đã có ngưỡng 20 thì mọi báo cáo đều an toàn.”** Ngưỡng này có thể hữu ích nhưng không giải quyết hết suy luận thuộc tính, phép trừ hoặc các nguồn dữ liệu bổ sung.

**“Dữ liệu tổng hợp mô phỏng luôn vô hại.”** Mô hình sinh có thể tái hiện bản ghi huấn luyện; vẫn cần đánh giá memorization, membership inference và khả năng ghép nối.

**“Ẩn danh hóa giúp bỏ qua quản trị dữ liệu.”** Việc thu thập ban đầu, xử lý trung gian, chia sẻ, lưu giữ và quyền của chủ thể đối với dữ liệu còn nhận dạng được vẫn phải được quản lý phù hợp.

## 9. Danh sách kiểm tra trước khi phát hành báo cáo

Hãy yêu cầu chủ sở hữu dữ liệu và người phụ trách phân tích trả lời được những câu hỏi dưới đây trước khi đánh dấu một đầu ra là đã được đánh giá phù hợp:

- [ ] Mục đích, đối tượng nhận và căn cứ xử lý được xác định; kết quả chỉ chứa các chỉ số và chiều phân tích cần thiết.
- [ ] Định danh trực tiếp và các trường chi tiết không cần thiết đã bị loại khỏi đầu ra; dữ liệu nguồn vẫn được kiểm soát.
- [ ] Đã kiểm tra tổ hợp thuộc tính hiếm, nhóm ít người, ngoại lệ và thuộc tính nhạy cảm.
- [ ] Đã kiểm tra rủi ro liên kết với dữ liệu khác, suy luận từ bảng tổng và các báo cáo chồng lấn.
- [ ] Nếu cho phép lọc hoặc truy vấn lặp, đã có biện pháp kiểm soát thích hợp và xem xét mức rủi ro tích lũy.
- [ ] Đã đánh giá sai số, nhóm bị gộp/ẩn và ảnh hưởng của chúng tới kết luận phân tích.
- [ ] Phạm vi chia sẻ, phân quyền, thời gian lưu, thời điểm xóa và trách nhiệm phê duyệt đã được ghi nhận.
- [ ] Có điều kiện đánh giá lại khi dữ liệu, người nhận hoặc hình thức phát hành thay đổi.

**Thông điệp cốt lõi:** để dùng dữ liệu ẩn danh cho phân tích, hãy thiết kế từ **câu hỏi cần trả lời**, tạo **đầu ra tối thiểu**, kết hợp các kỹ thuật giảm khả năng nhận dạng, rồi **đánh giá rủi ro trong đúng bối cảnh chia sẻ**. Những bước đó giúp tận dụng giá trị thống kê của dữ liệu mà vẫn tôn trọng quyền riêng tư của cá nhân.
