# Quản lý truy cập, thời gian lưu và quyền riêng tư trong phân tích

> **Trọng tâm bài học:** Thiết kế đường đi từ câu hỏi sản phẩm đến dữ liệu, người được dùng, thời hạn và bằng chứng hết hạn để số liệu phục vụ quyết định mà không mở rộng rủi ro ngoài nhu cầu. **Nguyên tắc cốt lõi:** Chỉ thu và cấp quyền trong phạm vi đã xác định; việc giảm định danh, tổng hợp hoặc bấm xóa đều phải được kiểm chứng trên các lớp dữ liệu liên quan.

## Mục tiêu học tập

- Phân biệt dữ liệu chi tiết, tổng hợp, thay định danh và ẩn danh để chọn biện pháp bảo vệ phù hợp.
- Thiết kế hợp đồng sự kiện và ma trận quyền tối thiểu, bao gồm ranh giới tổ chức, quyền xuất và ngày hết hạn.
- Tính thời điểm đủ dữ liệu cho một chỉ số có cửa sổ quan sát, độ trễ và khoảng kiểm tra chất lượng được xác định.
- Viết tiêu chí nghiệm thu cho thu thập, chia sẻ nhóm nhỏ, thu hồi quyền và xử lý yêu cầu xóa qua nhiều nơi nhận.
- Đánh giá giới hạn suy rộng của chỉ số khi phạm vi quan sát hoặc chính sách lưu dữ liệu thay đổi.

## Bối cảnh và phạm vi

Một hệ thống đo lường sản phẩm chỉ hữu ích khi nhóm có thể dùng số liệu để ra quyết định mà không tạo ra quyền truy cập quá rộng hoặc tích lũy dữ liệu không cần thiết. Với người làm quản lý sản phẩm, câu hỏi không dừng ở “đo được gì”, mà còn gồm “ai cần xem”, “cần giữ bao lâu”, “người dùng có thể kiểm soát điều gì” và “sau khi xóa, kết luận nào còn đáng tin”.

Bài học này tập trung vào quản trị dữ liệu phục vụ phân tích sản phẩm: từ sự kiện sử dụng, kho dữ liệu và bảng điều khiển đến bản xuất và công cụ bên ngoài. Các chính sách và thời hạn trong ví dụ là lựa chọn thiết kế giả định, không phải yêu cầu pháp lý áp dụng chung. Khi triển khai thật, nhóm cần đối chiếu bối cảnh sản phẩm, cam kết với khách hàng và yêu cầu áp dụng cùng người phụ trách quyền riêng tư, an toàn thông tin hoặc pháp chế.

## Từ câu hỏi sản phẩm đến giới hạn dữ liệu

Trong chu trình xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và điều chỉnh lộ trình, mỗi chỉ số nên gắn với một quyết định. Thu thập trước mọi thứ rồi tìm cách dùng sau làm tăng chi phí lưu trữ, khó giải thích mục đích và mở rộng hậu quả nếu dữ liệu bị truy cập sai.

Một chuỗi thiết kế tốt là:

```mermaid
flowchart TD
    A["Quyết định sản phẩm cần đưa ra"] --> B["Chốt câu hỏi và định nghĩa chỉ số"]
    B --> C["Chọn dữ liệu tối thiểu và phân loại rủi ro"]
    C --> D{"Mục đích và điều kiện sử dụng đã được xác nhận?"}
    D -->|Chưa| E["Chưa thu thập; điều chỉnh phạm vi"]
    E --> B
    D -->|Rồi| F["Chốt quyền theo nhiệm vụ và lịch lưu từng lớp"]
    F --> G["Tạo báo cáo trong phạm vi được phép"]
    G --> H["Hết hạn hoặc xử lý yêu cầu xóa tại các nơi nhận"]
    H --> I{"Có đủ bằng chứng hoàn tất?"}
    I -->|Chưa| J["Giao người xử lý phần còn chờ; chưa báo hoàn tất"]
    J --> H
    I -->|Rồi| K["Ghi nhận kết quả tối thiểu và giới hạn của báo cáo"]
```

Ví dụ, nhóm muốn biết hướng dẫn mới có giúp người dùng hoàn thành bảng kế hoạch đầu tiên trong bảy ngày không. Nhóm cần mốc bắt đầu, sự kiện hoàn thành, phiên bản hướng dẫn và một định danh phân tích phù hợp để nối hai mốc. Nhóm không mặc nhiên cần tên bảng kế hoạch, nội dung công việc, email hay toàn bộ thao tác gõ phím.

Ba giới hạn phải được thiết kế cùng nhau:

| Giới hạn | Câu hỏi thiết kế | Nếu bỏ qua |
|---|---|---|
| Phạm vi dữ liệu | Thuộc tính này giúp trả lời câu hỏi nào? | Dữ liệu riêng tư lọt vào sự kiện dù không phục vụ chỉ số |
| Phạm vi truy cập | Ai cần cấp độ chi tiết này để làm việc? | Người chỉ cần xu hướng vẫn có thể tải danh sách từng người |
| Thời gian lưu | Sau thời điểm nào dữ liệu không còn cần cho mục đích này? | Kho lịch sử tăng mãi, khó xóa và khó xác định dữ liệu còn ở đâu |

