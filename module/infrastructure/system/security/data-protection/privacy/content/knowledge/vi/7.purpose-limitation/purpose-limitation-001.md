# Purpose specification là gì?

**Chương:** Giới hạn mục đích  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một nền tảng học trực tuyến hỏi người dùng cung cấp email, số điện thoại và ngày sinh, rồi giải thích rằng dữ liệu được thu để “cải thiện chất lượng dịch vụ”. Mô tả này có vẻ tích cực, nhưng chưa cho biết trường nào cần cho hoạt động nào, ai sẽ sử dụng và người học có thể mong đợi điều gì. Khi nhóm phân tích muốn dùng lịch sử học để dự đoán nguy cơ bỏ khóa, họ cũng không có điểm tham chiếu đủ rõ để xác định đây có phải mục đích đã được xác định từ trước hay một cách dùng mới.

**Purpose specification (xác định và mô tả cụ thể mục đích xử lý)** là bước biến một mong muốn kinh doanh thành **mục đích xử lý dữ liệu cá nhân rõ ràng, cụ thể, có thể giải thích và kiểm tra được**. Bước này xảy ra trước hoặc tại thời điểm quyết định thu thập, và được xem lại khi thay đổi cách sử dụng dữ liệu. Đây là điểm khởi đầu của nguyên tắc **purpose limitation (giới hạn mục đích)**.

> **Lưu ý về pháp lý:** Các hệ thống pháp luật có thể sử dụng cách diễn đạt và điều kiện khác nhau đối với mục đích “cụ thể, rõ ràng, hợp pháp”, việc sử dụng tiếp theo và các ngoại lệ. Bài này giới thiệu khung tư duy để thiết kế sản phẩm, không thay thế việc xác định căn cứ, phạm vi quyền, nghĩa vụ thông báo hoặc quy tắc tương thích theo pháp luật áp dụng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa **purpose specification** và giải thích vì sao phải xác định mục đích trước khi lựa chọn trường dữ liệu hoặc công cụ thu thập.
2. Phân biệt **mục tiêu kinh doanh**, **mục đích xử lý**, **căn cứ xử lý** và **thông báo quyền riêng tư**.
3. Viết một mô tả mục đích đủ cụ thể để đánh giá tính cần thiết, giới hạn người truy cập, phạm vi chia sẻ và thời gian lưu.
4. Nhận ra dấu hiệu mục đích quá rộng, mục đích phát sinh mới và trường hợp cần đánh giá việc dùng tiếp dữ liệu.
5. Thiết kế một **hồ sơ mục đích** có thể liên kết với danh mục dữ liệu, hệ thống, vai trò xử lý, quyền của cá nhân và đánh giá tác động.

## 2. Xác định mục đích nghĩa là gì?

**Mục đích xử lý (processing purpose)** trả lời câu hỏi: **“Tổ chức xử lý dữ liệu cá nhân này để đạt kết quả cụ thể nào?”**. Purpose specification là hoạt động **diễn đạt, phân tách, ghi nhận và duy trì** câu trả lời đó ở mức đủ rõ để người liên quan hiểu được và người vận hành có thể kiểm tra được.

Một mục đích có thể gắn với nhiều thao tác: thu thập, lưu trữ, truy cập, phân tích, chuyển cho đơn vị cung cấp dịch vụ và xóa sau khi hoàn tất. Ngược lại, một trường dữ liệu có thể phục vụ **nhiều mục đích khác nhau**. Vì thế không thể gắn một nhãn chung cho bảng dữ liệu rồi mặc nhiên coi mọi thao tác trên bảng đều có cùng mục đích.

Ví dụ, email của học viên có thể phục vụ:

- Tạo tài khoản và hỗ trợ đăng nhập.
- Gửi liên kết khôi phục tài khoản khi người học yêu cầu.
- Gửi thông báo bắt buộc về thay đổi an toàn của tài khoản.
- Gửi tài liệu hoặc hóa đơn liên quan đến giao dịch.
- Gửi bản tin quảng bá khóa học mới theo một cơ chế xử lý phù hợp.

Năm hoạt động dùng cùng một dữ liệu nhưng khác **kết quả mong muốn**, mức cần thiết, đối tượng nhận, điều kiện áp dụng, cơ chế lựa chọn và thời hạn. Mỗi mục đích đáng kể cần được mô tả và đánh giá tương ứng.

### Purpose specification và purpose limitation

| Thuật ngữ | Câu hỏi trọng tâm | Vai trò |
|---|---|---|
| **Purpose specification** — xác định mục đích | Ta xử lý dữ liệu **để làm gì, cụ thể đến đâu**? | Đặt ranh giới ban đầu cho việc thu thập và sử dụng. |
| **Purpose limitation** — giới hạn mục đích | Việc thu thập và sử dụng hiện tại, đặc biệt là dùng tiếp về sau, có **nằm trong ranh giới được phép** không? | Ngăn mở rộng sử dụng dữ liệu thiếu cơ sở; yêu cầu đánh giá thay đổi. |
| **Data minimization** — giảm thiểu dữ liệu | Với mục đích đã chốt, **trường và độ chi tiết nào thực sự cần**? | Giảm phạm vi dữ liệu thu và giữ. |
| **Storage limitation** — giới hạn lưu giữ | Cần giữ dữ liệu **đến khi nào** cho mục đích và nghĩa vụ hợp lệ? | Tạo điều kiện hết hạn, xóa hoặc ẩn danh khi phù hợp. |
| **Transparency** — minh bạch | Cá nhân được giải thích **như thế nào và vào lúc nào**? | Giúp họ hiểu hoạt động xử lý và quyền/lựa chọn tương ứng. |

Mối quan hệ rất thực tế: **không thể đánh giá “thu thập tối thiểu” nếu không biết tối thiểu cho mục đích nào**, cũng khó chốt lịch xóa nếu không biết khi nào mục đích đó hoàn thành.

## 3. Phân biệt bốn lớp thường bị trộn lẫn

Những câu sau không có cùng ý nghĩa:

| Lớp | Ví dụ | Ý nghĩa |
|---|---|---|
| **Mục tiêu kinh doanh** | “Tăng tỷ lệ học viên hoàn thành khóa học”. | Chỉ ra kết quả doanh nghiệp mong đạt; chưa mô tả rõ việc xử lý dữ liệu. |
| **Mục đích xử lý** | “Dùng tiến độ của các bài được phân công để hiển thị nhắc học cho chính học viên khi họ còn tham gia khóa”. | Nêu cách dùng dữ liệu và kết quả cụ thể đối với cá nhân/nghiệp vụ. |
| **Căn cứ xử lý** | Căn cứ được xác định theo quy định áp dụng cho việc cung cấp tính năng nhắc học. | Trả lời vì sao hoạt động xử lý được phép; phải được đánh giá riêng. |
| **Thông báo quyền riêng tư** | “Chúng tôi dùng tiến độ khóa được phân công để gửi nhắc học; bạn có thể xem thông tin về cách quản lý thông báo tại…”. | Giải thích hoạt động bằng ngôn ngữ người liên quan có thể hiểu. |

**Sự đồng ý (consent)**, khi được sử dụng làm căn cứ phù hợp, cũng **không phải bản thân mục đích**. Viết “mục đích: đã xin đồng ý” không giải thích dữ liệu được xử lý để làm gì. Ngược lại, mục đích đã rõ cũng không tự động tạo ra căn cứ hợp lệ hay chứng minh đã đáp ứng nghĩa vụ thông báo.

**Hoạt động kỹ thuật** như “gửi dữ liệu sang data warehouse” hoặc “thu thập event click” mô tả **phương thức**. Nếu không giải thích vì sao cần thao tác đó, ai hưởng lợi và đầu ra được dùng thế nào, tài liệu vẫn thiếu mục đích.

## 4. Một mục đích đủ tốt cần có những đặc điểm gì?

Không có một công thức ngôn ngữ duy nhất. Tuy nhiên, một mô tả có giá trị thực hành thường có các đặc điểm sau:

| Đặc điểm | Câu hỏi kiểm tra | Mô tả yếu | Mô tả tốt hơn |
|---|---|---|---|
| **Cụ thể** | Tính năng hoặc quy trình nào, kết quả gì? | “Cải thiện trải nghiệm”. | “Dùng mã bài và trạng thái hoàn thành để hiển thị thanh tiến độ cho học viên”. |
| **Rõ ràng, dễ hiểu** | Người dùng và nhóm kỹ thuật có hiểu giống nhau? | “Tối ưu hóa hoạt động bằng analytics”. | “Đo số lần lỗi khi nộp bài để phát hiện bước giao diện gây lỗi”. |
| **Được xác định từ trước** | Có được ghi nhận trước khi thu hoặc dùng dữ liệu? | “Thu trước, sau này phân tích”. | “Thu sự kiện lỗi xác định để đánh giá độ ổn định của tính năng nộp bài”. |
| **Có giới hạn phạm vi** | Ai, dữ liệu nào, kênh nào, bối cảnh nào? | “Theo dõi hành vi khách hàng”. | “Ghi sự kiện mở trang bài học trong phiên đăng nhập để tiếp tục bài đang học”. |
| **Có thể kiểm chứng** | Có cách xác định hoạt động đang nằm trong mục đích? | “Phục vụ mọi nhu cầu kinh doanh”. | “Chỉ dùng trạng thái hoàn thành để gửi một nhắc học cho khóa đang tham gia”. |
| **Có thể diễn giải minh bạch** | Có thể viết thông báo đúng thực tế mà không dùng từ mơ hồ? | “Đối tác có thể sử dụng thông tin”. | “Nhà cung cấp email xử lý địa chỉ nhận để gửi thông báo khóa học theo chỉ dẫn của chúng tôi”. |
| **Phù hợp luật và chính sách** | Có điều kiện xử lý, giới hạn và biện pháp thích hợp? | “Được vì dữ liệu đã có”. | “Mục đích được đánh giá cùng căn cứ, thông báo, quyền và rủi ro tương ứng trước triển khai”. |

Một cách diễn đạt hữu ích là:

> “Chúng tôi xử lý **[loại dữ liệu]** của **[nhóm cá nhân]** trong **[bối cảnh]** để **[thực hiện hoạt động và đạt kết quả cụ thể]**, bằng **[cách sử dụng/bên nhận đáng kể]**, trong **[phạm vi và giới hạn]**.”

Đây là **mẫu hỗ trợ viết**, chưa phải sự bảo đảm tuân thủ hay ngôn ngữ thông báo hoàn chỉnh. Căn cứ xử lý, điều kiện lưu giữ, quyền và rủi ro còn phải được rà soát riêng.

### Không quá chung, cũng không cần mô tả mỗi câu lệnh SQL

Mức chi tiết nên đủ để phân biệt những cách dùng có **nhu cầu, tác động hoặc điều kiện xử lý khác nhau**. Chẳng hạn, “gửi xác nhận đăng ký” và “gửi quảng cáo cá nhân hóa” cần tách vì khác mục đích. Nhưng không nhất thiết tạo một mục đích mới cho từng lần email được hàng đợi xử lý hay từng bản ghi sự kiện giống nhau nếu tất cả nằm trong cùng hoạt động đã mô tả và kiểm soát.

## 5. Quy trình chuyển một ý tưởng sản phẩm thành mục đích xử lý

Hãy bắt đầu từ yêu cầu: “Tăng mức độ gắn bó với nền tảng học”.

**Bước 1 — Xác định vấn đề nghiệp vụ.** Người học bỏ dở bài vì không nhớ vị trí đang học, dẫn đến khó quay lại.

**Bước 2 — Mô tả hành động đối với người dùng.** Khi đăng nhập lại, nền tảng hiển thị “Tiếp tục học từ bài gần nhất”.

**Bước 3 — Xác định dữ liệu cần thiết.** Mã học viên, mã khóa, mã bài gần nhất và trạng thái hoàn thành. Không cần mặc nhiên thu vị trí chính xác, lịch sử duyệt web ngoài ứng dụng hoặc dữ liệu người thân.

**Bước 4 — Mô tả mục đích.** “Lưu vị trí bài học gần nhất và trạng thái hoàn thành của học viên có tài khoản, nhằm cho phép chính học viên tiếp tục bài học khi quay lại khóa đang tham gia”.

**Bước 5 — Xác định ranh giới.** Dữ liệu dùng trong trải nghiệm tiếp tục học; không tự chia sẻ với bên tiếp thị hay dùng để suy luận phẩm chất cá nhân. Việc dùng cho mục đích khác cần đánh giá riêng.

**Bước 6 — Kiểm tra tính hợp lệ và vòng đời.** Xác định căn cứ xử lý, thông báo, người được truy cập, thời hạn hoặc tiêu chí lưu, xử lý khi hủy tài khoản và yêu cầu quyền của người học.

~~~mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ"] --> B["Kết quả cụ thể dành cho người dùng/quy trình"]
    B --> C["Nhóm chủ thể và dữ liệu thực sự cần"]
    C --> D["Mô tả mục đích có ranh giới"]
    D --> E["Đánh giá căn cứ, minh bạch, quyền và rủi ro"]
    E --> F["Ghi nhận trong hồ sơ và ánh xạ hệ thống"]
    F --> G["Triển khai có giới hạn, kiểm tra và rà soát"]
    G -->|"Đề xuất cách dùng mới"| D