Quản trị tốt không có nghĩa là cấm phân tích. Mục tiêu là tạo một đường sử dụng được phê duyệt, đủ nhanh cho công việc và có thể kiểm tra lại. Có thể tra nguyên tắc giảm dữ liệu và giới hạn mục đích trong [W3C Privacy Principles](https://www.w3.org/TR/privacy-principles/); các ví dụ vận hành dưới đây là thiết kế học tập, không phải chứng nhận tuân thủ.

## Những khái niệm cần phân biệt

### Dữ liệu chi tiết, dữ liệu tổng hợp và dữ liệu nhạy cảm

- **Dữ liệu chi tiết** ghi nhận ở cấp sự kiện, phiên, thiết bị, tài khoản hoặc người dùng. Một chuỗi sự kiện không có tên vẫn có thể tiết lộ thói quen và liên kết với nguồn khác.
- **Dữ liệu tổng hợp** gồm số đếm, tỷ lệ hoặc phân bố theo nhóm. Tổng hợp làm giảm mức độ chi tiết, nhưng nhóm rất nhỏ hoặc các lần lọc chồng lấn vẫn có thể làm lộ thông tin.
- **Dữ liệu nhạy cảm** cần đánh giá theo ngữ cảnh, không chỉ theo tên cột. Một trang đã xem, từ khóa tìm kiếm hoặc tên dự án có thể bộc lộ thông tin riêng tư dù trường dữ liệu được đặt tên chung chung.

Đối với sản phẩm dành cho tổ chức, một báo cáo có thể đồng thời chứa dữ liệu về cá nhân và thông tin nội bộ của khách hàng. Tránh lộ dữ liệu giữa hai tổ chức là yêu cầu thiết kế quan trọng ngay cả khi báo cáo không có email.

### Mã hóa, thay định danh và ẩn danh

| Biện pháp | Tác dụng chính | Không nên kết luận |
|---|---|---|
| Mã hóa khi truyền và khi lưu | Bảo vệ dữ liệu trên đường truyền hoặc trong thiết bị lưu trữ; cần quản lý khóa phù hợp | Người có quyền giải mã được phép dùng dữ liệu cho mọi mục đích |
| Thay định danh trực tiếp bằng mã phân tích | Giảm việc phổ biến tên, email và định danh nghiệp vụ trong luồng phân tích | Dữ liệu đã trở thành vô danh hoặc không còn cần kiểm soát |
| Che hoặc rút gọn một trường | Hạn chế hiển thị giá trị gốc trong một giao diện | Giá trị gốc đã bị xóa ở bảng nguồn, bản xuất hoặc lịch sử |
| Ẩn danh | Nhằm làm cho việc nhận diện lại không còn khả thi một cách hợp lý trong bối cảnh sử dụng đã đánh giá | Chỉ cần bỏ tên hoặc băm email là đạt yêu cầu |

Trong bài này, **mã phân tích** là mã được dùng thay cho định danh trực tiếp. Khi vẫn có thể nối mã đó với người dùng qua bảng ánh xạ hoặc thông tin khác, dữ liệu vẫn cần được quản trị như dữ liệu có khả năng liên hệ đến cá nhân. Việc băm email đơn thuần không giải quyết được vấn đề này.

### Thời gian lưu dữ liệu khác tỷ lệ giữ chân

Trong đo lường sản phẩm, “retention” thường chỉ tỷ lệ người dùng quay lại. Trong quản trị dữ liệu, thời gian lưu là khoảng thời gian một loại dữ liệu còn được giữ. Hai khái niệm liên quan nhưng không thay thế nhau: muốn đo tỷ lệ quay lại sau 90 ngày thì phải thiết kế nguồn dữ liệu và cửa sổ quan sát đủ cho phép đo đó; không thể mặc nhiên giữ mọi sự kiện vô thời hạn.

## Thiết kế hợp đồng sự kiện có giới hạn quyền riêng tư

Hợp đồng sự kiện là mô tả thống nhất về ý nghĩa sự kiện, điều kiện phát sinh, thuộc tính được phép gửi và cách dữ liệu được sử dụng. Không nên để mọi nhóm tùy ý thêm thuộc tính vào một đối tượng tự do rồi gửi thẳng đến công cụ phân tích.

Với câu hỏi về hoàn thành bảng kế hoạch đầu tiên, một hợp đồng minh họa có thể là:

```yaml
event_name: first_plan_completed
schema_version: 1
purpose: measure_activation_within_7_days
allowed_properties:
  analytics_user_id: pseudonymous_identifier
  analytics_workspace_id: pseudonymous_workspace_identifier
  occurred_at: event_timestamp
  onboarding_variant: controlled_category
  platform: controlled_category
prohibited_properties:
  - email
  - plan_title
  - task_content
  - free_text_notes
  - access_token
```

Đây là tài liệu minh họa hợp đồng, không phải cấu hình dùng trực tiếp cho mọi hệ thống. Việc thêm mã tổ chức chỉ hợp lý khi cần phân tích hoặc bảo vệ ranh giới tổ chức. Nếu chỉ cần đánh giá một luồng dùng cá nhân, có thể không cần trường này.

Nhóm sản phẩm và nhóm dữ liệu nên thống nhất thêm:

1. **Thời điểm phát sinh:** thế nào là “hoàn thành”, sự kiện đến từ ứng dụng hay máy chủ, xử lý gửi lại ra sao.
2. **Mục đích:** dùng cho phép đo kích hoạt, không tự mở rộng thành danh sách chấm điểm hiệu suất từng nhân viên.
3. **Nguồn và độ tin cậy:** nguồn nào xác nhận biến thể hướng dẫn và thời điểm bắt đầu; dữ liệu nào có thể đến trễ.
4. **Độ chi tiết cần thiết:** có thực sự cần thời gian đến từng giây, vị trí chính xác hoặc phiên bản thiết bị đầy đủ không.
5. **Hạn sử dụng:** sự kiện thô, bảng dẫn xuất và bản xuất có lịch lưu riêng nào.
6. **Điều kiện thu thập:** loại thiết bị, tài khoản thử nghiệm, lựa chọn riêng tư hoặc điều kiện sử dụng nào khiến sự kiện không được gửi.

Dùng danh sách thuộc tính cho phép, kiểm tra kiểu dữ liệu và cảnh báo khi xuất hiện trường ngoài hợp đồng. Đừng chỉ dựa vào lời nhắc “không gửi thông tin riêng tư”. Các trường văn bản tự do, đường dẫn đầy đủ, tham số URL, thông báo lỗi và bản ghi phiên cần được xem xét riêng vì có thể chứa nội dung ngoài dự kiến.

Đối với tính năng ghi lại phiên sử dụng, nên đánh giá liệu dữ liệu tổng hợp có đủ trả lời câu hỏi trước không. Nếu vẫn cần dùng, phải thiết kế vùng bị loại trừ, cách che dữ liệu, điều kiện thu thập, quyền xem, thời gian lưu ngắn phù hợp và kiểm thử việc che trên dữ liệu giả. Không mặc định bật ghi mọi màn hình.

## Quản lý truy cập theo nhu cầu thực tế

### Bắt đầu từ quyền tối thiểu

Nguyên tắc quyền tối thiểu nghĩa là mỗi người và tài khoản dịch vụ chỉ có quyền cần cho nhiệm vụ, trong phạm vi và thời gian cần thiết. Chức danh “PM” không tự tạo ra nhu cầu xem toàn bộ dữ liệu thô.

Xác thực trả lời “đây là ai”; phân quyền trả lời “danh tính đó được làm gì với tài nguyên này”. Áp dụng mặc định từ chối khi chưa có quyền phù hợp và kiểm tra quyền tại mỗi yêu cầu, không chỉ lúc đăng nhập. Xem [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) để đối chiếu các nguyên tắc này.

Một mô hình phân tầng dễ áp dụng:

```text
Tầng 1: Báo cáo chỉ số đã tổng hợp và kiểm tra
Tầng 2: Khám phá theo các chiều phân tích được phép
Tầng 3: Dữ liệu sự kiện chi tiết đã giảm định danh
Tầng 4: Bảng nối định danh và dữ liệu nguồn hạn chế
```

Quyền ở tầng cao không tự động được cấp cho mọi người dùng của công cụ. Việc tải dữ liệu ra ngoài, tạo liên kết chia sẻ hoặc đổi chính sách bảng có thể cần quyền riêng, kể cả khi người đó có quyền xem.

Ví dụ ma trận quyền cho một sản phẩm B2B:

| Vai trò | Quyền mặc định | Ngoại lệ cần xem xét | Không cấp mặc định |
|---|---|---|---|
| PM | Xem chỉ số tổng hợp, lọc các chiều đã duyệt | Phân tích chi tiết cho một quyết định cụ thể, có ngày hết hạn | Tải danh sách định danh, xem bảng nối mã |
| Nhà phân tích | Truy vấn vùng dữ liệu phân tích đã giảm định danh | Nối thêm nguồn theo mục đích và phạm vi được phê duyệt | Đổi chính sách truy cập hoặc mở chia sẻ công khai |
| Kỹ sư dữ liệu | Vận hành luồng dữ liệu bằng quyền kỹ thuật phù hợp | Truy cập tương tác vào dữ liệu thật để xử lý sự cố | Dùng dữ liệu vận hành cho mục đích sản phẩm khác |
| Nhân viên hỗ trợ | Công cụ hỗ trợ riêng, giới hạn theo hồ sơ đang xử lý | Quyền tạm thời cho trường hợp có căn cứ | Duyệt toàn bộ hành vi người dùng qua kho phân tích |
| Tài khoản dịch vụ báo cáo | Đọc đúng tập dữ liệu và ghi đúng đầu ra cần thiết | Thay đổi khi nhiệm vụ thay đổi | Đăng nhập như người dùng, đọc toàn kho hoặc quản trị quyền |

Đây là điểm khởi đầu để thiết kế, không phải bảng quyền bắt buộc cho mọi tổ chức. Chủ sở hữu dữ liệu, người vận hành và người phê duyệt cần được phân công rõ. Với quyền đặc biệt nhạy cảm, nên tách người yêu cầu và người phê duyệt.

### Kiểm soát ở đúng nơi có dữ liệu

Ẩn một nút hoặc bộ lọc trên bảng điều khiển chưa phải là ranh giới bảo mật. Cần thực thi quyền ở kho dữ liệu, lớp truy vấn hoặc dịch vụ có thẩm quyền, tùy kiến trúc. Những điểm phải kiểm tra gồm:

- **Theo hàng:** tài khoản chỉ thấy tổ chức hoặc phạm vi được cấp. Bộ lọc tổ chức ở giao diện không được thay thế kiểm soát phía hệ thống.
- **Theo cột:** tách trường định danh khỏi vùng dùng hằng ngày; giới hạn riêng quyền xem và nối bảng ánh xạ.
- **Theo thao tác:** xem, truy vấn, tải xuống, chia sẻ, lập lịch gửi và quản trị là các quyền khác nhau.
- **Theo môi trường:** ưu tiên dữ liệu tổng hợp hoặc giả lập cho phát triển và đào tạo; không sao chép dữ liệu thật sang môi trường thử nghiệm vì tiện.
- **Theo thời gian:** quyền phục vụ một đợt điều tra nên tự hết hạn; quyền thường trực phải được rà soát định kỳ và khi chuyển vai trò hoặc rời tổ chức.

Dùng danh tính riêng cho mỗi người, xác thực phù hợp với độ nhạy cảm, tài khoản dịch vụ tách biệt và nhật ký cho các hành động quan trọng. Nhật ký cũng có thể chứa thông tin nhạy cảm, nên có quyền truy cập và thời gian lưu riêng. Không đưa nội dung đầy đủ của sự kiện, bí mật truy cập hoặc bản sao dữ liệu cá nhân vào nhật ký chỉ để “dễ điều tra”.

### Kiểm soát quyền sau khi xuất dữ liệu

Một truy vấn có quyền truy cập đúng vẫn có thể tạo ra CSV được gửi sai nơi. Quyền xem trong công cụ không đảm bảo các bản sao bên ngoài được bảo vệ tương đương.

Với bản xuất cần thiết, hãy xác định người nhận, nơi lưu, mục đích, tập cột, thời gian tồn tại và người chịu trách nhiệm xóa. Ưu tiên liên kết đến một báo cáo có kiểm soát truy cập hơn là phát tán tệp chi tiết. Kiểm tra cả email theo lịch, bảng tính kết nối, ảnh chụp màn hình và các liên kết được nhúng trong tài liệu.

## Xác định thời gian lưu từ mục đích đo lường

### Không dùng một thời hạn cho tất cả

Thời gian lưu nên gắn với loại dữ liệu và mục đích cụ thể. Có thể giữ sự kiện thô trong thời gian ngắn hơn báo cáo tổng hợp nếu báo cáo không còn cần định danh chi tiết và đã được đánh giá rủi ro.

Một chính sách minh họa:

| Lớp dữ liệu | Mục đích | Thời hạn giả định | Điều kiện kết thúc |
|---|---|---|---|
| Sự kiện thô cho phân tích sản phẩm | Kiểm tra chất lượng, điều tra biến động gần đây | 90 ngày từ thời điểm sự kiện | Tự loại khỏi vùng truy vấn theo lịch đã định |
| Bảng trạng thái cohort có mã phân tích | Tính tỷ lệ quay lại đến ngày 90 | 120 ngày từ khi từng người bắt đầu, nếu đủ cho cửa sổ và khoảng đệm đã chốt | Xóa bản ghi theo mốc của từng người; không lấy ngày đầu tháng làm mốc chung cho cả cohort tháng |
| Báo cáo tháng chỉ có số tổng hợp đã đánh giá | So sánh xu hướng theo mùa | 18 tháng từ tháng báo cáo | Xóa theo lịch hoặc sớm hơn nếu mục đích kết thúc |
| Bản xuất dùng cho một đợt phân tích | Kiểm chứng một giả thuyết cụ thể | 7 ngày từ lúc tạo | Xóa tại nơi nhận và ghi nhận hoàn tất |

Các con số này chỉ phục vụ tình huống học tập. Không được suy ra rằng 90 ngày luôn đủ, hoặc dữ liệu tổng hợp luôn có thể lưu lâu hơn. Bảng trạng thái cohort vẫn chứa mã phân tích nên vẫn cần kiểm soát, lịch xóa và xem xét khả năng nhận diện lại.

Một chính sách phải nêu rõ **mốc bắt đầu tính thời gian**. “Lưu 90 ngày” còn mơ hồ nếu không nói đó là 90 ngày từ lúc sự kiện xảy ra, lúc nhận dữ liệu hay lần hoạt động cuối. Nếu cứ gia hạn theo mỗi lần hoạt động, một tài khoản hoạt động liên tục có thể khiến lịch sử cũ không bao giờ hết hạn.

### Tính ngược từ cửa sổ chỉ số

Giả sử nhóm muốn đo tỷ lệ người dùng bắt đầu trong tháng quay lại đúng ngày thứ 30 sau ngày bắt đầu, theo múi giờ báo cáo đã chọn:

```text
Tỷ lệ quay lại D30 =
  Số người dùng hợp lệ có ít nhất một hoạt động hợp lệ trong ngày D30
  / Số người dùng hợp lệ trong cohort đã đi hết ngày D30
```

Để công bố chỉ số đầy đủ cho cả tháng, phải chờ thành viên bắt đầu cuối tháng đi hết cửa sổ quan sát. Cần thêm khoảng đệm hợp lý cho dữ liệu đến trễ và thời gian kiểm tra chất lượng. Không nên xóa mốc bắt đầu trước khi có thể nối với hoạt động ở ngày 30.

Nhóm có thể chọn giữ tập dữ liệu cohort tối thiểu thay vì mọi sự kiện chi tiết. Tuy nhiên, tập tối thiểu phải đủ thông tin cho định nghĩa chỉ số đã chốt và được cập nhật khi sự kiện đến trễ trong giới hạn được phép. Nếu muốn tính lại theo một định nghĩa hoàn toàn mới sau khi dữ liệu nguồn đã hết hạn, có thể không còn đủ dữ liệu.

**Không kéo dài thời gian lưu chỉ để tránh quyết định về chỉ số.** Hãy chọn rõ: giữ dữ liệu tối thiểu cho câu hỏi có giá trị, giảm độ chi tiết, chấp nhận một giới hạn phân tích hoặc bỏ câu hỏi ít giá trị.

### Chính sách phải đi kèm cơ chế thực thi

Mỗi lớp dữ liệu cần có chủ sở hữu, quy tắc xóa hoặc hết hạn tự động, lịch chạy, cách xử lý lỗi và bằng chứng rằng dữ liệu không còn được truy vấn theo cách thông thường sau thời hạn. Chỉ ghi chính sách trong tài liệu không làm dữ liệu biến mất.

Kiểm tra cả bảng tạm, bảng dẫn xuất, bản sao vùng khác, bộ nhớ đệm, công cụ bên ngoài và bản xuất. Các bản sao lưu có thể không xóa chọn lọc từng bản ghi ngay được; nhóm cần biết vòng đời của chúng, giới hạn truy cập và quy trình phục hồi không làm sống lại dữ liệu đã được đánh dấu cần xóa. Không hứa “xóa khỏi mọi nơi ngay lập tức” khi kiến trúc chưa làm được.

Nếu cần giữ một tập dữ liệu vì một mục đích riêng đã được xác nhận, phải giới hạn phạm vi, quyền truy cập và lịch xem xét của ngoại lệ đó. Không dùng một ngoại lệ làm lý do giữ vô thời hạn toàn bộ dữ liệu phân tích.

## Đưa lựa chọn riêng tư vào toàn bộ vòng đời

### Tách các mục đích xử lý

Dữ liệu để bảo vệ tài khoản, xử lý giao dịch, phân tích sản phẩm và cá nhân hóa có thể có mục đích và điều kiện sử dụng khác nhau. Không gộp mọi dữ liệu dưới nhãn “cần thiết” chỉ để dùng chung một cơ chế thu thập.

PM cần phối hợp để trả lời:

- Người dùng được giải thích gì về dữ liệu và mục đích sử dụng?
- Lựa chọn nào được cung cấp và lựa chọn đó áp dụng cho mục đích, thiết bị, tài khoản hay tổ chức nào?
- Nếu có lựa chọn tắt phân tích tùy chọn, điều gì dừng thu thập, điều gì dừng gửi, và điều gì xảy ra với dữ liệu đã có?
- Thay đổi được áp dụng thế nào trên nhiều thiết bị, lúc ngoại tuyến hoặc khi đồng bộ lại?
- Nếu chưa xác định được trạng thái lựa chọn, hệ thống xử lý theo chính sách nào đã được xem xét?

Không dùng tên một lựa chọn để hứa nhiều hơn tác dụng thật. “Không thu thập thêm sự kiện tùy chọn” không đồng nghĩa “xóa toàn bộ dữ liệu trước đây”. Tương tự, rút khỏi phân tích sản phẩm không tự xác định cách xử lý mọi bản ghi giao dịch hoặc an toàn hệ thống. Cần giải thích phạm vi và xử lý yêu cầu theo chính sách áp dụng đã được xác nhận.

### Luồng xử lý yêu cầu liên quan dữ liệu

Một luồng minh họa cho yêu cầu xóa dữ liệu phân tích:

```text
Tiếp nhận qua kênh được chỉ định
    → Kiểm tra đúng chủ thể hoặc người có thẩm quyền
    → Xác định phạm vi và các mã liên quan
    → Ghi nhận yêu cầu, ngăn tái nạp dữ liệu thuộc phạm vi cần xóa
    → Xử lý dữ liệu nguồn, bảng dẫn xuất, công cụ và bản xuất
    → Xác minh kết quả, ghi nhận phần còn chờ theo chính sách
    → Phản hồi đúng phạm vi đã hoàn tất
```

Không yêu cầu người dùng gửi thêm tài liệu nhạy cảm nếu không cần để xác minh. Bảng ánh xạ giữa tài khoản nghiệp vụ và mã phân tích nên nằm trong vùng truy cập hạn chế, nhưng hệ thống vẫn cần một cách được kiểm soát để tìm đủ dữ liệu thuộc phạm vi yêu cầu. Nếu xóa bảng ánh xạ trước khi xử lý các bản sao có mã cũ, nhóm có thể mất khả năng tìm chúng.

Với dữ liệu đến trễ, hàng đợi gửi lại và phục hồi từ sao lưu, phải có cách tránh đưa trở lại dữ liệu đã được yêu cầu xóa. Dấu ghi nhận việc cần chặn tái nạp cũng phải tối thiểu, có quyền truy cập hạn chế và thời gian lưu được xác định. Đừng giữ nguyên toàn bộ hồ sơ chỉ để chứng minh rằng hồ sơ đó đã bị xóa.

Không thể mặc định dùng một thao tác “delete” của nhà cung cấp để kết luận mọi nơi đã được xử lý. Cần theo dõi trạng thái xử lý, lỗi, phạm vi mà công cụ hỗ trợ và các bản sao do nhóm tự tạo. Biên bản xử lý nên ghi nhận bằng mã yêu cầu và bằng chứng tối thiểu thay vì chép lại dữ liệu đã xóa.

### Khi kết quả đo lường thay đổi vì chính sách riêng tư

Nếu một phần người dùng không gửi sự kiện tùy chọn, chỉ số quan sát được có thể chỉ đại diện cho nhóm có dữ liệu. Nếu nhóm này khác phần còn lại, không nên suy rộng trực tiếp cho toàn bộ người dùng.

Ví dụ, tỷ lệ kích hoạt của “những người có thể quan sát đầy đủ” không mặc nhiên bằng tỷ lệ kích hoạt của toàn bộ người đăng ký. Báo cáo cần mô tả phạm vi quan sát, cách chọn mẫu số và thay đổi chính sách qua thời gian. Khi thích hợp và được phép, có thể theo dõi mức bao phủ bằng số tổng hợp tối thiểu; không thu thập trái với lựa chọn của người dùng chỉ để làm đẹp chỉ số bao phủ.

Khi dữ liệu bị xóa hoặc hết hạn, một số chỉ số có thể được tính lại hoặc không còn tái tạo được. Nhóm cần quyết định trước báo cáo nào là ảnh chụp lịch sử, báo cáo nào cập nhật theo dữ liệu hiện còn, và cách chú thích phiên bản. Việc giữ ảnh chụp lịch sử chỉ phù hợp khi bản thân đầu ra đó được phép giữ, không phải cách lách chính sách xóa.

## Chia sẻ kết quả mà không mở lại dữ liệu chi tiết

Một bảng tổng hợp có thể vẫn gây lộ thông tin nếu chỉ chứa một người hoặc một khách hàng. Ví dụ, tổng số thao tác của một tổ chức nhỏ kết hợp với thông tin bên ngoài có thể tiết lộ mức độ hoạt động của một cá nhân.

Các biện pháp giảm rủi ro gồm:

- Gộp nhóm hoặc bớt chiều phân tích khi nhóm quá nhỏ.
- Hạn chế bộ lọc và mức độ truy vấn chi tiết theo đối tượng nhận báo cáo.
- Xem xét khả năng suy ra một ô đã ẩn từ tổng hàng, tổng cột hoặc báo cáo liền kề.
- Đánh giá rủi ro khi người nhận so sánh nhiều lần lọc để suy ra phần chênh lệch thuộc về một người.
- Chỉ chia sẻ các trường và khoảng thời gian cần cho quyết định, không kèm danh sách định danh “phòng khi cần”.

Có thể đặt một ngưỡng tối thiểu, chẳng hạn chỉ hiển thị nhóm từ 20 người trong một tình huống giả định. Ngưỡng đó không phải bảo đảm ẩn danh và không phải quy định chung: độ nhạy cảm, thông tin bên ngoài và quyền lọc có thể đòi hỏi biện pháp khác. Với báo cáo nhạy cảm hoặc công bố rộng, cần người có chuyên môn đánh giá thêm thay vì chỉ áp dụng một con số.

## Đánh giá công cụ phân tích bên ngoài

Thêm một SDK hoặc kết nối kho dữ liệu là thêm một đường dữ liệu và một nơi phải quản trị. Không chỉ xem bảng giá hoặc khả năng dựng biểu đồ.

Trước khi đưa công cụ vào vận hành, cần làm rõ:

| Nhóm câu hỏi | Nội dung cần xác nhận |
|---|---|
| Thu thập | Công cụ tự thu gì ngoài sự kiện đã khai báo, có thể tắt phần nào, có gửi URL hoặc thông tin thiết bị ngoài dự kiến không? |
| Truy cập | Có hỗ trợ quản lý vai trò, hạn chế tải xuống, nhật ký và thu hồi quyền phù hợp không? |
| Lưu và xóa | Có cấu hình thời hạn, xử lý yêu cầu theo mã, theo dõi kết quả và xử lý bản sao lưu như thế nào? |
| Mục đích sử dụng | Nhà cung cấp được sử dụng dữ liệu cho những mục đích nào theo thỏa thuận đã xem xét? |
| Luồng dữ liệu | Dữ liệu được chuyển đến đâu, có bên xử lý tiếp hoặc tích hợp nào, ai phê duyệt thay đổi? |
| Kết thúc sử dụng | Có thể ngừng SDK, thu hồi khóa, gỡ kết nối và xác nhận xử lý dữ liệu còn lại ra sao? |

Không đưa dữ liệu thật vào một tài khoản thử nghiệm trước khi được xem xét chỉ vì “chưa ra mắt”. Tài khoản thử nghiệm, người dùng giả và sự kiện kiểm tra phải không chứa dữ liệu khách hàng thật ngoài phạm vi đã cho phép.

## Sản phẩm mẫu: đo kích hoạt cho sản phẩm lập kế hoạch

Một nhóm đang kiểm chứng giả thuyết: hướng dẫn mới giúp tăng tỷ lệ hoàn thành bảng kế hoạch đầu tiên trong bảy ngày. Đây là dữ kiện giả định để luyện ra quyết định, không phải kết quả nghiên cứu thực tế.

Nhóm đề xuất ban đầu:

- Gửi email, tên bảng kế hoạch và nội dung công việc cùng sự kiện.
- Cấp cho mọi PM quyền đọc kho sự kiện và tải CSV.
- Giữ mọi sự kiện không thời hạn để sau này có thể hỏi bất kỳ câu hỏi nào.
- Gửi bảng hoạt động chi tiết của từng tổ chức trong email báo cáo hằng tuần.

### Phân tích thiết kế

Một thiết kế hợp lý hơn:

1. **Chốt phép đo.** Mẫu số là người dùng mới hợp lệ đã được gán biến thể và có đủ bảy ngày quan sát theo định nghĩa đã chốt. Tử số là những người trong mẫu số hoàn thành bảng kế hoạch đầu tiên trong cửa sổ đó. Loại bỏ tài khoản thử nghiệm theo quy tắc được ghi lại.
2. **Giảm dữ liệu.** Dùng mã phân tích, mốc thời gian và biến thể hướng dẫn. Không gửi nội dung bảng kế hoạch hoặc email vì chúng không cần cho phép đo.
3. **Phân quyền theo công việc.** PM xem tỷ lệ theo biến thể trên báo cáo tổng hợp. Người phân tích có quyền tạm thời vào tập sự kiện đã giảm định danh nếu cần điều tra sai lệch. Bảng nối định danh không nằm trong vùng truy vấn mặc định.
4. **Lưu theo cửa sổ cần dùng.** Giả định giữ sự kiện thô 90 ngày, nhưng lịch này phải có lý do kiểm tra chất lượng hoặc phân tích được xác nhận, không chỉ vì hệ thống mặc định. Báo cáo tổng hợp có thời hạn riêng sau khi đánh giá rủi ro.
5. **Giảm rủi ro chia sẻ.** Email chỉ dẫn đến báo cáo có quyền truy cập, không kèm CSV chi tiết. Những tổ chức có nhóm quá nhỏ không được hiển thị thành lát cắt riêng khi chưa có biện pháp phù hợp.
6. **Bảo vệ chất lượng kết luận.** Chỉ so sánh các cohort đã trưởng thành; báo cáo rõ phạm vi quan sát. Nếu một biến thể hoặc nhóm người dùng có độ bao phủ dữ liệu khác đáng kể, cần điều tra trước khi diễn giải chênh lệch là tác động của thiết kế.
7. **Kiểm chứng vận hành.** Dùng dữ liệu giả để thử trường ngoài hợp đồng, truy cập khác tổ chức, hết hạn quyền, hết hạn bản xuất và luồng xóa qua các bản sao liên quan.

Điểm quan trọng là mỗi biện pháp đều nối với một nhu cầu đo lường hoặc một rủi ro cụ thể. Không thu thập nội dung công việc không làm mất khả năng tính tỷ lệ kích hoạt; bỏ dữ liệu đó thường làm hệ thống đơn giản hơn.

### Bản bàn giao hoàn chỉnh để nghiệm thu

Nhóm thống nhất bản quy tắc giả định sau để kỹ sư, nhà phân tích và PM có cùng đầu ra cần kiểm chứng. Các thời hạn là lựa chọn nội bộ của tình huống, cần được xem xét trước khi dùng thật.

| Hạng mục | Quy tắc đã chốt trong tình huống |
|---|---|
| Quyết định | Chọn hướng dẫn để tiếp tục kiểm chứng, chưa tự động triển khai toàn bộ chỉ từ tỷ lệ quan sát |
| Đơn vị và cửa sổ | Một người dùng mới hợp lệ, được gán đúng một biến thể A/B tại `started_at`; hoàn thành trong khoảng từ `started_at` đến trước `started_at + 7 ngày`, dùng thời điểm UTC |
| Phạm vi quan sát | Chỉ gồm người dùng có điều kiện thu thập phân tích đã được xác nhận và có đủ cửa sổ; loại tài khoản thử nghiệm; báo cáo rõ nhóm này thay vì gọi là toàn bộ người đăng ký |
| Dữ liệu đầu vào | Bản ghi gán biến thể từ nguồn có thẩm quyền gồm mã phân tích, `started_at`, biến thể; sự kiện hoàn thành theo hợp đồng ở trên; nền tảng chỉ lấy từ danh mục kiểm soát |
| Cách tính | Khử trùng theo mã phân tích và lấy lần hoàn thành hợp lệ đầu tiên; tử số là số người trong mẫu số có lần hoàn thành nằm trong cửa sổ, không phải số sự kiện |
| Chốt số | Giả định dữ liệu đến trễ tối đa 24 giờ và kiểm tra thêm 24 giờ; chỉ chốt sau khi người cuối cohort đi hết 7 ngày cộng hai khoảng đệm này |
| Quyền | PM xem tổng hợp A/B đã kiểm tra; nhà phân tích chỉ truy vấn tập giảm định danh trong phạm vi được cấp, quyền điều tra hết hạn sau 48 giờ; không cấp xuất mặc định; bảng nối mã nằm riêng |
| Lưu và hết hạn | Sự kiện thô hết hạn sau 90 ngày tính từ lúc xảy ra, phục vụ mục đích kiểm tra chất lượng gần đây đã xác nhận; báo cáo tháng đã đánh giá rủi ro giữ 18 tháng từ cuối tháng báo cáo; không gia hạn lịch sử thô theo lần hoạt động mới |
| Bản xuất và nơi nhận | Mặc định dùng liên kết báo cáo có phân quyền. Ngoại lệ xuất phải ghi người nhận, nơi lưu được duyệt và hạn 7 ngày từ lúc tạo; người nhận chịu trách nhiệm xử lý bản sao, chủ dữ liệu xác minh kết quả |
| Chủ sở hữu và thay đổi | PM sở hữu định nghĩa chỉ số; nhóm dữ liệu sở hữu đường dữ liệu, quyền và lịch xóa; người phụ trách riêng tư xem xét đổi mục đích, trường dữ liệu hoặc đối tượng nhận trước khi áp dụng |

Ví dụ đầu ra số liệu giả định: cohort A có 1.200 người đủ điều kiện quan sát, 480 người hoàn thành nên tỷ lệ là 40%; cohort B có 1.200 người và 552 người hoàn thành nên tỷ lệ là 46%. Chênh lệch quan sát là **6 điểm phần trăm**, không phải tăng 6% tương đối. Bản báo cáo kèm định nghĩa cửa sổ, phiên bản hợp đồng, mức bao phủ theo biến thể và tình trạng chốt số; chưa kết luận nhân quả hoặc chắc chắn thống kê chỉ từ bảng đếm này.

Các tiêu chí nghiệm thu Given–When–Then làm rõ cả đường đi bình thường và nhánh ngoại lệ:

| Mã | Given: điều kiện | When: hành động hoặc sự kiện | Then: kết quả cần chứng minh |
|---|---|---|---|
| AC1 | Người dùng thuộc phạm vi được phép và bản ghi gán biến thể hợp lệ | Nhận hai bản sao của lần hoàn thành đầu tiên trong cửa sổ | Chỉ tính người đó một lần; không lưu email hoặc nội dung bảng kế hoạch để khử trùng |
| AC2 | Một sự kiện có trường `email` ngoài hợp đồng | Sự kiện đến điểm kiểm tra trước kho phân tích | Từ chối sự kiện không hợp lệ theo quy trình, ghi số lượng và mã lỗi tối thiểu; không chép giá trị email vào nhật ký lỗi |
| AC3 | Quyền điều tra của nhà phân tích đã hết 48 giờ | Thử truy vấn mới hoặc yêu cầu tải xuống bằng danh tính thử nghiệm | Hệ thống từ chối tại lớp có thẩm quyền; ghi nhận kiểm thử thu hồi quyền, không chỉ ẩn nút trên giao diện |
| AC4 | Người dùng hoàn thành đúng `started_at + 7 ngày` | Tính chỉ số của cửa sổ đang xét | Không đưa vào tử số của cửa sổ này vì cận cuối bị loại; không sửa cửa sổ sau khi xem kết quả |
| AC5 | Lát cắt chỉ có hai người hoặc có thể suy ra cá nhân từ các báo cáo liên quan | PM mở báo cáo chia sẻ | Không trả lát cắt chi tiết đó; dùng phương án gộp hoặc hạn chế đã đánh giá, kiểm tra kết hợp đầu ra trước khi cho chia sẻ |
| AC6 | Kho chính đã xử lý yêu cầu xóa nhưng công cụ ngoài còn chờ xác minh | Tổng hợp trạng thái yêu cầu | Giữ trạng thái còn chờ, giao người phụ trách điểm nhận và chỉ phản hồi đúng phần đã xác minh; kiểm tra chặn tái nạp trước khi kết thúc |

Ở nhánh ngoại lệ AC6, nhóm giữ khả năng tra cứu mã liên quan trong vùng hạn chế cho đến khi xác định đủ nơi cần xử lý, thay vì xóa bảng nối trước rồi mất đường tìm dữ liệu. Bằng chứng chỉ gồm mã yêu cầu, trạng thái từng nơi nhận và kết quả kiểm chứng cần thiết, có lịch lưu riêng; không đính kèm bản sao hồ sơ đã xóa. Nếu mức bao phủ dữ liệu giữa A/B khác nhau, đầu ra chuyển thành “cần điều tra trước khi chọn phương án”, không tự lấp dữ liệu thiếu bằng cách thu thập ngoài phạm vi đã xác nhận.

## Vận hành chính sách như một phần của sản phẩm

PM không cần tự quản trị mọi bảng dữ liệu, nhưng cần bảo đảm các quyết định không bị bỏ trống giữa nhiều đội.

Một bản ghi quản trị tối thiểu cho mỗi tập dữ liệu nên có:

| Trường | Ví dụ nội dung cần ghi |
|---|---|
| Mục đích và quyết định | So sánh hướng dẫn A/B để chọn trải nghiệm kích hoạt |
| Chủ sở hữu | Vai trò chịu trách nhiệm giải thích mục đích và chấp nhận thay đổi |
| Phạm vi dữ liệu | Sự kiện và thuộc tính được phép; phần chủ động không thu |
| Đối tượng truy cập | Vai trò, cấp độ chi tiết, điều kiện xuất và chia sẻ |
| Thời hạn | Mốc bắt đầu, thời gian lưu, cách hết hạn từng lớp |
| Dòng dữ liệu | Nguồn, kho, bảng dẫn xuất, báo cáo, công cụ và bản xuất |
| Xử lý lựa chọn hoặc yêu cầu | Hệ thống nhận yêu cầu, mã liên quan và cách ngăn tái nạp |
| Bằng chứng vận hành | Lần kiểm tra gần nhất, lỗi đang mở và người xử lý |

Các thời điểm nên xem xét lại là khi thêm trường nhạy cảm, đổi mục đích, nối thêm nguồn, kéo dài thời hạn, mở quyền xuất, thay nhà cung cấp hoặc công bố cho đối tượng mới. Không mặc định phê duyệt cũ bao phủ mọi thay đổi.

Có thể theo dõi các chỉ báo vận hành như tỷ lệ tập dữ liệu có chủ sở hữu, số quyền tạm thời quá hạn, số tác vụ xóa thất bại và số trường ngoài hợp đồng xuất hiện. Không biến việc theo dõi này thành một kho dữ liệu riêng tư mới. Chỉ báo giúp phát hiện vấn đề; không phải bằng chứng rằng hệ thống đã an toàn toàn diện.

Nếu phát hiện dữ liệu được thu hoặc chia sẻ sai phạm vi, ưu tiên hạn chế tiếp tục phát tán, thu hồi quyền hoặc kết nối liên quan theo quy trình, bảo toàn bằng chứng tối thiểu cần thiết và báo cho người phụ trách xử lý. Không tự sao chép dữ liệu sang nhiều máy để điều tra, xóa dấu vết hoặc đưa toàn bộ nội dung vào kênh trao đổi chung. Việc thông báo ra ngoài phải theo quy trình và trách nhiệm đã xác định, không do từng cá nhân tự phán đoán.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| “Đã bỏ email nên ai cũng xem được” | Chuỗi hành vi và mã liên kết vẫn có thể nhận diện người dùng | Giữ bảng nối mã ở vùng riêng; PM mặc định xem tổng hợp, quyền điều tra chi tiết phải có phạm vi và hạn dùng |
| Chỉ bảo vệ bảng điều khiển | Truy vấn nguồn hoặc bản xuất vẫn có thể vượt phạm vi | Ràng buộc tổ chức ở kho/lớp truy vấn; tách quyền xem và xuất, kiểm thử bằng hai tổ chức giả |
| Giữ dữ liệu mãi để phòng khi cần | Không có điểm kết thúc mục đích; tăng số bản sao phải quản trị | Ghi mốc tính hạn từng lớp, đặt tác vụ hết hạn và chỉ định người xử lý khi tác vụ lỗi |
| Xóa sự kiện nhưng quên bảng dẫn xuất | Dữ liệu vẫn hiện trong báo cáo hoặc được tải lại | Liệt kê nơi nhận từ dòng dữ liệu; xác minh cả bảng dẫn xuất, công cụ ngoài và bản xuất trước khi đóng yêu cầu |
| Coi ô bị ẩn là không thể suy ra | Tổng và các lát cắt liên quan có thể làm lộ ô đó | Gộp nhóm hoặc bớt chiều; kiểm thử kết hợp các tổng và bộ lọc được cấp trước khi chia sẻ |
| Dùng tỷ lệ của nhóm có dữ liệu như tỷ lệ toàn bộ người dùng | Nhóm quan sát được có thể khác nhóm không quan sát được, làm lệch kết luận | Ghi rõ độ bao phủ theo biến thể, mẫu số và giới hạn suy rộng; điều tra khác biệt trước khi kết luận |
| Hứa xóa ngay mọi bản sao | Sao lưu, công cụ ngoài hoặc hàng đợi có thể chưa hỗ trợ | Giữ trạng thái từng nơi nhận, phản hồi riêng phần đã xác minh và phần còn chờ; kiểm tra chặn tái nạp theo quy trình |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định. Không truy vấn dữ liệu người dùng thật để làm bài.

### Bài 1. Chọn dữ liệu cho một quyết định

Nhóm cần đếm số người hoàn thành hướng dẫn trong 24 giờ kể từ khi bắt đầu, chỉ so sánh biến thể A/B. Danh sách đề xuất gồm mã phân tích, thời điểm bắt đầu, thời điểm hoàn thành, biến thể, email, tên dự án và ghi chú tự do. Điều kiện thu thập cho tình huống đã được xác nhận, không cần phân tích theo tổ chức hoặc nền tảng.

**Đầu ra:** Lập bảng giữ/bỏ cả bảy trường, giải thích lý do và viết một quy tắc đếm để gửi lại sự kiện không làm tăng số người hoàn thành. Nêu rõ liệu băm email có làm cho nó trở thành trường cần thiết không.

### Bài 2. Nghiệm thu ranh giới truy cập

Nhà phân tích cần điều tra chất lượng sự kiện của tổ chức A trong 48 giờ. Yêu cầu được duyệt chỉ cho phép đọc vùng sự kiện đã giảm định danh của A, không xuất CSV và không đọc bảng nối mã. PM chỉ có quyền báo cáo tổng hợp đã kiểm tra. Có dữ liệu giả của hai tổ chức A/B để kiểm thử.

**Đầu ra:** Viết ma trận cho phép/từ chối cho năm trường hợp: truy vấn A trong hạn, truy vấn B, tải CSV của A, đọc bảng nối mã, truy vấn A sau hết hạn. Mỗi trường hợp nêu lớp cần thực thi và bằng chứng tối thiểu; bổ sung một phép kiểm tra riêng cho PM.

### Bài 3. Tính thời điểm chốt và lịch lưu D30

Một cohort gồm những người bắt đầu trong ngày 01/04/2026 UTC. Ngày bắt đầu là D0; chỉ số tính hoạt động trong toàn bộ ngày lịch D30. Sự kiện có thể đến trong 72 giờ sau khi ngày D30 kết thúc; nhóm cần thêm 24 giờ kiểm tra. Không có mục đích khác để giữ trạng thái cohort sau khi kiểm tra xong. Nguồn sự kiện thô hiện hết hạn sau 14 ngày tính từ lúc xảy ra và chưa có bảng cohort.

**Đầu ra:** Tính ngày D30, thời điểm sớm nhất để chốt số và mốc kết thúc nhu cầu giữ bảng cohort theo các giả định. Đề xuất các trường tối thiểu và lịch cập nhật để nguồn 14 ngày không làm mất mốc bắt đầu; chỉ ra điều gì không thể khôi phục cho cohort cũ nếu dữ liệu đã mất.

### Bài 4. Tổng hợp chính sách cho D30

Một sản phẩm quản lý công việc cần đo tỷ lệ quay lại đúng ngày thứ 30 theo định nghĩa ở trên. Tình huống có các điều kiện giả định sau:

- Nhóm chỉ cần so sánh theo biến thể hướng dẫn và nền tảng, không cần nội dung công việc.
- Một nhà phân tích đề nghị xuất toàn bộ lịch sử sự kiện kèm email để làm việc trên bảng tính cá nhân.
- Sự kiện có thể đến trễ tối đa ba ngày theo thỏa thuận vận hành giả định.
- Hệ thống đang xóa sự kiện thô sau 14 ngày, chưa có bảng trạng thái cohort.
- Báo cáo cho PM có thể lọc đến một tổ chức chỉ có hai người dùng.
- Một yêu cầu xóa đã được xử lý ở kho chính, nhưng công cụ phân tích ngoài và tệp đã xuất chưa được xác minh.

**Đầu ra:** Đề xuất cách xử lý bốn vấn đề: quyền truy cập, thời gian lưu cho D30, chia sẻ báo cáo nhóm nhỏ và trạng thái hoàn tất yêu cầu xóa. Với mỗi vấn đề, nêu dữ liệu tối thiểu cần có, người chịu trách nhiệm và bằng chứng để xác nhận đã xử lý. Sau đó giải thích một giới hạn phân tích mà nhóm phải chấp nhận.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Tập trường cần dùng:

| Trường | Quyết định | Lý do |
|---|---|---|
| Mã phân tích | Giữ | Nối hai mốc và đếm người không trùng |
| Thời điểm bắt đầu | Giữ | Xác định cận đầu và người đã đủ cửa sổ quan sát |
| Thời điểm hoàn thành | Giữ | Kiểm tra có nằm trong 24 giờ không |
| Biến thể | Giữ | So sánh A/B theo mục tiêu đã nêu |
| Email | Bỏ | Không cần cho phép đo; băm vẫn không tạo ra nhu cầu sử dụng mới |
| Tên dự án | Bỏ | Nội dung không phục vụ chỉ số và có thể chứa thông tin riêng tư |
| Ghi chú tự do | Bỏ | Dễ chứa dữ liệu ngoài dự kiến, không cần cho đếm hoàn thành |

Mỗi mã phân tích thuộc mẫu số hợp lệ chỉ đóng góp tối đa một lần vào tử số nếu có lần hoàn thành trong khoảng từ thời điểm bắt đầu đến trước thời điểm đó cộng 24 giờ; các bản gửi lại không tạo thêm người. Mẫu số chỉ gồm người đã đi hết cửa sổ quan sát theo định nghĩa chốt trước. Email đã băm vẫn có thể cho phép liên kết, nên không thể gọi tập dữ liệu là ẩn danh chỉ vì dùng cách đó.

**Bài 2.** Ma trận cần cho kết quả như sau; mọi kiểm thử dùng dữ liệu và danh tính thử nghiệm, không dò dữ liệu khách hàng ngoài phạm vi.

| Trường hợp | Kết quả | Lớp thực thi và bằng chứng |
|---|---|---|
| Truy vấn A trong 48 giờ | Cho phép đúng tập cột đã duyệt | Kho/lớp truy vấn có thẩm quyền; kết quả giả chỉ có A và các cột cho phép |
| Truy vấn B | Từ chối | Ràng buộc tổ chức tại lớp dữ liệu/dịch vụ; kết quả từ chối, không trả bản ghi B |
| Tải CSV của A | Từ chối | Quyền xuất tách khỏi quyền đọc; kiểm tra không tạo tệp tải xuống |
| Đọc bảng nối mã | Từ chối | Quyền bảng/cột tách biệt; yêu cầu bị từ chối và ghi nhật ký tối thiểu |
| Truy vấn A sau 48 giờ | Từ chối | Thu hồi quyền hoặc điều kiện hết hạn ở lớp có thẩm quyền; kiểm tra yêu cầu mới không còn đọc được |

Kiểm tra thêm PM mở báo cáo tổng hợp được phép nhưng không truy vấn được bảng sự kiện chi tiết. Quyền xem và xuất phải độc lập vì cho phép một thao tác không đồng nghĩa chấp nhận mọi đường phát tán dữ liệu.

**Bài 3.** D30 là ngày 01/05/2026 UTC; ngày này kết thúc tại 00:00 ngày 02/05. Cộng 72 giờ đến 00:00 ngày 05/05, rồi 24 giờ kiểm tra đến **00:00 ngày 06/05/2026 UTC** mới đủ điều kiện chốt theo giả định. Tại mốc này nhu cầu giữ trạng thái cohort kết thúc nếu không có lỗi chưa xử lý hay mục đích khác được xác nhận; tác vụ hết hạn phải chạy theo lịch cụ thể, không để mở vô thời hạn. Kết quả tổng hợp có chính sách riêng, không mặc định được giữ mãi.

Tạo bảng cohort ngay khi nhận mốc bắt đầu, trước khi sự kiện nguồn hết 14 ngày. Tập tối thiểu gồm mã phân tích, ngày bắt đầu, biến thể/nền tảng nếu thật sự cần phân tích theo các chiều đó, cờ hợp lệ và cờ hoạt động D30. Cập nhật hằng ngày, đọc chồng cửa sổ ít nhất đủ 72 giờ trễ, khử trùng và xử lý thay đổi lựa chọn/yêu cầu xóa trước khi chốt. Kiểm tra đối soát tác vụ thất bại để không bỏ lỡ dữ liệu rồi tự tin chốt. Nếu mốc bắt đầu của cohort cũ đã bị xóa và không có nguồn được phép giữ thay thế, không thể tái tạo chắc chắn D30 của cohort đó; không bịa mẫu số hoặc lấy người còn hoạt động làm toàn bộ cohort.

**Bài 4.** Hướng xử lý và trách nhiệm gợi ý:

- **Quyền truy cập:** không cần email hoặc bảng tính cá nhân để tính D30. Ưu tiên vùng phân tích được quản lý có mã phân tích và các thuộc tính cần thiết; giới hạn quyền, thời gian và khả năng xuất. Nếu xuất thật sự cần thiết, phải có nơi nhận đã được duyệt, cột tối thiểu và hạn xóa. Chủ dữ liệu phê duyệt, người quản trị quyền thực thi. Bằng chứng gồm quyền thực tế và kiểm tra đầu ra, không chỉ lời xác nhận.
- **Thời gian lưu:** xóa thô sau 14 ngày mà không có trạng thái thay thế khiến không đủ dữ liệu nối mốc bắt đầu với hoạt động D30. Có thể xây bảng cohort tối thiểu được cập nhật trước khi nguồn hết hạn và giữ đến khi thành viên cuối đi hết D30, cộng khoảng trễ ba ngày và thời gian kiểm tra đã được quyết định. PM chốt định nghĩa; nhóm dữ liệu thực thi và đối soát lịch cập nhật/xóa. Bằng chứng gồm kiểm thử người bắt đầu cuối cohort, dữ liệu đến trễ và bản ghi hết hạn. Cần chốt quy ước ngày, lịch cập nhật và thời điểm xóa; không áp dụng máy móc một con số cho cả cohort tháng và từng người.
- **Nhóm nhỏ:** không đưa lát cắt hai người vào báo cáo chia sẻ mặc định. Gộp nhóm, bớt chiều hoặc giới hạn đối tượng nhận theo đánh giá rủi ro; kiểm tra cả tổng và chênh lệch giữa các bộ lọc. Chủ báo cáo phối hợp người phụ trách riêng tư xem xét; bằng chứng là kiểm thử đầu ra bằng số giả qua các bộ lọc được cấp. Một ngưỡng hiển thị riêng lẻ chưa đủ chứng minh không thể suy ra cá nhân.
- **Yêu cầu xóa:** chưa thể báo hoàn tất toàn bộ phạm vi khi nơi nhận bên ngoài và bản xuất chưa được xác minh. Giao chủ quy trình theo dõi từng điểm nhận cùng người vận hành công cụ và chủ bản xuất, xử lý lỗi và kiểm tra ngăn tái nạp; phản hồi đúng phần đã làm và phần còn chờ theo quy trình áp dụng. Theo dõi mã yêu cầu, trạng thái và bằng chứng tối thiểu, không giữ bản sao nội dung đã xóa.
- **Giới hạn chấp nhận:** khi không giữ lịch sử nội dung và đã hết hạn sự kiện thô, nhóm không thể tính lại tùy ý mọi chỉ số hoặc điều tra mọi hành vi từ nhiều tháng trước. Đây có thể là đánh đổi đúng nếu dữ liệu giữ lại đã đủ cho các quyết định đã xác định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một người đã đăng nhập thành công vẫn có thể bị từ chối tải báo cáo?
2. Tỷ lệ giữ chân người dùng và thời gian lưu dữ liệu khác nhau ở quyết định thiết kế nào?
3. Bỏ tên và thay email bằng mã có đủ để gọi chuỗi hành vi là ẩn danh không? Vì sao?
4. Tắt phân tích tùy chọn có tự động đồng nghĩa xóa mọi bản ghi cũ và bản ghi giao dịch không?
5. Một báo cáo chỉ chứa tổng và tỷ lệ có luôn an toàn để chia sẻ rộng không? Điều gì phải được đánh giá thêm?
6. Nếu mức bao phủ dữ liệu của hai biến thể khác nhau, vì sao không nên quy ngay chênh lệch kích hoạt cho hướng dẫn mới?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. Đăng nhập xác nhận danh tính, còn tải báo cáo cần quyền đối với tài nguyên và thao tác cụ thể. Quyền xem không mặc nhiên bao gồm quyền xuất, và quyền có thể đã hết hạn hoặc khác phạm vi tổ chức.
2. Tỷ lệ giữ chân mô tả hành vi quay lại trong cửa sổ đo; thời gian lưu xác định dữ liệu còn tồn tại bao lâu và khi nào hết hạn. Cửa sổ chỉ số giúp tính nhu cầu lưu tối thiểu, nhưng không biện minh cho giữ mọi sự kiện lâu dài.
3. Không. Chuỗi hành vi, mã liên kết và nguồn khác vẫn có thể giúp nhận diện lại. Thay định danh giảm phổ biến tên trực tiếp nhưng không thay thế đánh giá ngữ cảnh, quyền truy cập và giới hạn sử dụng.
4. Không. Cần giải thích tác dụng thực tế của lựa chọn và xử lý từng mục đích theo chính sách đã xác nhận. Ngừng thu mới, xử lý dữ liệu cũ và giữ bản ghi giao dịch có phạm vi khác nhau; không được hứa một nút làm mọi việc nếu hệ thống không làm được.
5. Không. Cần đánh giá kích thước nhóm, mức nhạy cảm, thông tin bên ngoài, các bộ lọc được cấp và khả năng kết hợp nhiều đầu ra. Một con số ngưỡng đơn lẻ không chứng minh rằng dữ liệu không còn liên hệ được với cá nhân.
6. Nhóm quan sát được có thể được chọn khác nhau giữa các biến thể. Khi đó chênh lệch có thể phản ánh thành phần mẫu hoặc lỗi thu thập thay vì tác động của hướng dẫn; phải điều tra độ bao phủ, chất lượng dữ liệu và giới hạn suy rộng trước.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ quyết định, đơn vị đếm, cửa sổ, mẫu số hợp lệ và điều kiện cohort trưởng thành của chỉ số.
- [ ] Có danh sách trường cho phép; kiểm thử trường ngoài hợp đồng bằng dữ liệu giả và xác nhận nhật ký không giữ giá trị bị loại.
- [ ] Kiểm tra quyền tại lớp dữ liệu/dịch vụ cho đúng tổ chức, cột và thao tác; người chỉ xem báo cáo không đọc được bảng nguồn.
- [ ] Chứng minh quyền tạm thời hết hạn và quyền xuất/chia sẻ không được suy ra từ quyền xem.
- [ ] Mỗi lớp nguồn, bảng dẫn xuất, báo cáo, bản xuất và sao lưu có chủ sở hữu, mốc tính hạn, cơ chế hết hạn và xử lý lỗi được xác định.
- [ ] Chạy ca kiểm tra cửa sổ D30, sự kiện đến trễ và khử trùng trước khi nguồn hết hạn; không chốt số khi tác vụ cập nhật còn lỗi.
- [ ] Yêu cầu xóa có trạng thái từng nơi nhận, bằng chứng tối thiểu và kiểm tra không tái nạp khi gửi lại hoặc phục hồi; phần chưa xác minh chưa bị ghi hoàn tất.
- [ ] Lựa chọn riêng tư được kiểm thử khi ngoại tuyến, đổi thiết bị và đồng bộ lại; mô tả cho người dùng khớp phạm vi hệ thống thực thi.
- [ ] Đầu ra nhóm nhỏ, các tổng liên quan và bộ lọc được cấp đã được đánh giá cùng nhau; liên kết báo cáo không mở rộng người nhận ngoài phạm vi.
- [ ] Báo cáo ghi phạm vi quan sát, phiên bản định nghĩa và ảnh hưởng khi dữ liệu bị xóa/hết hạn; nhà cung cấp mới hoặc đổi mục đích phải được xem xét trước khi áp dụng.

## Kết luận

Quyền truy cập, thời gian lưu và quyền riêng tư là thành phần của thiết kế đo lường, không phải phần bổ sung sau khi bảng điều khiển đã chạy. Bắt đầu từ quyết định sản phẩm, giữ dữ liệu tối thiểu, phân quyền theo công việc, đặt lịch hết hạn có cơ chế thực thi và theo dõi dữ liệu đến mọi nơi nhận. Khi các giới hạn này rõ ràng, nhóm có thể kiểm chứng giả thuyết và điều chỉnh lộ trình bằng số liệu với ít rủi ro và ít mơ hồ hơn.

## Tài liệu tham khảo

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework): Khung tự nguyện để nhận diện và quản lý rủi ro riêng tư ở cấp tổ chức; dùng để đặt các quyết định đo lường trong quản trị rủi ro, không xem là bằng chứng tự động đáp ứng mọi yêu cầu áp dụng.
- [W3C Privacy Principles](https://www.w3.org/TR/privacy-principles/): Tra các mục Data Minimization, De-identified Data và Purpose Limitation khi cân nhắc trường dữ liệu, khả năng liên kết và giới hạn sử dụng; đây là nguyên tắc thiết kế web, không phải lịch lưu bắt buộc cho mọi sản phẩm.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): Tra phân biệt xác thực/phân quyền, quyền tối thiểu, mặc định từ chối và kiểm tra quyền trên từng yêu cầu để nghiệm thu luồng truy cập phân tích.