~~~

**Cách nhận biết đang đi sai thứ tự:** nhóm kỹ thuật đã gửi toàn bộ sự kiện người dùng tới công cụ phân tích trước khi trả lời “cần dữ liệu nào cho kết quả gì”. Purpose specification cần tham gia vào quyết định thu thập, không đợi đến khi dữ liệu được tích lũy.

## 6. Ma trận ví dụ: cùng một nền tảng, nhiều mục đích

Giả định nền tảng học **LearnHub** có chức năng học trực tuyến, giao dịch mua khóa, gửi thông báo và hỗ trợ kỹ thuật. Các dòng dưới chỉ là ví dụ mô tả mục đích, **không kết luận căn cứ xử lý**.

| Mã | Nhóm chủ thể | Mục đích được mô tả | Dữ liệu cần cân nhắc | Điều không tự nằm trong mục đích |
|---|---|---|---|---|
| **PUR-01** | Người đăng ký tài khoản | Xác thực và duy trì phiên đăng nhập để cấp quyền sử dụng tài khoản. | ID tài khoản, thông tin xác thực phù hợp, token/phiên. | Gửi quảng cáo theo hành vi hoặc chia sẻ danh sách người học. |
| **PUR-02** | Học viên | Lưu trạng thái bài và hiển thị vị trí học gần nhất để họ tiếp tục khóa học. | ID học viên, ID khóa/bài, trạng thái tiến độ. | Đánh giá hiệu suất làm việc của người học tại công ty. |
| **PUR-03** | Người mua khóa | Xử lý thanh toán, cấp quyền sử dụng khóa đã mua và xử lý yêu cầu hoàn tiền. | Mã đơn, khóa mua, liên hệ giao dịch, trạng thái thanh toán cần thiết. | Xây dựng nhóm đối tượng quảng cáo từ lịch sử chi tiêu. |
| **PUR-04** | Người đăng ký nhận tin | Gửi email giới thiệu khóa mới tới địa chỉ đã đăng ký qua kênh phù hợp. | Email, lựa chọn đăng ký, trạng thái hủy đăng ký. | Gửi nội dung thay mặt đối tác độc lập cho mục đích riêng của họ. |
| **PUR-05** | Người gửi ticket | Sử dụng nội dung yêu cầu và thông tin tài khoản cần thiết để chẩn đoán, phản hồi sự cố được báo. | Mã ticket, liên hệ, thông tin lỗi, dữ liệu được cung cấp. | Dùng nội dung riêng tư của ticket để huấn luyện mô hình cho mục đích khác. |
| **PUR-06** | Người dùng tính năng thi | Ghi lại bài đã nộp và tính kết quả để trả điểm và chứng nhận theo quy tắc khóa học. | ID học viên, câu trả lời, điểm/kết quả. | Tự động chấm điểm năng lực lao động ngoài chương trình. |
| **PUR-07** | Người truy cập | Đo lỗi tải trang và thời gian đáp ứng để phát hiện, sửa vấn đề hiệu năng. | Thông tin lỗi, thời gian, dữ liệu phiên ở mức cần thiết. | Theo dõi xuyên website để định danh phục vụ quảng cáo. |
| **PUR-08** | Nhân viên vận hành | Ghi nhận thao tác tài khoản quản trị nhằm phát hiện truy cập bất thường và điều tra sự cố có liên quan. | Mã tài khoản quản trị, thao tác, thời điểm, kết quả. | Dùng log làm thước đo năng suất cá nhân nếu chưa đánh giá mục đích mới. |

Các dòng ma trận cho thấy **mục đích phải đi kèm ngữ cảnh**. Một kết quả học có thể được hiển thị cho chính học viên, được cung cấp cho quản trị viên chương trình doanh nghiệp trong một phạm vi xác định, hoặc được đưa vào mô hình phân tích. Ba hoạt động có thể đòi hỏi mô tả, vai trò và kiểm soát khác nhau.

### Ví dụ về cách diễn đạt yếu và cách sửa

**Yếu:** “Thu thông tin của học viên để vận hành, phân tích, cải thiện, nghiên cứu, tiếp thị và các mục đích kinh doanh hợp pháp khác”.

**Sửa thành các mục đích riêng:** “Ghi nhận tiến độ các bài học đã mở và hoàn thành để học viên xem lại quá trình học”; “Tổng hợp tỷ lệ hoàn thành theo khóa nhằm xác định bài học có tỷ lệ bỏ dở cao”; “Gửi bản tin các khóa học mới tới người đăng ký nhận tin”.

Tách mục đích không tự giải quyết mọi vấn đề: vẫn phải kiểm tra loại dữ liệu thực sự cần, mức định danh, các bên nhận và căn cứ xử lý từng trường hợp. Tuy nhiên, đây là điều kiện để bắt đầu kiểm tra những vấn đề đó.

## 7. Hồ sơ purpose specification nên ghi những gì?

Một bản mô tả ngắn có thể đưa vào tài liệu thiết kế, danh mục hoạt động xử lý hoặc công cụ quản trị. Mức chi tiết phải đủ giúp các đội Product, Engineering, Security, Privacy, Data và bên phụ trách đối tác đối chiếu với hành vi thực tế.

| Trường thông tin | Câu hỏi cần trả lời | Lợi ích khi kiểm soát |
|---|---|---|
| **Purpose ID / phiên bản** | Mục đích nào, sửa đổi khi nào? | Truy vết giữa các bản thiết kế và thời điểm xử lý. |
| **Mô tả mục đích** | Kết quả cụ thể của xử lý là gì? | Kiểm tra ranh giới sử dụng dữ liệu. |
| **Nhóm chủ thể / bối cảnh** | Dữ liệu về ai, trong quan hệ nào? | Tránh gộp người dùng B2B, B2C, nhân viên. |
| **Danh mục trường dữ liệu** | Cần những trường nào, ở độ chính xác nào? | Đánh giá giảm thiểu thu thập. |
| **Nguồn và cách thu** | Người dùng tự cung cấp, hệ thống quan sát, khách hàng tải lên hay suy luận? | Xác định thông báo, tính chính xác, luồng dữ liệu. |
| **Căn cứ xử lý cần xác định** | Căn cứ và điều kiện nào thực sự áp dụng? | Không nhầm việc đặt tên mục đích với quyền được xử lý. |
| **Hoạt động và kết quả** | Dữ liệu được dùng, suy luận, xuất hay chia sẻ như thế nào? | Nhận diện rủi ro và điểm phải kiểm soát. |
| **Bên quyết định / bên xử lý / bên nhận** | Ai định mục đích, ai thực hiện, chia sẻ cho ai? | Đánh giá trách nhiệm, hợp đồng và giới hạn chia sẻ. |
| **Thông báo và lựa chọn** | Cá nhân đã được giải thích và có quyền/lựa chọn nào? | Giúp minh bạch phù hợp với hoạt động thực tế. |
| **Lưu giữ và kết thúc** | Khi nào không còn cần, dữ liệu đi đâu sau đó? | Thiết kế xóa, ẩn danh hoặc giữ hợp lệ có thời hạn. |
| **Kiểm soát truy cập và hạn chế** | Ai được dùng, giới hạn ra sao? | Biến mục đích thành quyền truy cập kỹ thuật. |
| **Đánh giá tác động / Owner** | Có rủi ro đáng kể không, ai phê duyệt và rà soát? | Quy trách nhiệm và xử lý thay đổi. |

**Quy tắc về độ chi tiết:** một hồ sơ cho mỗi **mục đích đủ khác biệt**, không nhất thiết một hồ sơ cho từng bản ghi. Nếu một mục đích có nhiều hệ thống xử lý, hồ sơ cần chỉ rõ các hệ thống và bên nhận ấy, hoặc liên kết tới sơ đồ luồng được kiểm soát phiên bản.

### Mẫu YAML tham khảo

~~~yaml
purpose_id: PUR-02
version: 1
title: Tiep tuc bai hoc dang do
description: >
  Luu ma bai gan nhat va trang thai hoan thanh cua hoc vien
  de ho co the tiep tuc khoa hoc dang tham gia khi dang nhap lai.
subject_group: registered_learners
processing_context: self_service_learning
data_fields:
  - learner_id
  - course_id
  - last_lesson_id
  - completion_state
source: learning_application
processing_actions:
  - record_progress
  - retrieve_progress_for_learner
purpose_boundaries:
  - no_unrelated_marketing_use
  - no_employer_performance_scoring_without_separate_review
recipient_categories:
  - authorized_learning_services
access_scope: learner_and_authorized_service_roles
legal_basis_review: pending_context_specific_assessment
privacy_notice_ref: to_be_confirmed
retention_rule_ref: to_be_confirmed
rights_workflow_ref: privacy_requests
owner: learning_product_team
review_trigger:
  - new_recipient
  - new_data_field
  - new_processing_purpose
  - revised_retention_rule
~~~

Nội dung YAML chỉ minh họa **cách ghi metadata**, không phải cấu hình pháp lý hay chính sách được phê duyệt. Các giá trị “to_be_confirmed” cho thấy quyết định còn thiếu cần có Owner chịu trách nhiệm hoàn tất **trước khi triển khai hoạt động tương ứng**. Mã `learner_id` vẫn có thể là dữ liệu cá nhân nếu truy về được học viên.

## 8. Mục đích là cơ sở của data minimization

Sau khi xác định mục đích, nhóm thiết kế mới có thể biện minh từng trường dữ liệu. Giả sử yêu cầu sản phẩm là “cho học viên tiếp tục bài đang học”.

| Trường đề xuất | Cần cho mục đích tiếp tục học? | Lập luận |
|---|---|---|
| `learner_id` | Thường cần một cách liên kết với tài khoản. | Xác định đúng tiến độ của người học; dùng định danh nội bộ khi phù hợp. |
| `course_id` | Cần. | Xác định khóa đang học. |
| `last_lesson_id` | Cần. | Biết điểm tiếp tục. |
| `completion_state` | Có thể cần. | Tránh gợi ý học lại phần đã hoàn tất. |
| Ngày sinh đầy đủ | Thông thường không cần. | Không giúp xác định bài đang học. |
| Vị trí GPS chính xác | Thông thường không cần. | Chức năng tiếp tục học không phụ thuộc vị trí chính xác. |
| Lịch sử duyệt web bên ngoài | Thông thường không cần. | Vượt khỏi nhu cầu của chức năng. |
| Dữ liệu sức khỏe | Thông thường không cần. | Có rủi ro cao hơn nhưng không có liên hệ cần thiết với yêu cầu. |

Nếu nhóm đề xuất thêm một trường, cần trả lời: **“Trường này làm thay đổi kết quả gì của mục đích đã xác định? Có cách ít xâm phạm hơn không?”**. Không nên dùng lý do “biết đâu sau này cần” để hợp thức hóa thu thập quá mức.

Giảm thiểu còn liên quan đến **độ hạt**, **tần suất**, **thời gian** và **mức định danh**. Ví dụ, tính tỷ lệ hoàn thành theo khóa có thể dùng thống kê tổng hợp được thiết kế phù hợp, thay vì cung cấp toàn bộ hành vi cá nhân cho mọi nhóm phân tích. Cần kiểm tra nguy cơ suy ra cá nhân trong những nhóm thống kê nhỏ.

## 9. Mục đích đã rõ nhưng có được dùng dữ liệu cho việc khác không?

Một câu hỏi phổ biến: “Chúng ta đã có lịch sử học để hiển thị tiến độ; giờ có thể dùng để đề xuất khóa học, đo năng suất nhân viên hoặc quảng cáo không?” Đây là vấn đề **further processing (xử lý tiếp cho mục đích khác)**.

Trước khi dùng dữ liệu cho một hoạt động mới, hãy thực hiện các bước phân tích:

1. **Xác định mục đích ban đầu** được ghi nhận khi thu và thông tin đã cung cấp cho cá nhân.
2. **Mô tả chính xác mục đích mới**, bao gồm đầu ra, bên nhận, mức độ định danh và tác động.
3. **Xác định xem có phải cùng mục đích không.** Việc chỉ đổi công nghệ triển khai có thể vẫn phục vụ mục đích cũ; việc tạo hồ sơ đánh giá cá nhân có thể là mục đích khác.
4. **Đánh giá điều kiện xử lý tiếp theo** theo quy định áp dụng, gồm khả năng tương thích nếu chế độ pháp lý yêu cầu, căn cứ phù hợp, minh bạch, quyền và lựa chọn của chủ thể.
5. **Cập nhật biện pháp bảo vệ**: dữ liệu tối thiểu, người truy cập, bên nhận, thời hạn lưu, hợp đồng, phân tích rủi ro và hồ sơ mục đích.
6. **Chỉ triển khai khi các điều kiện cần thiết đã được đáp ứng**; tránh coi mục đích rộng nêu ở cuối thông báo là giấy phép vô hạn cho mọi tái sử dụng.

### Những yếu tố cần xem khi đánh giá tính tương thích

Tùy hệ thống pháp luật, có thể cần xem các yếu tố như:

| Yếu tố | Câu hỏi minh họa |
|---|---|
| **Mối liên hệ giữa mục đích ban đầu và mục đích mới** | Từ hiển thị tiến độ sang đưa lời nhắc học, hay sang chấm điểm hiệu suất nhân viên? |
| **Bối cảnh thu thập và kỳ vọng hợp lý của cá nhân** | Người học có thể dự kiến dữ liệu dùng để tiếp tục khóa hay bị cung cấp cho nhà quảng cáo độc lập? |
| **Tính chất dữ liệu** | Dữ liệu có thể nhạy cảm, dữ liệu trẻ em, dữ liệu suy luận hay thông tin hành vi chi tiết? |
| **Hệ quả đối với cá nhân** | Có nguy cơ gây bất lợi, giám sát quá mức, phân biệt đối xử hoặc mất quyền kiểm soát thông tin không? |
| **Biện pháp bảo vệ** | Có giảm dữ liệu, phân quyền, giả danh, ẩn danh thực sự khi phù hợp và hạn chế bên nhận không? |

Đây là **những câu hỏi đánh giá**, không phải một bảng điểm tự động đưa ra kết luận pháp lý. Một số cơ chế có thể đặt ra điều kiện, ngoại lệ hoặc căn cứ riêng cho xử lý tiếp theo. Không nên khẳng định cứ “mục đích liên quan” là mặc nhiên được xử lý.

### Phân biệt thay đổi cách làm và thay đổi mục đích

| Thay đổi | Đánh giá sơ bộ |
|---|---|
| Chuyển vị trí lưu tiến độ học sang hệ thống mới, vẫn phục vụ việc tiếp tục bài học. | Có thể giữ nguyên mục đích; vẫn phải đánh giá bên xử lý, bảo mật, chuyển dữ liệu và các nghĩa vụ phát sinh. |
| Thay cách hiển thị thanh tiến độ cho chính học viên. | Thường là thay đổi trải nghiệm trong phạm vi mục đích hiện tại, nếu dữ liệu/cách dùng không mở rộng đáng kể. |
| Tạo nhãn “nguy cơ bỏ học” theo từng người và gửi cho quản lý doanh nghiệp. | Có thể là mục đích mới và có tác động khác; cần đánh giá riêng. |
| Kết hợp lịch sử học với giao dịch để phân nhóm quảng cáo cá nhân hóa. | Mở rộng mục đích rõ rệt so với ghi tiến độ; cần xem điều kiện xử lý cụ thể. |
| Dùng log đăng nhập để phát hiện xâm nhập, rồi chuyển log sang bảng chấm điểm nhân viên. | Chuyển từ an toàn thông tin sang đánh giá nhân sự; không nên coi là cùng mục đích. |

## 10. Purpose specification và thông báo minh bạch

Một **hồ sơ mục đích nội bộ** thường chi tiết hơn **thông báo cho cá nhân**, nhưng hai bản phải nhất quán về hoạt động thực tế. Nếu nội bộ định dùng dữ liệu cho dự đoán hành vi mà thông báo chỉ nói “cung cấp khóa học”, cần đánh giá và khắc phục khoảng cách trước khi thực hiện.

### Từ mô tả nội bộ sang cách nói dễ hiểu

**Mô tả nội bộ:** “Hệ thống ghi `course_id`, `lesson_id`, trạng thái hoàn thành và `learner_id` để khôi phục tiến độ học của tài khoản đăng nhập trong các khóa mà tài khoản tham gia”.

**Cách diễn đạt hướng người dùng:**

> Chúng tôi lưu bài học gần nhất và tiến độ hoàn thành của bạn để bạn có thể tiếp tục học khi quay lại tài khoản.

Câu trên minh họa một phần thông báo về **mục đích**, chưa bao gồm các thành phần có thể cần như danh tính bên xử lý, căn cứ, bên nhận, thời hạn lưu, quyền và kênh liên hệ. Với nhiều mục đích, nên trình bày sao cho cá nhân phân biệt được hoạt động cần cho dịch vụ với hoạt động tùy chọn hay hoạt động có tác động đáng kể.

### Không dùng “mục đích mở” để lách giới hạn

Những cách viết cần tránh hoặc rà soát lại:

- “Để cung cấp dịch vụ và **mọi mục đích liên quan**”.
- “Dùng dữ liệu cho **bất kỳ nhu cầu kinh doanh hợp pháp nào**”.
- “Để phát triển sản phẩm, nghiên cứu, phân tích, tiếp thị và **các đối tác của chúng tôi**” mà không làm rõ hoạt động.
- “Người dùng đồng ý cho phép **mọi cách sử dụng dữ liệu hiện tại và tương lai**”.

Những tuyên bố quá rộng không giúp người dùng hiểu phạm vi sử dụng, cũng không cung cấp tiêu chí cụ thể để nhóm kỹ thuật kiểm tra một cách dùng mới.

## 11. Biến mục đích thành kiểm soát kỹ thuật: Purpose by Design

Purpose specification có giá trị khi đi từ tài liệu vào thiết kế thực tế. Chỉ gắn nhãn mục đích trên giấy nhưng mọi dịch vụ đều có quyền đọc và xuất toàn bộ dữ liệu thì ranh giới dễ bị vượt qua.

### Ánh xạ từ mục đích đến luồng dữ liệu

~~~mermaid
flowchart LR
    A["Tính năng: tiếp tục bài học"] --> B["PUR-02: lưu vị trí học gần nhất"]
    B --> C["Trường tối thiểu: learner/course/lesson/progress"]
    C --> D["API và dịch vụ học tập được phân quyền"]
    D --> E["Hiển thị cho học viên có quyền"]
    B --> F["Quy tắc lưu giữ và xóa"]
    B --> G["Thông báo và quy trình quyền của chủ thể"]
    H["Yêu cầu dùng để quảng cáo"] --> I["Mục đích mới: cần đánh giá riêng"]
~~~

Các biện pháp thường được cân nhắc:

| Kiểm soát | Cách giúp giới hạn mục đích | Giới hạn cần nhớ |
|---|---|---|
| **Purpose ID trong metadata** | Mỗi luồng dữ liệu liên kết tới mục đích đã phê duyệt. | ID không tự ngăn truy cập nếu không có thực thi chính sách. |
| **Phân quyền API và tài khoản dịch vụ** | Chỉ ứng dụng/nhân sự phù hợp được dùng trường dữ liệu cần thiết. | Phải kiểm tra quyền ở backend và bản sao, không chỉ ở giao diện. |
| **Tách dữ liệu theo ngữ cảnh và tenant** | Tránh dùng nhầm dữ liệu khóa công ty cho khóa cá nhân hoặc ngược lại. | Cần kiểm soát cả báo cáo và tệp xuất. |
| **Data contracts / kiểm tra schema** | Ngăn thêm trường mới vào sự kiện mà không có giải thích mục đích. | Không giải quyết được các mục đích mới trên trường cũ nếu thiếu quy trình thay đổi. |
| **Phân loại và gắn nhãn trường dữ liệu** | Hỗ trợ rà soát PII, mức nhạy cảm và danh sách hệ thống được nhận. | Nhãn “ẩn danh” phải có đánh giá thực tế về khả năng tái nhận diện. |
| **Quản lý quyền chọn theo mục đích** | Áp dụng việc tham gia/rút lại đồng ý khi hoạt động dựa trên cơ chế ấy. | Không thay thế việc xác định căn cứ và quyền phù hợp cho những mục đích khác. |
| **Lịch lưu giữ theo purpose** | Giảm giữ dữ liệu sau khi mục đích hoặc nghĩa vụ hợp lệ kết thúc. | Cần rà soát bản sao, backup, BI, đối tác và ngoại lệ lưu giữ. |
| **Đánh giá thay đổi và nhật ký quyết định** | Tạo điểm dừng khi thêm cách dùng, bên nhận hoặc loại dữ liệu. | Hiệu lực phụ thuộc vào quy trình thực thi và người chịu trách nhiệm. |

### Ví dụ giả mã kiểm tra mục đích

~~~text
function authorizeProcessing(actor, dataset, requestedPurpose, action):
    spec = loadApprovedPurpose(requestedPurpose)
    assert spec.isCurrent
    assert spec.covers(dataset.subjectContext, dataset.category)
    assert spec.allowedActions.contains(action)
    assert actor.hasPermission(dataset.scope, action)
    assert processingConditionsSatisfied(spec, dataset)
    assert restrictionsAndRetentionAllow(action, dataset)
    logDecision(actor, dataset.reference, requestedPurpose, action)
    return ALLOW
~~~

Đây chỉ là **mô hình tư duy**. Trong triển khai, quyền của actor, căn cứ xử lý, trạng thái đồng ý khi áp dụng, ngoại lệ, luồng chuyển dữ liệu và kiểm soát audit cần được thiết kế theo kiến trúc thực tế. `ALLOW` từ hệ thống kỹ thuật không tự thay thế đánh giá pháp lý về việc xử lý.

## 12. Vai trò các bên và mục đích khi chia sẻ dữ liệu

Một mục đích được xác định trong sản phẩm không mặc nhiên cho phép một đối tác dùng dữ liệu cho mục đích riêng. Trước khi chia sẻ, cần làm rõ:

1. **Bên nhận là ai**, có vai trò gì với từng hoạt động: xử lý theo chỉ dẫn, kiểm soát độc lập hoặc cùng quyết định mục đích trong hệ thống pháp luật có áp dụng.
2. **Mục đích của bên nhận** có nằm trong phạm vi đã xác định hay là một mục đích mới?
3. **Dữ liệu nào** thật sự cần chuyển; có thể loại trường, giảm độ chi tiết hoặc dùng tổng hợp không?
4. **Căn cứ, minh bạch và lựa chọn** của chủ thể dữ liệu được xác định, triển khai như thế nào?
5. **Phạm vi lưu giữ, nhà thầu phụ, chuyển xuyên biên giới, bảo vệ và xóa/trả dữ liệu** được điều chỉnh ở đâu?
6. **Ai chịu trách nhiệm** giải quyết yêu cầu quyền, thay đổi mục đích, sự cố và kiểm tra tính tuân thủ?

**Ví dụ:** LearnHub thuê nhà cung cấp email chỉ để gửi thông báo hoàn thành khóa. Việc nhà cung cấp tự sử dụng danh sách học viên cho quảng cáo của họ có thể là một hoạt động khác, đòi hỏi đánh giá mục đích, vai trò và điều kiện xử lý riêng. Tên “đối tác” không quyết định họ được làm gì với dữ liệu.

### Data lineage giúp thực thi purpose specification

**Data lineage (nguồn gốc và đường đi dữ liệu)** ghi lại dữ liệu được tạo ở đâu, đi qua những hệ thống nào, được biến đổi, kết hợp và xuất ở đâu. Khi liên kết mỗi đường đi hoặc tập dữ liệu với mục đích xử lý, đội kỹ thuật có thể phát hiện:

- Một sự kiện thu thập có thêm trường ngoài phạm vi mục đích.
- Một bảng phân tích được dùng cho mục đích mới nhưng chưa có hồ sơ đánh giá.
- Một đối tác nhận nhiều trường dữ liệu hơn mức cần thiết.
- Một bản sao vẫn tồn tại sau khi thời hạn lưu hoặc yêu cầu hợp lệ kết thúc.

Lineage giúp kiểm kê, nhưng vẫn cần người chịu trách nhiệm xác định tính cần thiết, điều kiện xử lý và biện pháp bảo vệ.

## 13. Purpose specification và thời hạn lưu giữ

Mô tả mục đích rõ ràng giúp trả lời **khi nào nhu cầu xử lý kết thúc**. Tuy nhiên, nhu cầu sản phẩm kết thúc không có nghĩa mọi dữ liệu phải xóa cùng thời điểm: một số dữ liệu có thể có nghĩa vụ giữ hoặc căn cứ xử lý khác, cần xác định riêng.

| Mục đích | Tín hiệu mục đích kết thúc | Việc phải quyết định |
|---|---|---|
| Hiển thị tiến độ cho khóa đang học | Khóa hoàn thành, ngừng sử dụng hoặc quan hệ dịch vụ thay đổi theo chính sách. | Có tiếp tục cho học viên xem lịch sử không; tiêu chí và thời hạn lưu là gì? |
| Xử lý hoàn tiền | Quy trình hoàn tiền hoàn tất. | Chứng từ cần giữ bao lâu theo nghĩa vụ hợp lệ; phần dữ liệu hỗ trợ nào không còn cần? |
| Gửi bản tin tiếp thị | Người đăng ký rút đồng ý/đổi lựa chọn hoặc mục đích gửi kết thúc. | Ngừng gửi, đồng bộ với nhà cung cấp; xử lý dữ liệu tiếp thị và bằng chứng lựa chọn theo quy định. |
| Điều tra một ticket hỗ trợ | Ticket được giải quyết và hết giai đoạn cần hỗ trợ hợp lệ. | Có thời hạn lưu nhằm xử lý khiếu nại, bảo đảm chất lượng hoặc nghĩa vụ khác không? |
| Phát hiện truy cập bất thường | Hoàn tất nhu cầu an toàn trong kỳ được chính sách xác định. | Đặt lịch hết hạn cho log; xem ngoại lệ khi đang điều tra sự cố. |

Không nên gán một thời hạn chung cho toàn bộ bảng `users` nếu các loại bản ghi hoặc mục đích khác nhau có quy tắc riêng. Cần tính đến dữ liệu sao chép trong kho phân tích, công cụ hỗ trợ, file xuất, cache, backup và đối tác; chỉ xóa trên giao diện không đủ để khẳng định đã hoàn tất trong toàn bộ phạm vi.

## 14. Khi nào cần đánh giá tác động quyền riêng tư?

Việc xác định mục đích là đầu vào quan trọng cho **Privacy Impact Assessment (PIA)** và, trong những trường hợp pháp luật áp dụng yêu cầu, **Data Protection Impact Assessment (DPIA)**. Không phải mọi thay đổi nhỏ đều tự động cần DPIA, nhưng nên rà soát kỹ khi mục đích mới có khả năng thay đổi đáng kể tác động đến cá nhân.

Các dấu hiệu cần xem xét sớm:

- Thu hoặc suy luận thông tin nhạy cảm cho một hoạt động chưa có trong mục đích trước đó.
- Theo dõi hành vi ở mức chi tiết cao hoặc kết hợp dữ liệu từ nhiều ngữ cảnh.
- Dùng kết quả mô hình để phân loại, chấm điểm hoặc ra quyết định có ảnh hưởng lớn đến người.
- Chia sẻ dữ liệu cá nhân với đối tác mới, nhất là khi bên nhận tự quyết định mục đích.
- Chuyển dữ liệu từ chức năng vận hành sang giám sát nhân viên hoặc quảng cáo cá nhân hóa.
- Mở rộng xử lý tới trẻ em hoặc những nhóm có rủi ro cần bảo vệ tăng cường.

PIA/DPIA giúp kiểm tra **tính cần thiết**, lựa chọn ít xâm phạm, mức rủi ro và biện pháp giảm thiểu. Nhưng một bản đánh giá đã được lập không tự động hợp thức hóa một mục đích xử lý thiếu căn cứ hoặc không phù hợp.

## 15. Tình huống thực hành: từ ghi tiến độ đến dự đoán bỏ học

**Bối cảnh:** LearnHub lưu `learner_id`, mã bài, trạng thái hoàn thành và thời điểm học cuối để học viên tiếp tục khóa đang học. Hồ sơ ban đầu nêu:

> PUR-02 — Ghi nhận vị trí và trạng thái học gần nhất để người dùng đăng nhập có thể tiếp tục khóa đã tham gia.

Sau ba tháng, nhóm Data muốn huấn luyện mô hình AI dự đoán “nguy cơ bỏ học”, gửi kết quả cá nhân cho quản lý doanh nghiệp mua gói đào tạo và chuyển lịch sử sự kiện đến một nhà cung cấp mô hình.

### Phân tích thay đổi

| Vấn đề | Mục đích đã ghi | Đề xuất mới | Việc cần đánh giá |
|---|---|---|---|
| **Kết quả** | Học viên tiếp tục học từ bài gần nhất. | Dự đoán nguy cơ bỏ học theo cá nhân. | Đây có phải mục đích mới, điều kiện xử lý tiếp theo là gì? |
| **Đối tượng hưởng đầu ra** | Chính học viên. | Quản lý đào tạo của doanh nghiệp. | Quyền truy cập, kỳ vọng và thông báo của học viên ra sao? |
| **Dữ liệu** | Vị trí bài và trạng thái hoàn thành. | Sự kiện chi tiết, thời điểm, điểm và có thể cả ticket. | Trường nào thực sự cần, có thể giảm độ hạt hoặc bỏ trường? |
| **Bên nhận** | Dịch vụ học tập nội bộ. | Nhà cung cấp mô hình và quản trị viên doanh nghiệp. | Vai trò, hợp đồng, mục đích riêng của bên nhận, chuyển dữ liệu? |
| **Rủi ro** | Sai tiến độ hiển thị. | Dự đoán sai, phân loại bất lợi, giám sát ngoài kỳ vọng. | Có cần PIA/DPIA, kiểm soát chất lượng và đánh giá tác động? |
| **Lưu giữ** | Theo vòng đời của tiến độ học. | Dữ liệu huấn luyện, mô hình và đầu ra dự đoán. | Phát sinh bản sao và quy tắc lưu/xóa mới nào? |

Không thể chỉ sửa văn bản từ “tiếp tục bài học” thành “tiếp tục và phân tích mọi hành vi” rồi xem như đã giải quyết. Nhóm cần xác định **PUR-09 — mục đích dự đoán nguy cơ bỏ học** nếu phù hợp sau đánh giá, làm rõ từng trường, kết quả, bên nhận, điều kiện và lựa chọn của học viên.

### Ví dụ mô tả mục đích mới để đưa đi đánh giá

> “Phân tích trạng thái hoàn thành và nhịp học trong những khóa do doanh nghiệp phân công để ước lượng học viên có nguy cơ không hoàn tất đúng hạn, nhằm hỗ trợ người phụ trách đào tạo chủ động đề xuất trợ giúp; kết quả dự đoán chỉ cung cấp cho nhóm được phê duyệt trong phạm vi chương trình và không tự động quyết định kỷ luật hoặc đánh giá nhân sự”.

Mô tả này **tốt hơn** vì nêu đầu ra, dữ liệu, ngữ cảnh và giới hạn, nhưng chưa chứng minh được phép triển khai. Vẫn cần đánh giá căn cứ xử lý, trách nhiệm giữa LearnHub và khách hàng doanh nghiệp, độ chính xác, rủi ro, thông báo, thời hạn lưu và điều kiện xử lý với nhà cung cấp AI. Tài liệu mục đích là **đầu vào cho quyết định**, không phải phê duyệt thay thế.

### Nếu doanh nghiệp đề xuất mở rộng thêm?

Giả sử quản lý muốn dùng điểm dự đoán trên để **chấm điểm năng suất nhân viên**. Dù dữ liệu và mô hình đã tồn tại, cách dùng này có đầu ra và tác động khác: không thể mặc nhiên coi là một phần mục đích hỗ trợ học tập. Cần ghi một đề xuất mới, đánh giá riêng mối quan hệ lao động, kỳ vọng của cá nhân, các điều kiện xử lý và rủi ro ra quyết định.

## 16. Các lỗi thường gặp khi xác định mục đích

1. **Viết mục đích quá rộng:** “vận hành, cải thiện và các mục đích khác”. Không có ranh giới thực chất để kiểm tra cách dùng mới.
2. **Chỉ mô tả công nghệ:** “dùng Kafka, data lake, dashboard và AI”. Đây là phương tiện xử lý; chưa nêu kết quả với dữ liệu cá nhân.
3. **Nhầm mục đích với căn cứ:** “mục đích là thực hiện hợp đồng” mà không diễn giải tính năng hoặc kết quả xử lý.
4. **Nhầm mục đích với sự đồng ý:** “khách đã tick checkbox nên có thể dùng dữ liệu”. Điều kiện đồng ý và phạm vi mục đích vẫn phải được xem xét.
5. **Gộp các mục đích khác bản chất:** đưa email đăng nhập, hóa đơn, quảng cáo, chống gian lận vào một nhãn “quản lý tài khoản”.
6. **Thu trước rồi hợp thức hóa sau:** nhóm đã gửi sự kiện đến đối tác phân tích trước khi quyết định thực sự cần dữ liệu gì.
7. **Không phân biệt bối cảnh B2B/B2C:** lịch sử khóa người học tự mua bị dùng trong báo cáo tiến độ cho doanh nghiệp đang thuê tài khoản học.
8. **Không ghi ranh giới người nhận:** một nhà cung cấp nhận dữ liệu theo chỉ dẫn nhưng tự dùng dữ liệu cho mục đích khác mà không được đánh giá.
9. **Không cập nhật khi đổi công năng:** sử dụng dữ liệu cũ để dự đoán, giám sát hoặc đánh giá cá nhân mà chưa kiểm tra mục đích mới.
10. **Đặt mục đích nhưng không ràng buộc hệ thống:** các đội vẫn có quyền xuất toàn bộ bảng dữ liệu cho bất kỳ tác vụ nào.
11. **Không nối mục đích với lưu giữ:** dữ liệu và bản sao tồn tại vô thời hạn dù chức năng ban đầu đã kết thúc.
12. **Coi giả danh hoặc tổng hợp là luôn ngoài phạm vi:** dữ liệu giả danh vẫn có thể liên kết với cá nhân; nhóm thống kê nhỏ có thể tái nhận diện.

## 17. Bài tập tự kiểm có lời giải

**Tình huống:** ứng dụng yêu cầu tên, email, ngày sinh, vị trí GPS và nhật ký click để “cá nhân hóa học tập”. Nhóm sản phẩm thực chất muốn triển khai ba tính năng: lưu bài học dở dang, gợi ý khóa phù hợp với những khóa đã hoàn tất và gửi email giới thiệu khóa mới.

**Câu hỏi 1:** Có nên giữ mục đích “cá nhân hóa học tập” duy nhất không?

**Gợi ý đáp án:** Nên tách ít nhất các cách dùng có đầu ra và điều kiện khác nhau: lưu tiến độ để tiếp tục học, gợi ý khóa trong ứng dụng và gửi nội dung tiếp thị qua email. Sau khi tách mới xác định dữ liệu cần, căn cứ, quyền truy cập, thời hạn và cơ chế lựa chọn phù hợp.

**Câu hỏi 2:** Trường nào có thể loại bỏ ở tính năng lưu bài dở dang?

**Gợi ý đáp án:** Ngày sinh và vị trí GPS chính xác thường không cần; nhật ký click chi tiết cũng thường không cần nếu đã có mã bài gần nhất và trạng thái tiến độ. Cần đánh giá nhu cầu thực tế trước khi thu.

**Câu hỏi 3:** Một mục đích đã mô tả đủ cụ thể có bảo đảm được phép xử lý chưa?

**Gợi ý đáp án:** Chưa. Mục đích là một trong các yếu tố phải xác định; vẫn cần đánh giá căn cứ xử lý và các điều kiện liên quan, thông báo, quyền của chủ thể, biện pháp bảo vệ và trách nhiệm các bên.

**Câu hỏi 4:** Sau khi có dữ liệu tiến độ, một nhà cung cấp đề nghị dùng cho huấn luyện mô hình quảng cáo. Có thể triển khai ngay không?

**Gợi ý đáp án:** Không thể mặc nhiên. Cần ghi rõ mục đích mới, đánh giá điều kiện sử dụng tiếp theo, loại dữ liệu, bên nhận, rủi ro, hợp đồng, thông báo, lựa chọn và khả năng giảm/không chuyển dữ liệu.

## 18. Checklist viết purpose specification

Trước khi chốt biểu mẫu, tính năng, API thu thập sự kiện hoặc hợp đồng chia sẻ dữ liệu cá nhân:

- [ ] Mục đích đã được **ghi nhận trước khi thu thập hoặc triển khai cách dùng** tương ứng?
- [ ] Có diễn đạt được **kết quả cụ thể**, thay vì chỉ dùng từ “phân tích”, “cải thiện” hoặc “mục đích kinh doanh”?
- [ ] Đã tách những mục đích có **đầu ra, bên nhận, điều kiện và tác động khác nhau**?
- [ ] Đã xác định **chủ thể, ngữ cảnh B2C/B2B/nhân viên/đối tác** và nguồn dữ liệu?
- [ ] Mọi trường và độ chi tiết dữ liệu có **lý do cần thiết** cho mục đích đã ghi?
- [ ] Đã xác định **căn cứ xử lý**, thông báo và cơ chế lựa chọn/đồng ý khi cần, theo quy định áp dụng?
- [ ] Đã ghi **bên kiểm soát, bên xử lý, bên nhận**, luồng chuyển và giới hạn sử dụng dữ liệu?
- [ ] Có **phân quyền, kiểm soát API, hợp đồng hoặc quy tắc hệ thống** để ngăn cách dùng ngoài mục đích?
- [ ] Đã xác định **thời hạn hoặc tiêu chí lưu giữ**, trường hợp ngoại lệ và cách xử lý bản sao, xóa, ẩn danh khi phù hợp?
- [ ] Có cơ chế tiếp nhận và giải quyết **quyền của chủ thể dữ liệu** gắn với từng hoạt động?
- [ ] Các mục đích mới hoặc thay đổi dữ liệu, bên nhận, đối tượng sử dụng có **quy trình đánh giá lại**, xem nhu cầu PIA/DPIA?
- [ ] Hồ sơ có **Owner, phiên bản, ngày rà soát và liên kết** tới chính sách, luồng dữ liệu, đánh giá liên quan?

**Ghi nhớ:** Purpose specification là việc trả lời **“xử lý dữ liệu cá nhân để đạt kết quả cụ thể nào?”** ở độ rõ đủ để mọi bên có thể hiểu, kiểm tra và giới hạn. Một mục đích được xác định tốt là cơ sở để lựa chọn dữ liệu tối thiểu, thông báo trung thực, kiểm soát chia sẻ, đánh giá cách dùng tiếp theo và kết thúc vòng đời lưu giữ đúng lúc. Mục đích phải được duy trì cùng sản phẩm và luồng dữ liệu, không chỉ được viết một lần rồi bỏ quên.
