# Thiết kế để người dùng kiểm soát lựa chọn

> **Chương:** Privacy by Design  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến minh bạch, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.  
> **Trọng tâm:** Thiết kế sản phẩm và kiến trúc để người dùng **hiểu, thực hiện, thay đổi và kiểm chứng** các lựa chọn về dữ liệu của mình. Lựa chọn cần có hiệu lực thực tế, không chỉ là một công tắc trên giao diện.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **quyền kiểm soát lựa chọn**, **sự đồng ý**, **tùy chọn sản phẩm**, **quyền của chủ thể dữ liệu** và **quyền truy cập bảo mật**.
2. Chọn **mặc định bảo vệ quyền riêng tư (privacy by default)** phù hợp với mục đích đã xác định, thay vì bắt người dùng tự phát hiện và tắt mọi hoạt động không cần thiết.
3. Thiết kế một **privacy center** dễ tìm, dễ hiểu, có lựa chọn theo mục đích và giải thích kết quả khi bật/tắt.
4. Nhận diện **dark patterns**, thao tác gây áp lực và lựa chọn thiếu thông tin; thiết kế đường từ chối, thay đổi và rút lại không gây cản trở không phù hợp.
5. Chuyển lựa chọn UI thành **chính sách được thực thi ở backend, event pipeline, SDK, batch, cache và bên xử lý**, có cơ chế kiểm tra đúng trạng thái và phạm vi.
6. Xử lý nhất quán lựa chọn giữa web/mobile, tài khoản/thiết bị, người chưa đăng nhập, nhiều phiên, dữ liệu đã lưu và trường hợp hệ thống lỗi.
7. Kiểm chứng thiết kế bằng **bài kiểm thử chức năng, kiểm thử quyền riêng tư, chỉ số chất lượng và PIA/DPIA** khi cần.

## 1. Một nút “Tắt theo dõi” có thực sự cho người dùng kiểm soát?

Một nền tảng học trực tuyến có trang **“Quyền riêng tư của tôi”**. Người học B thấy ba công tắc:

- “Gợi ý khóa học dựa trên lịch sử học”.
- “Phân tích cách tôi sử dụng ứng dụng”.
- “Nhận email giới thiệu khóa học”.

B tắt cả ba. Giao diện chuyển sang màu xám và hiện “Đã lưu”. Nhưng khi kiểm tra network, ứng dụng vẫn gửi sự kiện click tới SDK phân tích; backend vẫn tạo gợi ý theo từng tài khoản; một chiến dịch email đã xếp hàng vẫn tiếp tục gửi.

Ở tình huống này, ứng dụng **có vẻ có lựa chọn** nhưng chưa trao **quyền kiểm soát có hiệu lực**. Ngược lại, nếu B từ chối cá nhân hóa và hệ thống xóa luôn tiến độ học đang cần cho chức năng học tiếp, thiết kế cũng có vấn đề vì gộp nhầm hai mục đích.

> **Một lựa chọn có ý nghĩa cần thỏa ba mặt:** người dùng **hiểu mình đang chọn gì**, có thể **thay đổi quyết định một cách hợp lý**, và hệ thống **thực thi nhất quán trong đúng phạm vi đã nêu**.

Đó là tinh thần của **Privacy by Design**: thiết kế bảo vệ dữ liệu từ yêu cầu sản phẩm, mô hình dữ liệu, giao diện, API và vận hành; không đợi đến khi sản phẩm đã phát hành mới gắn thêm một màn hình “Cài đặt privacy”.

## 2. “Kiểm soát lựa chọn” không đồng nghĩa “mọi xử lý phải xin đồng ý”

Đây là điểm nền tảng để tránh thiết kế sai cả pháp lý lẫn kỹ thuật.

### 2.1. Năm khái niệm cần tách

| Khái niệm | Người dùng có thể làm gì? | Điều tổ chức cần làm |
| --- | --- | --- |
| **Sự đồng ý (consent)** | Chủ động cho phép hoặc rút lại việc xử lý dựa trên consent trong phạm vi áp dụng | Đáp ứng điều kiện hợp lệ, ghi nhận theo mục đích, thực thi rút lại và chứng minh khi cần |
| **Tùy chọn sản phẩm (preference)** | Chọn cách ứng dụng hiển thị hoặc hoạt động | Tôn trọng cấu hình; xác định liệu tùy chọn cũng là consent hay không thay vì tự suy |
| **Quyền của chủ thể dữ liệu** | Gửi yêu cầu truy cập, sửa, xóa, phản đối/hạn chế hoặc quyền khác khi áp dụng | Xác minh hợp lý, đánh giá phạm vi, thực hiện và phản hồi theo luật |
| **Quyền cấp bởi hệ điều hành** | Cho/không cho phép thiết bị truy cập vị trí, camera, micro... | Không vượt quyền thiết bị; còn phải đánh giá mục đích và căn cứ xử lý |
| **Quyền truy cập trong ứng dụng (authorization)** | Quyết định ai được xem/chỉnh sửa dữ liệu trong một số bối cảnh | Phân quyền server-side, kiểm tra người dùng/tài nguyên/quan hệ hợp lệ |

Không thể đồng nhất “người dùng bật công tắc” với “đã có căn cứ hợp pháp để xử lý mọi dữ liệu”. Cũng không nên tạo popup “Đồng ý để đăng nhập” cho hoạt động thực sự có căn cứ khác, rồi khiến người dùng tưởng họ có thể rút consent để loại bỏ mọi nghĩa vụ lưu giữ.

### 2.2. Ví dụ các mục đích của nền tảng học

| Hoạt động | Kiểm soát người dùng có thể cần | Điều phải xác định trước |
| --- | --- | --- |
| Lưu tiến độ học để tiếp tục ở bài trước | Chỉnh sửa/xóa theo quyền và điều kiện áp dụng; cấu hình học tập nếu có | Căn cứ xử lý phục vụ tính năng, thời hạn và chủ sở hữu |
| Gợi ý cá nhân hóa tùy chọn | Bật/tắt gợi ý; thay đổi tín hiệu hoặc sở thích nếu được hỗ trợ | Mục đích, dữ liệu sử dụng, căn cứ, tác động tới đầu ra |
| Email quảng cáo | Đăng ký/hủy và quản lý chủ đề | Quy định consent/opt-out và truyền thông điện tử theo thị trường |
| SDK phân tích tùy chọn | Bật/tắt trước khi hoạt động khi cần | Có phụ thuộc consent hoặc điều kiện tương tự không; gửi trường nào cho vendor |
| Hiển thị hồ sơ công khai | Chọn phạm vi người xem khi tính năng cho phép | Mặc định phù hợp, phân quyền, chỉ số tìm kiếm và cache |
| Bảo vệ đăng nhập khỏi tấn công | Kênh thông tin, quyền liên quan; không giả tạo tùy chọn làm vô hiệu bảo mật thiết yếu | Căn cứ và mức dữ liệu cần thiết cho an ninh, bảo vệ quyền |
| Yêu cầu xóa dữ liệu | Cổng yêu cầu quyền, xác minh và theo dõi kết quả | Quyền, ngoại lệ, nơi giữ dữ liệu, retention và cách phản hồi |

**Điểm mấu chốt:** mô hình thiết kế phải dựa trên **mục đích và cơ sở xử lý đã xác định**, không phải một danh sách tùy chọn UX tạo ra tùy hứng.

## 3. Privacy by Design và Privacy by Default giải quyết vấn đề gì?

**Privacy by Design** đưa yêu cầu bảo vệ quyền riêng tư vào thiết kế và vận hành toàn bộ vòng đời. **Privacy by Default** nhấn mạnh rằng chỉ dữ liệu cá nhân cần thiết cho một mục đích cụ thể mới được xử lý theo cấu hình mặc định, dựa trên đánh giá và luật áp dụng.

Trong khuôn khổ GDPR, **Điều 25** đề cập bảo vệ dữ liệu theo thiết kế và theo mặc định. Đây là một ví dụ pháp lý hữu ích để học cách chuyển nguyên tắc thành sản phẩm; không có nghĩa mọi tổ chức ở mọi thị trường đều áp dụng nguyên Điều 25 với cùng điều kiện.

### 3.1. Ba phương án khởi tạo

| Phương án | Trải nghiệm | Đánh giá thiết kế |
| --- | --- | --- |
| **Mọi mục đích tùy chọn đều bật sẵn** | Người dùng phải tìm và tắt từng công tắc | Có thể tạo thu thập quá mức, lựa chọn thiếu thực chất hoặc không đáp ứng điều kiện consent khi áp dụng |
| **Các mục đích tùy chọn cần consent được chờ lựa chọn hợp lệ** | Tính năng phụ thuộc mục đích đó chưa hoạt động trước khi có điều kiện | Thường phù hợp hơn khi consent là yêu cầu để kích hoạt; cần UX dễ hiểu và không ép buộc |
| **Chỉ hoạt động thiết yếu theo căn cứ được đánh giá; tùy chọn riêng được kiểm soát** | Người dùng dùng chức năng cốt lõi mà không bị mặc định kéo vào mọi hoạt động bổ sung | Cách tiếp cận tốt khi gắn với hồ sơ mục đích, căn cứ và dữ liệu tối thiểu |

Không áp đặt một quy tắc “tất cả công tắc đều tắt” cho mọi tính năng: có những hoạt động thực sự cần để cung cấp dịch vụ hoặc thực hiện nghĩa vụ được phép. Quan trọng là **không dùng cấu hình mặc định để mở rộng thu thập ngoài mục đích cần thiết**.

### 3.2. Privacy by Default không chỉ là trạng thái của nút

Khi người dùng chưa chọn phân tích tùy chọn, privacy by default cần thể hiện ở:

- SDK chưa bắt đầu thu hoặc gửi dữ liệu cần consent.
- Event bus không phát những sự kiện không cần thiết tới consumer tùy chọn.
- API không trả trường dư thừa cho frontend hoặc vendor.
- Batch không đưa tài khoản vào tập dữ liệu mục đích bổ sung.
- Dashboard không mặc định hiển thị dữ liệu cá nhân cho nhiều người hơn mức cần.
- Hồ sơ không mặc định công khai hoặc được tìm kiếm nếu không phù hợp.
- Retention và phạm vi chia sẻ được giới hạn theo mục đích đã xác định.

Giao diện, API và lưu trữ phải cùng theo **một chính sách có thể kiểm chứng**.

## 4. Bảy nguyên tắc thiết kế để người dùng thật sự kiểm soát

### 4.1. Rõ mục đích (purpose clarity)

Mỗi lựa chọn nêu một kết quả có thể hiểu: “Dùng tiến độ để đề xuất khóa học” rõ hơn “Cho phép nâng cao trải nghiệm”. Không gộp quảng cáo, đo lường và chia sẻ với đối tác vào một nhãn chung.

### 4.2. Lựa chọn hạt mịn hợp lý (meaningful granularity)

Người dùng có thể chọn từng mục đích hoặc phạm vi có khác biệt thực chất. Không cần biến mọi trường dữ liệu thành một công tắc riêng gây quá tải; mức tách phải theo **quyết định có ý nghĩa đối với người dùng**, phù hợp với điều kiện pháp lý.

### 4.3. Mặc định hạn chế (protective defaults)

Khi một hoạt động tùy chọn cần consent, không tự giả định có đồng ý. Những hoạt động cần thiết cho dịch vụ phải được giải thích và giới hạn tương ứng.

### 4.4. Đối xứng và không gây áp lực (fair choice architecture)

Không tạo đường đồng ý một lần bấm trong khi đường từ chối/rút phải qua nhiều màn hình không hợp lý. Không dùng ngôn ngữ đe dọa hoặc mặc định mở lại tùy chọn.

### 4.5. Dễ thay đổi và có tính phục hồi (reversibility)

Có đường thay đổi quyết định khi điều kiện cho phép, ghi nhận và áp dụng kịp thời. Tránh cấu trúc “chọn một lần là mãi mãi”.

### 4.6. Thực thi xuyên hệ thống (enforceability)

Không chỉ đổi trạng thái trên UI: backend, consumer, queue, cache, SDK và vendor phải thực hiện đúng mục đích và thời điểm có hiệu lực.

### 4.7. Có thể giải thích, kiểm tra và sửa sai (accountability)

Tổ chức cần biết phiên bản lựa chọn, trạng thái, tác vụ thực thi, sự cố đồng bộ và quyền thực hiện yêu cầu của người dùng; đồng thời lưu bằng chứng **vừa đủ**, không theo dõi hành vi quá mức.

Bảy nguyên tắc bổ sung nhau. Một màn hình đẹp nhưng dữ liệu vẫn truyền đi trái phạm vi thì chưa đạt; một backend an toàn nhưng khiến người dùng không thể tìm đường thay đổi lựa chọn cũng chưa đạt.

## 5. Bắt đầu từ bản đồ “mục đích → dữ liệu → lựa chọn → bên nhận”

Trước khi vẽ màn hình, lập bảng cho từng hoạt động xử lý.

| Câu hỏi | Ví dụ với gợi ý khóa học |
| --- | --- |
| **Mục đích** | Đề xuất khóa học phù hợp theo tiến độ tự chọn |
| **Căn cứ/điều kiện xử lý** | Được Privacy/Legal xác định theo khu vực và bối cảnh |
| **Dữ liệu cần** | Chủ đề đã hoàn thành, sở thích tự chọn, tham chiếu tài khoản ở mức phù hợp |
| **Dữ liệu không cần** | GPS liên tục, raw IP, lịch sử thanh toán nếu không phục vụ mục đích |
| **Bên nhận** | Recommendation Service và kho dữ liệu được phê duyệt |
| **Lựa chọn hiển thị** | Bật/tắt gợi ý từ tiến độ; có thể chỉnh sở thích |
| **Mặc định** | Không bật xử lý tùy chọn cần consent khi chưa có lựa chọn hợp lệ |
| **Khi tắt** | Ngừng dùng dữ liệu để tạo/hiển thị gợi ý cá nhân hóa trong phạm vi áp dụng |
| **Dữ liệu lịch sử** | Đánh giá retention, yêu cầu xóa/hạn chế và dữ liệu dẫn xuất |
| **Bằng chứng** | Policy version, lựa chọn có hiệu lực và kết quả service thực thi |
| **Chủ sở hữu** | Product Owner, Privacy và Engineering có trách nhiệm rõ |

Không đưa ra một công tắc “Cho phép mọi đối tác” nếu **danh sách đối tác, mục đích và dữ liệu chia sẻ** còn mơ hồ.

### 5.1. Tài sản đầu ra cần có

- Bản đồ dữ liệu qua các service boundary.
- Danh mục các mục đích và căn cứ xử lý được duyệt.
- Bản mô tả lựa chọn/điều kiện điều khiển từng mục đích.
- Dữ liệu nhận, dữ liệu xuất, phạm vi chia sẻ và retention.
- Quy tắc mặc định và khi thay đổi lựa chọn.
- Các trường hợp không có lựa chọn vì căn cứ xử lý khác, kèm kênh thực hiện quyền phù hợp.
- Kịch bản kiểm thử để chứng minh hoạt động xử lý không vượt phạm vi.

Bản đồ này là **hợp đồng giữa UX, Product, Privacy, Backend và Data**, không phải tài liệu chỉ được đọc khi có kiểm toán.

## 6. Thiết kế thông điệp: nói điều người dùng thực sự cần biết

Người dùng không cần hiểu từng implementation detail để chọn, nhưng phải biết **tác động thực tế của lựa chọn**.

### 6.1. Một cấu trúc trình bày dễ hiểu

Với mỗi lựa chọn, có thể hiển thị:

1. **Tên rõ nghĩa:** “Gợi ý khóa học từ tiến độ của bạn”.
2. **Tác dụng khi bật:** “Dùng các chủ đề bạn đã hoàn thành để đề xuất bài liên quan”.
3. **Tác dụng khi tắt:** “Không dùng tiến độ học cho gợi ý cá nhân hóa này”.
4. **Nhóm dữ liệu liên quan:** tiến độ, sở thích tự chọn.
5. **Bên nhận chính:** service nội bộ hoặc nhà cung cấp liên quan khi cần thông báo.
6. **Nơi thay đổi:** ngay tại privacy center; lưu lại không gây cản trở không hợp lý.
7. **Liên kết giải thích chi tiết:** privacy notice và kênh thực hiện quyền dữ liệu.

### 6.2. So sánh hai kiểu văn bản

**Mơ hồ:**

> “Cho phép chúng tôi tối ưu hóa dịch vụ và đối tác dựa trên dữ liệu để mang đến trải nghiệm vượt trội.”

Người dùng không biết có quảng cáo, theo dõi hành vi, định vị hay chia sẻ dữ liệu hay không.

**Rõ hơn:**

> “Cho phép dùng các chủ đề và bài học bạn đã hoàn thành để gợi ý khóa học tiếp theo trong ứng dụng. Tùy chọn này không bật email quảng cáo. Bạn có thể thay đổi lựa chọn bất cứ lúc nào tại Cài đặt quyền riêng tư.”

Thông điệp trên chỉ là ví dụ; thông tin thực tế phải khớp cách xử lý được triển khai và điều kiện pháp luật áp dụng. Nếu có nhà cung cấp bên ngoài hoặc tác động đáng kể, không được giấu chi tiết quan trọng sau một nhãn “đề xuất”.

## 7. Privacy Center: mô hình giao diện cho phép kiểm soát theo mục đích

Một privacy center hữu ích không chỉ là nơi đặt liên kết chính sách. Nó có thể tổng hợp **các lựa chọn tùy chọn, phạm vi chia sẻ, hồ sơ hiển thị công khai, lịch sử quyết định và đường thực hiện quyền**.

### 7.1. Bố cục minh họa

~~~text
QUYỀN RIÊNG TƯ VÀ DỮ LIỆU CỦA BẠN

Lựa chọn dữ liệu
  [Tắt] Phân tích hành vi tùy chọn
         Dùng các sự kiện tương tác để cải thiện sản phẩm.
         Xem loại dữ liệu và nhà cung cấp.
  [Bật] Gợi ý khóa học dựa trên tiến độ
         Dùng các chủ đề đã học để đề xuất bài liên quan.
         Không bao gồm email quảng cáo.
  [Tắt] Email giới thiệu khóa học
         Nhận thông điệp quảng cáo qua email.

Hiển thị hồ sơ
  Phạm vi: Chỉ tôi / Người trong nhóm / Công khai
  Xem trước hồ sơ với từng quyền xem.

Dữ liệu và quyền
  Xem và cập nhật dữ liệu tài khoản
  Tìm hiểu cách dữ liệu được dùng/chia sẻ
  Gửi yêu cầu về dữ liệu cá nhân
  Liên hệ bộ phận quyền riêng tư
~~~

**Đây là wireframe bằng chữ**, không phải khẳng định mọi sản phẩm đều cần cùng tùy chọn. Cần xác định căn cứ xử lý, nhóm người dùng, bối cảnh và cách các lựa chọn được thực thi.

### 7.2. Tách cài đặt nhanh và nội dung giải thích

- **Mức đầu:** nhóm lựa chọn, trạng thái hiện hành, hệ quả chính và thao tác rõ.
- **Mức chi tiết:** loại dữ liệu, mục đích, bên nhận, retention, kênh quyền, phiên bản thông báo.
- **Mức hỗ trợ:** câu hỏi thường gặp, kênh privacy, tình huống bị khóa tài khoản hoặc cần người đại diện.

Đây là **progressive disclosure**: người dùng không bị nhấn chìm bởi nội dung dài, nhưng không mất khả năng xem chi tiết thiết yếu **trước khi quyết định**.

### 7.3. Trạng thái không phải luôn chỉ “Bật/Tắt”

| Trạng thái UX | Khi nào có thể cần | Cách thể hiện |
| --- | --- | --- |
| Chưa lựa chọn | Mục đích cần người dùng đưa ra quyết định | Không biểu diễn như đã bật; không chạy mục đích cần consent |
| Đã cho phép | Có lựa chọn hợp lệ còn trong phạm vi | Hiển thị trạng thái và cách thay đổi |
| Đã từ chối | Người dùng chọn không cho phép | Không tự hiện lại thành bật sau khi tải trang |
| Đã rút lại | Từng cho phép và sau đó rút | Ghi nhận đúng lịch sử; không dùng lại grant cũ |
| Đang lưu | Đã thao tác nhưng backend chưa xác nhận | Không nói “đã thành công” quá sớm |
| Không thể xác định | Mất mạng hoặc trạng thái authoritative không truy cập được | Cảnh báo rõ và xử lý theo policy bảo vệ; không tự cho phép tùy chọn |
| Không áp dụng | Không có hoạt động này hoặc không dựa trên cơ chế lựa chọn đó | Giải thích vì sao và hướng thực hiện quyền khác |

## 8. Privacy by Default cho hồ sơ và tính năng chia sẻ

Quyền kiểm soát không chỉ liên quan consent. **Phạm vi người có thể xem dữ liệu** cũng cần thiết kế có ý nghĩa.

### 8.1. Ví dụ hồ sơ học viên

Người học có thể chia sẻ chứng chỉ với nhà tuyển dụng hoặc công khai bảng thành tích. Thay vì mặc định toàn bộ hồ sơ được hiển thị công khai, có thể:

- Đặt **phạm vi phù hợp với mục đích và kỳ vọng** khi tạo tài khoản.
- Cho xem trước thông tin sẽ xuất hiện với người ngoài.
- Chọn từng đối tượng hoặc nhóm thông tin phù hợp khi có chức năng chia sẻ.
- Tạo liên kết chia sẻ có phạm vi/thời hạn/khả năng thu hồi khi cần.
- Phân biệt “đã ẩn trong UI” với “API và search index không còn trả dữ liệu”.
- Không tự chia sẻ dữ liệu điểm số nhạy cảm chỉ vì người dùng công khai tên hiển thị.

### 8.2. Các cấp độ chia sẻ minh họa

| Phạm vi | Quyền nhìn thấy | Điều cần kiểm tra |
| --- | --- | --- |
| **Chỉ tôi** | Tài khoản hiện tại và vai trò quản trị được phép theo chức năng | Endpoint server-side thật sự chặn người khác; không lộ qua cache/search |
| **Nhóm được chỉ định** | Chỉ thành viên được cấp quyền phù hợp | Kiểm tra membership, chuyển nhóm, thu hồi quyền |
| **Người có liên kết** | Người nắm liên kết truy cập trong điều kiện đã xác định | Token đủ mạnh, hạn sử dụng/thu hồi và nguy cơ chia sẻ lại |
| **Công khai** | Có thể được xem rộng hơn, thậm chí index bởi công cụ tìm kiếm | Cảnh báo hệ quả thực tế; kiểm tra nguồn dữ liệu và cách hạn chế sau khi đổi quyền |

Hệ thống không nên gọi một liên kết không thể đoán là “hoàn toàn riêng tư” nếu bất kỳ người nào có liên kết cũng xem được. Mô tả phải đúng với quyền truy cập thật và rủi ro được chia sẻ lại.

## 9. Phát hiện và tránh dark patterns

Một thiết kế có nhiều nút chưa chắc có lựa chọn công bằng. **Dark patterns** có thể ép, làm mệt mỏi hoặc đánh lừa người dùng để họ đưa ra quyết định ngoài ý muốn.

| Mẫu không phù hợp | Biểu hiện | Thiết kế thay thế |
| --- | --- | --- |
| **Preselected consent** | Tích sẵn ô tùy chọn trước khi người dùng lựa chọn | Yêu cầu hành động rõ ràng khi consent là điều kiện áp dụng |
| **Forced bundling** | Chỉ có “Đồng ý tất cả” cho cả chức năng cốt lõi, quảng cáo và vendor | Tách mục đích và giải thích hoạt động cần thiết riêng |
| **Obstructive opt-out** | Bật một lần bấm, tắt phải gửi email/chờ gọi điện | Đường thay đổi tương xứng và dễ tìm |
| **Confirmshaming** | Nút “Không, tôi không quan tâm trải nghiệm tốt hơn” | Ngôn ngữ trung tính và dễ hiểu |
| **False urgency** | “Nếu không đồng ý ngay, tài khoản sẽ bị mất” dù không đúng | Chỉ nêu hệ quả thực tế, không đe dọa |
| **Repeated nagging** | Liên tục hiện popup mời bật lại sau khi đã từ chối | Tôn trọng quyết định, hạn chế nhắc lại không cần thiết |
| **Hidden recipient** | Nói “đối tác tin cậy” nhưng không giải thích bên nhận quan trọng | Công bố thông tin cần thiết về bên nhận và mục đích |
| **Deceptive toggles** | UI báo OFF nhưng network vẫn gửi dữ liệu | Kiểm thử end-to-end và công khai trạng thái thực thi |
| **Unclear scope** | Người dùng tắt email quảng cáo nhưng quảng cáo qua push vẫn chạy từ cùng mục đích | Phân biệt kênh, mục đích và phạm vi tác dụng của từng lựa chọn |

Không dùng **tỷ lệ người bật công tắc** làm tiêu chí duy nhất để đánh giá UX. Một giao diện ép người dùng đồng ý có thể tạo “conversion cao” nhưng làm giảm tính tự nguyện và khả năng kiểm soát.

### 9.1. Thử nghiệm usability nên hỏi gì?

- Người dùng có tìm thấy đường từ chối hoặc thay đổi không?
- Họ có hiểu việc tắt một lựa chọn sẽ dừng hoạt động gì?
- Họ có nhầm giữa “ngừng dùng dữ liệu cho gợi ý” và “xóa tiến độ học” không?
- Họ có biết vendor nào nhận dữ liệu khi cần?
- Người dùng dùng bàn phím, màn hình nhỏ hoặc trình đọc màn hình có hoàn tất được không?
- Sau khi rời màn hình và quay lại, trạng thái có chính xác không?
- Khi lỗi mạng, thông báo có trung thực và hướng dẫn thao tác tiếp không?

## 10. Thông báo theo ngữ cảnh: hỏi đúng lúc, đúng phạm vi

Một ứng dụng có thể hỏi hàng loạt quyền ngay khi người dùng vừa tạo tài khoản. Người dùng chưa trải nghiệm tính năng thường khó hiểu vì sao cần dữ liệu.

**Just-in-time notice** hiển thị thông tin gần thời điểm tính năng phát sinh nhu cầu, nhưng không được dùng để thu thập hoặc chia sẻ dữ liệu trước khi điều kiện xử lý được đáp ứng.

### 10.1. Ví dụ ba ngữ cảnh

**Khi bật gợi ý cá nhân hóa:** giải thích dùng những tín hiệu học nào, mục đích và cách tắt; chỉ kích hoạt phần xử lý phụ thuộc consent sau khi có lựa chọn hợp lệ.

**Khi chia sẻ chứng chỉ:** hiển thị bản xem trước, người nhận/phạm vi, thời hạn liên kết và nút thu hồi nếu tính năng hỗ trợ.

**Khi cấp quyền vị trí:** nếu ứng dụng chỉ cần múi giờ học, nên cho chọn múi giờ thay vì xin GPS. Nếu một tính năng thực sự cần vị trí thiết bị, giải thích lý do và giới hạn thu thập.

### 10.2. Có cần popup mỗi lần dùng không?

Không nhất thiết. Việc xin lại liên tục có thể gây mệt mỏi hoặc tạo áp lực. Cần quản lý lựa chọn còn hiệu lực theo phạm vi, luật áp dụng và thay đổi đáng kể của hoạt động xử lý. Người dùng luôn nên có **đường thay đổi dễ tìm** khi quyền hoặc tính năng liên quan cho phép.

### 10.3. Luôn giữ đường tới thông báo đầy đủ

Thông báo ngắn không thay thế mọi nghĩa vụ minh bạch. Nên dẫn tới nội dung chi tiết về mục đích, dữ liệu, bên nhận, thời hạn, quyền, liên hệ privacy và các thông tin pháp lý áp dụng.

## 11. Chuyển lựa chọn thành chính sách có thể kiểm tra bằng code

Một công tắc UI không phải nguồn sự thật của hoạt động xử lý. Backend cần mô hình hóa lựa chọn cùng **policy theo mục đích**.

### 11.1. Mô hình hợp đồng mục đích

~~~yaml
purpose_id: in_app_recommendations
purpose_version: "2.0"
description_for_user: "Gợi ý khóa học dựa trên tiến độ học"
processing_activity_id: personalized_recommendation

legal_review:
  jurisdiction_scope: determined_per_deployment
  legal_basis: approved_basis_required
  user_choice_required: determine_from_applicable_conditions

allowed_data_categories:
  - completed_learning_topics
  - selected_learning_interests

disallowed_data_categories:
  - precise_gps_location
  - authentication_tokens
  - unrelated_payment_details

authorized_recipients:
  - recommendation_service

default_control:
  when_valid_choice_required: disabled_until_valid_choice
  when_state_unknown: do_not_enable_optional_processing

effect_of_disable:
  new_personalization: stop
  queued_jobs: recheck_policy_before_execution
  cached_personalized_outputs: apply_approved_invalidation_rule
  existing_derived_data: assess_retention_and_rights

governance:
  owner: learning_product_team
  privacy_review: required_for_purpose_or_recipient_change
  retention_policy: approved_policy_reference_required
~~~

**Đây là YAML minh họa**, không phải cơ sở pháp lý tự động. Các giá trị `approved_basis_required` và `determine_from_applicable_conditions` phải được thay bằng quyết định thực tế. Không được dùng một nhãn `privacy_approved=true` mà thiếu hồ sơ về dữ liệu, mục đích và điều kiện xử lý.

### 11.2. Chính sách không nên phụ thuộc duy nhất vào client

Client có thể gửi `purpose_id` để diễn đạt thao tác, nhưng **không được tự chọn một mục đích hợp pháp** cho request. Server phải kiểm tra:

1. Chủ thể có được xác thực hoặc xác định phạm vi hợp lệ không?
2. Caller có quyền thực hiện đúng operation và đối với tài nguyên đó không?
3. Hoạt động xử lý có nằm trong danh mục/policy đã duyệt không?
4. Với hoạt động phụ thuộc consent/lựa chọn, trạng thái hiện hành có đáp ứng điều kiện không?
5. Những trường và bên nhận có nằm trong allowlist không?
6. Chính sách retention và xử lý dữ liệu dẫn xuất có được áp dụng không?

**Client OFF** có thể cần được thực thi ngay trong ứng dụng cho SDK cục bộ; **server OFF** bảo đảm các xử lý còn tiếp diễn ở backend được chặn, khi điều kiện áp dụng đòi hỏi.

## 12. Kiến trúc triển khai quyền kiểm soát xuyên hệ thống

~~~mermaid
flowchart LR
    U["Người học"] --> UI["Privacy Center<br/>Web / Mobile"]
    UI --> API["Choice API"]
    API --> REG[("Purpose + Notice Registry")]
    API --> LED[("Choice Event Ledger")]
    API --> CUR[("Current Choice State")]
    LED --> OUT["Transactional Outbox"]
    CUR --> PDP["Policy Decision Point"]
    OUT --> BUS["Event Broker"]
    BUS --> SDK["SDK Config / Sync"]
    BUS --> ANA["Analytics Consumer"]
    BUS --> REC["Recommendation Consumer"]
    BUS --> VEN["Vendor Coordinator"]
    PDP --> PEP["Enforcement Gate"]
    PEP --> ANA
    PEP --> REC
    PEP --> VEN
    ANA --> WH[("Reporting Warehouse")]
    REC --> CACHE[("Recommendation Cache")]
    VEN --> V["Approved Vendor"]
    UI --> RIGHTS["Data Rights Request"]
    RIGHTS --> OPS["Privacy Operations"]
    OPS --> LED
~~~

Sơ đồ nhấn mạnh ba lớp khác nhau:

- **Policy/registry:** mục đích, dữ liệu và điều kiện đã được xác định.
- **Choice state:** người dùng đã chọn gì, hiệu lực cho mục đích và phạm vi nào.
- **Enforcement:** nơi hệ thống thực sự quyết định có được thu, gửi, lưu, biến đổi, công bố hoặc dùng dữ liệu không.

Không có yêu cầu bắt buộc phải tách thành các microservice tương ứng. Một ứng dụng đơn khối vẫn có thể thực hiện cùng nguyên tắc nếu tách trách nhiệm và kiểm soát đúng.

### 12.1. PDP và PEP

**Policy Decision Point (PDP)** trả lời “hoạt động này được phép theo policy đã duyệt và trạng thái liên quan không?”.  
**Policy Enforcement Point (PEP)** thực thi kết quả: không thu, không gửi, không truy vấn, không chạy batch, không cho phép xem hoặc không gọi vendor.

Nếu một PEP bỏ qua quyết định vì “đường đi này chỉ là cron job”, quyền kiểm soát của người dùng có thể bị vô hiệu. Cần lập danh sách đầy đủ **tất cả entry point** của cùng một mục đích, gồm API đồng bộ, async consumer và job định kỳ.

## 13. Thiết kế API lựa chọn: đúng chủ thể, đúng mục đích, đúng thời điểm

Một endpoint mô phỏng:

~~~http
PUT /v1/privacy/choices/in_app_recommendations
Authorization: Bearer <access-token>
Idempotency-Key: example-choice-001
Content-Type: application/json

{
  "choice": "DENIED",
  "expected_revision": 17
}
~~~

Với hành động đồng ý, server có thể yêu cầu thêm **phiên bản thông báo và bối cảnh hành động** phù hợp để ghi bằng chứng nếu đó là điều kiện xử lý. Với thay đổi/từ chối/rút lại, không được bắt người dùng khai thông tin không cần thiết hoặc tái đồng ý với một mục đích để cho phép tắt nó.

### 13.1. Quy tắc backend

~~~text
function changePrivacyChoice(authContext, purposeId, newChoice, requestId):
    subject = resolveAuthorizedSubject(authContext)
    purposePolicy = getApprovedPurposePolicy(purposeId)

    requirePurposeExists(purposePolicy)
    requireChoiceActionAllowed(subject, purposePolicy, newChoice)
    requireIdempotencyKey(requestId)

    if previousResultExists(subject, requestId):
        return previousResult

    if newChoice == GRANTED:
        requireValidConsentOrChoiceEvidenceIfApplicable(subject, purposePolicy)

    within_transaction:
        current = lockChoice(subject, purposeId)
        nextRevision = current.revision + 1
        appendChoiceEvent(subject, purposeId, newChoice, nextRevision, nowUTC())
        updateCurrentChoice(subject, purposeId, newChoice, nextRevision)
        enqueueChoiceChangedEvent(subject, purposeId, newChoice, nextRevision)

    return confirmedState(nextRevision)
~~~

Đây là **mã giả nguyên tắc**, không bảo đảm một sự đồng ý hợp lệ chỉ qua việc ghi `GRANTED`. Điều kiện pháp lý, nội dung giao diện, quyền của trẻ em/người đại diện và mục đích phải được đánh giá riêng.

### 13.2. API xử lý dữ liệu phải kiểm tra lại

~~~text
function createPersonalizedRecommendation(subject, request):
    policy = getApprovedPolicy("in_app_recommendations")
    choice = getCurrentValidChoice(subject, policy)

    if policy.requiresValidConsent and choice is not VALID_GRANT:
        return NON_PERSONALIZED_ALTERNATIVE

    features = selectApprovedMinimumFeatures(subject, policy)
    result = computeRecommendation(features)
    saveOnlyApprovedOutput(result, policy.retentionRule)
    return result
~~~

Một **phương án không cá nhân hóa** có thể cho phép sản phẩm tiếp tục hữu ích mà không ép người dùng phải bật hoạt động tùy chọn. Nếu tính năng thực sự không có phương án không dùng dữ liệu, cần giải thích đúng giới hạn chức năng thay vì đe dọa ngừng toàn bộ dịch vụ.

## 14. Bật/tắt có hiệu lực khi dữ liệu đã nằm trong queue, cache và vendor

Một trong những lỗi khó nhất là người dùng thay đổi lựa chọn **giữa khi hệ thống đang xử lý**.

### 14.1. Dòng thời gian minh họa

~~~text
09:00  Người học đã cho phép gợi ý cá nhân hóa
09:01  Learning Service phát sự kiện hoàn thành bài
09:02  Event vào queue và chờ Recommendation Consumer
09:03  Người học tắt gợi ý; server ghi revision=21
09:04  Consumer nhận event cũ từ 09:01
09:05  Consumer kiểm tra revision=21 trước khi tạo gợi ý
09:05  Consumer bỏ qua xử lý cá nhân hóa không còn đủ điều kiện
~~~

Nếu consumer chỉ dựa trên trạng thái được chụp lúc 09:01, hệ thống có thể tiếp tục dùng dữ liệu sau khi lựa chọn có hiệu lực thay đổi. Khi tác vụ phụ thuộc consent, kiểm tra tại **thời điểm thực hiện** là một biện pháp quan trọng.

### 14.2. Kiểm soát từng bề mặt

| Thành phần | Hành vi cần kiểm soát | Bằng chứng kiểm tra |
| --- | --- | --- |
| **SDK trình duyệt/mobile** | Không khởi tạo hoặc gửi dữ liệu tùy chọn trước khi đủ điều kiện; dừng khi lựa chọn đổi | Network test, SDK state và test bộ đệm chưa gửi |
| **API xử lý** | Kiểm tra policy và subject ở server | Integration test cho trạng thái thiếu/từ chối/rút lại |
| **Event Broker** | Ghi rõ consumer và hạn payload; kiểm soát replay | Consumer registry, thử lại, DLQ và retention |
| **Batch/cron job** | Không dùng danh sách quyền đã lỗi thời | Revalidation trước khi thực hiện và test lịch chạy |
| **Cache** | Không tiếp tục trả output theo mục đích đã bị tắt nếu policy yêu cầu dừng | Invalidation/policy check tại điểm đọc |
| **Analytics** | Không ingest/biến đổi mới cho mục đích đã dừng; xét bản ghi lịch sử riêng | Pipeline audit và test dữ liệu dẫn xuất |
| **Vendor** | Ngừng truyền mới, đồng bộ yêu cầu và xác nhận đúng trạng thái | Task, kết quả callback/hợp đồng và reconciliation |
| **Backup** | Không khôi phục trạng thái lựa chọn cũ rồi tự bật xử lý | Restore test và replay/đối soát sau phục hồi |

**Tách hai câu hỏi:** xử lý **mới** phải dừng trong phạm vi nào; và dữ liệu **đã thu/đã tạo** cần giữ, xóa, hạn chế hoặc xử lý thế nào theo căn cứ và quyền áp dụng. Một công tắc không nên tự hứa “xóa hết” nếu backend chỉ ngừng thu thập.

## 15. Tính nhất quán trên nhiều thiết bị và phạm vi lựa chọn

Người dùng có thể mở ứng dụng trên điện thoại, web, tablet, cùng lúc đăng nhập nhiều phiên hoặc sử dụng chức năng khi chưa có tài khoản.

### 15.1. Có một nguồn sự thật rõ ràng

Nếu lựa chọn là **theo tài khoản**, server nên quản lý trạng thái authoritative, còn web/mobile hiển thị bản cập nhật đã xác nhận. Một thiết bị khác phải tải lại trạng thái hoặc nhận thông báo thay đổi.

Nếu lựa chọn được quản lý **theo thiết bị/trình duyệt**, phải giải thích phạm vi này. Không tự hiểu một cookie consent trên trình duyệt A là sự đồng ý cho app B hoặc mọi tài khoản.

### 15.2. Các rủi ro đa thiết bị

| Tình huống | Lỗi thường gặp | Phương án |
| --- | --- | --- |
| Mobile tắt tùy chọn, Web vẫn giữ cache GRANTED | Web tiếp tục xử lý dữ liệu | Đồng bộ revision, kiểm tra lại khi cần |
| Web gửi GRANT cũ sau khi Mobile đã WITHDRAW | Ghi đè lựa chọn mới | Expected revision, idempotency và thứ tự authoritative |
| Người dùng đổi tài khoản trên cùng thiết bị | Lựa chọn tài khoản trước áp sang tài khoản sau | Tách scope, làm sạch state theo account/identity |
| Thiết bị offline | UI báo thành công nhưng server chưa ghi | Trạng thái pending; dừng SDK cục bộ khi phù hợp, retry an toàn |
| Hết phiên đăng nhập | Không thể thay đổi lựa chọn quan trọng | Kênh privacy/khôi phục quyền truy cập phù hợp |
| Ẩn danh rồi đăng nhập | Cookie consent tự gộp vào account | Đánh giá phạm vi và quy tắc liên kết trước khi gộp |
| Thay phiên bản thông báo | Consent cũ được tự gán cho mục đích mới | Policy review, versioning và yêu cầu lựa chọn mới khi cần |

### 15.3. Không dùng đồng hồ thiết bị làm nguồn duy nhất

Client có thể ghi `action_at_client` để hỗ trợ debug, nhưng thời điểm server ghi bền và thứ tự revision cần được quản lý đáng tin cậy. Không chọn “event có timestamp lớn hơn” khi đồng hồ thiết bị có thể sai lệch.

## 16. Tôn trọng quyết định mà không tạo quá nhiều dữ liệu chứng minh

Để giải trình, nhiều tổ chức lưu toàn bộ lịch sử click, IP, user-agent, ảnh chụp màn hình hoặc nội dung tự do khi người dùng thay đổi lựa chọn. Việc này có thể vượt quá nhu cầu kiểm soát quyền riêng tư.

### 16.1. Bằng chứng nên tập trung vào điều gì?

Một event có thể cần:

~~~json
{
  "event_id": "choice-example-018",
  "subject_ref": "learner-demo-204",
  "purpose_id": "in_app_recommendations",
  "purpose_version": "2.0",
  "action": "WITHDRAW",
  "previous_state": "GRANTED",
  "new_state": "WITHDRAWN",
  "notice_ref": "learning-recommendations-vi-v3",
  "server_recorded_at": "2026-11-30T02:10:00Z",
  "effective_at": "2026-11-30T02:10:00Z",
  "revision": 18,
  "channel": "account_privacy_settings"
}
~~~

Đây là **bằng chứng minh họa**, không phải yêu cầu bắt buộc lưu tất cả trường trong mọi hệ thống. Khi lựa chọn chỉ là một preference UI không gắn căn cứ consent, mức cần giữ có thể khác. Không ghi vị trí GPS chỉ để chứng minh người dùng đã tắt một nút.

### 16.2. Bằng chứng và quyền truy cập

- Lưu sự kiện gắn mục đích, không đặt cả nội dung hồ sơ cá nhân trong event.
- Quản lý registry của văn bản thông báo đã được phát hành khi cần chứng minh.
- Hạn quyền vào lịch sử từng người; tách metric tổng hợp khỏi hồ sơ privacy.
- Có retention cho ledger, projection, cache, log và backup theo nhu cầu đã đánh giá.
- Không dùng lịch sử rút lại/từ chối để làm tập đối tượng cho tiếp thị ngoài mục đích.

**Audit evidence cũng là dữ liệu cần được bảo vệ.** Việc giữ một bản ghi để giải trình không tạo quyền dùng nó cho mọi mục đích về sau.

## 17. Khi người dùng thay đổi lựa chọn, dữ liệu cũ xử lý ra sao?

Người dùng có thể hỏi: “Tôi đã tắt gợi ý rồi, hồ sơ cá nhân hóa trước đây có còn không?”. Đây là câu hỏi phải được **thiết kế đáp án từ đầu**, không chờ support xử lý thủ công.

### 17.1. Ba tình huống khác nhau

| Tình huống | Quyết định xử lý cần xem xét | Điều không được hứa tùy tiện |
| --- | --- | --- |
| Ngừng một luồng tùy chọn dựa trên consent | Chặn xử lý mới; đánh giá dữ liệu đã thu cho mục đích đó | “Tất cả dữ liệu đã bị xóa ngay lập tức” nếu chưa có tác vụ xóa |
| Tắt chia sẻ hồ sơ công khai | Ngăn truy cập mới, cache/search/link theo policy | “Không ai có thể còn bản sao” nếu người khác đã tải về |
| Hủy email tiếp thị | Dừng gửi phù hợp và đồng bộ danh sách nhà cung cấp | “Chúng tôi đã xóa email khỏi mọi hệ thống” khi tài khoản vẫn dùng email với căn cứ độc lập |

### 17.2. Xóa và hạn chế phải được xem như workflow riêng

Nếu có yêu cầu xóa hoặc dữ liệu không còn căn cứ giữ, cần:

1. Xác định quyền và căn cứ áp dụng.
2. Truy tìm data map đến DB, dữ liệu dẫn xuất, cache, warehouse, vendor, export và backup.
3. Giao task đúng phạm vi tới từng đích.
4. Theo dõi kết quả thực thi, ngoại lệ và tác vụ chờ.
5. Phản hồi trung thực, không coi HTTP 202 hay ticket DONE là bằng chứng xóa đầy đủ.

Một sản phẩm cho phép bật/tắt nhưng **không có đường thực hiện quyền dữ liệu** khi luật yêu cầu vẫn chưa giải quyết trọn vòng đời.

## 18. Chia sẻ với đối tác: lựa chọn phải kiểm soát được bên nhận thực tế

Trong ứng dụng học trực tuyến, người dùng có thể cho phép chia sẻ một chứng chỉ với nhà tuyển dụng hoặc dùng dịch vụ gửi email từ nhà cung cấp. Hai tình huống khác nhau về mục đích và cách kiểm soát.

### 18.1. Chia sẻ có chủ đích do người dùng khởi tạo

Đối với chức năng chia sẻ chứng chỉ, giao diện nên nói rõ:

- Chứng chỉ và các trường nào được hiển thị.
- Ai có thể xem: người được mời, người có link hay công khai.
- Link có hạn sử dụng, quyền thu hồi hoặc mật khẩu không.
- Người nhận có thể tải/sao chép tài liệu hay không.
- Khi thu hồi link, điều gì ngừng truy cập mới và điều gì có thể không thu hồi được ở bản sao đã tải.

Không tạo cảm giác rằng nút **“Thu hồi”** có thể xóa một file đã bị người nhận hợp pháp tải về từ trước nếu không có cơ chế kiểm soát thực tế.

### 18.2. Chia sẻ do tổ chức vận hành

Với analytics SDK hoặc email vendor, tổ chức phải xác định **bên nhận, vai trò xử lý, mục đích, loại dữ liệu và cơ chế dừng/giới hạn** theo luật áp dụng. Người dùng từ chối SDK tùy chọn không được khiến ứng dụng vẫn gửi payload đến vendor dưới tên endpoint khác.

### 18.3. Điểm kiểm soát khi thêm vendor mới

Việc thêm một nhà cung cấp hoặc thay vai trò của bên nhận có thể làm thay đổi tính minh bạch và phạm vi lựa chọn. Trước khi kích hoạt tích hợp, cần review purpose registry, thông báo, consent khi cần, data contract, điều kiện chia sẻ, retention, quyền và kỹ thuật dừng truyền dữ liệu.

## 19. Khác biệt giữa ứng dụng cá nhân và nền tảng SaaS doanh nghiệp

Một nền tảng đào tạo có thể cung cấp tài khoản trực tiếp cho người học hoặc làm dịch vụ cho trường học/doanh nghiệp.

### 19.1. Cần phân biệt quyền kiểm soát theo vai trò xử lý

- Với **tài khoản người dùng trực tiếp**, tổ chức có thể quyết định một số mục đích cho tài khoản và quản lý lựa chọn tương ứng theo luật áp dụng.
- Với **dữ liệu học tập do tổ chức khách hàng quyết định mục đích**, nhà cung cấp có thể xử lý theo chỉ dẫn/hợp đồng. Không nên để một công tắc cho phép học viên tự vô hiệu hóa nghĩa vụ hoặc thao tác mà bên có thẩm quyền đã quyết định hợp lệ.
- Một sản phẩm có thể có **nhiều vai trò** đồng thời theo từng hoạt động: vai trò đối với telemetry vận hành khác vai trò đối với điểm số của khách hàng doanh nghiệp.

Cách thiết kế phù hợp là **bản đồ vai trò × mục đích × bên quyết định × người được phép thay đổi**. Khi cá nhân muốn thực hiện quyền, phải có kênh chuyển tới bên chịu trách nhiệm hoặc hỗ trợ theo luật/hợp đồng.

### 19.2. Tránh công tắc tạo kỳ vọng sai

Một nút “Xóa mọi dữ liệu đào tạo công ty” trên tài khoản nhân viên có thể tạo kỳ vọng không thể đáp ứng nếu những bản ghi đó thuộc phạm vi nghĩa vụ/căn cứ khác. Thay vào đó, giao diện nên hướng dẫn **gửi yêu cầu dữ liệu** để đánh giá đúng quyền, hoặc cung cấp các lựa chọn thực sự thuộc quyền kiểm soát của người dùng.

Điều này **không phải** lý do để loại bỏ mọi cơ chế privacy cho học viên doanh nghiệp; cần phân tách quyền thực sự, giải thích minh bạch và có kênh xử lý phù hợp.

## 20. Bảo vệ trẻ em và người dùng cần hỗ trợ đặc biệt

Thiết kế cần xét người dùng có thể khó hiểu thông báo, có mức tự chủ hoặc điều kiện pháp lý khác nhau.

### 20.1. Người dùng là trẻ em

- Dùng ngôn ngữ đơn giản, trực tiếp và phù hợp độ tuổi.
- Không thiết kế thúc đẩy chia sẻ công khai hoặc cá nhân hóa sâu như lựa chọn mặc định.
- Xác định quy tắc về sự đồng ý của người đại diện và quyền của trẻ theo luật áp dụng.
- Kiểm tra người đại diện có thẩm quyền khi cần, nhưng tránh thu thập giấy tờ quá mức.
- Không coi nút “Đồng ý của phụ huynh” có thể thay thế mọi nghĩa vụ riêng về dữ liệu trẻ em.

### 20.2. Khả năng tiếp cận

Một privacy center nên hỗ trợ bàn phím, màn hình nhỏ, công nghệ đọc màn hình, nhãn rõ và thứ tự điều hướng hợp lý. Màu xanh/đỏ không được là cách duy nhất biểu diễn trạng thái. Người dùng cần có thể hoàn tất từ chối/rút lại với công nghệ hỗ trợ.

### 20.3. Người dùng không thể đăng nhập

Người mất tài khoản vẫn có thể cần liên hệ để thực hiện quyền. Không yêu cầu đăng nhập để chỉ **đọc thông báo quyền riêng tư hoặc tìm đầu mối liên hệ**. Các thao tác có rủi ro tiết lộ/chỉnh sửa dữ liệu có thể cần xác minh phù hợp.

## 21. Cân bằng chống lạm dụng và quyền kiểm soát của người dùng

Một hệ thống bảo vệ quyền riêng tư cũng cần ngăn:

- Người lạ đổi lựa chọn của tài khoản khác.
- Client sửa payload để tự cho rằng một purpose đã có consent.
- Cross-site request forgery (CSRF) trong API đổi cài đặt.
- IDOR làm thay đổi trạng thái hoặc xem dữ liệu của người khác.
- Callback/vendor event giả mạo.
- Replay GRANT cũ sau khi người dùng đã WITHDRAW.
- Bot gửi hàng loạt yêu cầu thay đổi nhằm gây gián đoạn.
- Quyền quản trị mở quá rộng và chỉnh sửa trạng thái không có dấu vết.

### 21.1. Kiểm soát kỹ thuật phù hợp

| Nguy cơ | Cách bảo vệ |
| --- | --- |
| Thay đổi lựa chọn của người khác | Xác thực và kiểm tra quyền server-side theo chủ thể/tài nguyên |
| Thao tác giả mạo qua trình duyệt | Cơ chế chống CSRF phù hợp với mô hình session/cookie |
| Retry và sự kiện đảo thứ tự | Idempotency key, revision/conditional update và nguồn authoritative |
| Xem lịch sử lựa chọn rộng | RBAC/ABAC, log truy cập và nguyên tắc tối thiểu quyền |
| Client tự gắn `legal_basis=consent` | Policy registry được phê duyệt tại server, không tin client |
| Vendor không nhận thay đổi | Outbox, retry, reconciliation và điểm chặn dữ liệu outbound |
| Lộ nội dung yêu cầu quyền | Không ghi request body nhạy cảm vào telemetry, bảo vệ ticket |
| Restore trạng thái lỗi thời | Replay/đối soát lựa chọn còn hiệu lực trước khi mở job |

**Bảo mật giúp lựa chọn không bị giả mạo hoặc vượt quyền; privacy đòi lựa chọn thực sự có ý nghĩa, đúng mục đích và được tôn trọng.** Hai mặt cần thiết nhưng không thay thế nhau.

## 22. Kiểm thử end-to-end: chứng minh giao diện và backend nhất quán

Test chỉ xác nhận “người dùng bấm OFF, icon đổi màu” là chưa đủ. Cần quan sát hành vi xử lý dữ liệu.

### 22.1. Ma trận tình huống

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Người dùng mới chưa chọn analytics tùy chọn | SDK không gửi sự kiện thuộc mục đích cần consent; mặc định đúng |
| Người dùng GRANT một mục đích | Chỉ mục đích đó được kích hoạt khi đủ điều kiện; mục đích khác giữ nguyên |
| Người dùng DENY marketing | Không gửi email tiếp thị theo cơ chế lựa chọn đó; email dịch vụ độc lập được đánh giá riêng |
| Người dùng WITHDRAW gợi ý | Backend/consumer dừng xử lý mới; cache và output cũ xử lý theo policy |
| Hai mục đích dùng cùng trường tiến độ | Tắt một mục đích không tự ngừng mục đích độc lập còn hợp lệ |
| App offline khi thay đổi | UI hiển thị pending/lỗi trung thực; không tự xác nhận server đã lưu |
| Web và mobile thay đổi gần nhau | Revision ngăn trạng thái cũ ghi đè trạng thái mới |
| Queue chứa tác vụ trước khi WITHDRAW | Consumer kiểm tra lại điều kiện trước lúc thực hiện |
| Vendor trả accepted nhưng chưa applied | Hệ thống theo dõi và đối soát, không nói đã hoàn tất |
| Thay đổi purpose/notice | Không mở rộng phạm vi từ grant cũ mà chưa review hoặc lựa chọn mới khi cần |
| Chuyển sang tài khoản khác | Trạng thái không bị rò hoặc áp cho sai tài khoản |
| Người dùng chưa đăng nhập | Cookie/device scope được áp dụng đúng, không tự nối sang tài khoản |
| Bật hồ sơ công khai rồi chuyển về riêng tư | API, search, cache và link được xử lý theo phạm vi công bố |
| Gửi yêu cầu xóa dữ liệu | Có luồng quyền riêng, kết quả từng đích và phản hồi theo điều kiện |
| Khôi phục backup | Không tự kích hoạt xử lý dựa vào consent cũ |
| Thiết bị hỗ trợ truy cập | Lựa chọn và hành động từ chối/đổi trạng thái dùng được với bàn phím/screen reader |
| Người dùng trẻ em hoặc đại diện | Điều kiện thẩm quyền và giới hạn phù hợp được kiểm tra khi áp dụng |

### 22.2. Tập bất biến có thể kiểm thử tự động

~~~text
INVARIANT 1:
  Optional processing requiring valid consent
  MUST NOT run when choice is unknown, denied, withdrawn or invalid.

INVARIANT 2:
  A change for purpose A
  MUST NOT silently change independent purpose B.

INVARIANT 3:
  UI success acknowledgment
  MUST be grounded in a persisted authoritative decision.

INVARIANT 4:
  A stale GRANT event
  MUST NOT overwrite a newer WITHDRAW decision.

INVARIANT 5:
  A vendor "accepted" response
  MUST NOT be labeled "applied" without suitable evidence.

INVARIANT 6:
  A user-facing "data erased" statement
  MUST NOT be emitted solely because one database task succeeded.
~~~

Đây là các bất biến kỹ thuật định hướng. Cần điều chỉnh điều kiện từng mục đích, chính sách, semantics event và luật áp dụng, thay vì xem chúng là mã thực thi có thể copy nguyên vào production.

## 23. Đo chất lượng quyền kiểm soát thay vì chỉ đo tỷ lệ đồng ý

### 23.1. Các chỉ số về trải nghiệm

| Chỉ số | Điều muốn tìm hiểu | Sai lệch cần tránh |
| --- | --- | --- |
| Tỷ lệ người dùng tìm được Privacy Center | Tính dễ tìm | Đừng chỉ đo số lượt vào trang từ quảng cáo nội bộ |
| Thời gian hoàn tất thay đổi lựa chọn | Mức độ dễ thao tác | Thời gian nhanh không chứng minh người dùng đã hiểu |
| Tỷ lệ sai khi hiểu tác dụng của nút | Chất lượng thông tin | Không tối ưu ngôn ngữ để “dụ” bật |
| Khả năng hoàn tất trên mobile/screen reader | Tính tiếp cận | Tránh bỏ qua các nhóm có nhu cầu hỗ trợ |
| Số yêu cầu hỗ trợ do trạng thái không rõ | Chất lượng phản hồi của hệ thống | Phân tích nguyên nhân, không coi yêu cầu hỗ trợ là lỗi người dùng |

### 23.2. Các chỉ số về hiệu lực hệ thống

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ PEP kiểm tra policy trước xử lý | Khả năng bao phủ điểm thực thi |
| Tỷ lệ trạng thái các consumer khớp nguồn authoritative | Tính nhất quán dữ liệu lựa chọn |
| Độ trễ từ thay đổi có hiệu lực đến chặn luồng | Năng lực thực thi và đối soát |
| Số event xử lý sau withdrawal bị phát hiện | Chỉ báo lỗi nghiêm trọng cần điều tra |
| Số vendor chưa xác nhận thay đổi | Rủi ro ở bên nhận ngoài tổ chức |
| Tỷ lệ restore test giữ đúng lựa chọn | Độ tin cậy của backup/khôi phục |
| Số mục đích mới chưa cập nhật data map/notice | Rủi ro mở rộng xử lý ngoài thông báo |
| Số bản ghi lựa chọn/evidence quá hạn lưu | Kiểm soát vòng đời dữ liệu chứng minh |

Không nên dùng **tỷ lệ opt-in** làm KPI duy nhất. Có thể đánh giá thêm độ hiểu biết của người dùng, số sự cố sai phạm vi, độ trễ thực thi, mức dữ liệu tối thiểu và khả năng rút lại thực tế.

## 24. Đánh giá tác động và review trước khi phát hành tính năng

Một privacy setting mới có thể kéo theo nhiều thay đổi dữ liệu. Trước khi phát hành, hãy hỏi:

1. **Mục đích là gì?** Có cụ thể, tương thích với mục đích thu thập ban đầu không?
2. **Căn cứ xử lý là gì?** Có thật sự dựa trên consent hay quyền lựa chọn khác?
3. **Dữ liệu tối thiểu là gì?** Có cần timestamp chính xác, GPS, lịch sử click hoặc ID tài khoản không?
4. **Mặc định thế nào?** Hoạt động nào được phép chạy trước khi người dùng lựa chọn?
5. **Lựa chọn có thật không?** Người dùng có thể từ chối, thay đổi hoặc rút lại khi quyền cho phép không?
6. **Bên nhận nào?** SDK, vendor, data warehouse và nhà thầu phụ có thay đổi không?
7. **Điểm kiểm soát ở đâu?** Frontend, gateway, consumer, batch, queue, cache và vendor đã có PEP chưa?
8. **Dữ liệu lịch sử xử lý thế nào?** Có phải xóa, hạn chế, đổi mục đích hay giữ theo điều kiện khác không?
9. **Trẻ em/nhóm dễ bị tổn thương có liên quan không?** Có yêu cầu hoặc tác động đặc biệt?
10. **Có cần PIA/DPIA không?** Phụ thuộc quy định áp dụng và mức rủi ro; kết luận và biện pháp đã được ghi nhận chưa?
11. **Ai phê duyệt?** Product, Privacy, Legal, Security và các service owner có trách nhiệm phù hợp không?
12. **Khi nào review lại?** Có trigger khi thêm vendor, trường dữ liệu, mục đích, phạm vi chia sẻ hoặc retention không?

### 24.1. Ma trận rủi ro minh họa

| Rủi ro | Tác động | Biện pháp |
| --- | --- | --- |
| Công tắc OFF nhưng SDK vẫn gửi | Vi phạm kỳ vọng và có thể xử lý không đúng điều kiện | Kiểm soát khởi tạo SDK, test network và trạng thái authoritative |
| Gộp email, gợi ý và analytics trong một consent | Người dùng không thể kiểm soát từng mục đích | Tách mục đích và nội dung lựa chọn |
| Mặc định hồ sơ công khai | Lộ điểm số/chứng chỉ ngoài mong đợi | Privacy by default và kiểm tra API/search |
| Dark pattern ép GRANT | Lựa chọn không thực chất, tăng rủi ro tuân thủ | UX trung tính, kiểm thử khả năng từ chối |
| Queue tiếp tục chạy sau khi đã tắt | Xử lý dữ liệu vượt phạm vi còn hiệu lực | Check at execution time, revision và idempotency |
| Thêm vendor mà không cập nhật lựa chọn | Bên nhận mới ngoài kỳ vọng | Change review về mục đích, bên nhận và notice |
| Bằng chứng lưu quá nhiều định danh | Kho theo dõi mới, tăng bề mặt lộ dữ liệu | Event tối thiểu, phân quyền và retention |
| Tắt một mục đích làm mất dữ liệu của mục đích khác | Hỏng dịch vụ, tước khả năng kiểm soát chính xác | Chính sách theo mục đích, tách workflow xử lý |
| Backup khôi phục consent cũ | Quyền đã rút bị đảo ngược | Restore test và đối soát sau phục hồi |

## 25. Tình huống xuyên suốt: thiết kế Privacy Center cho LearningHub

**Bối cảnh giả định:** nền tảng `LearningHub` có 50.000 tài khoản, cung cấp khóa học, gợi ý lộ trình, email tiếp thị, thống kê sản phẩm và chia sẻ chứng chỉ.

Hiện trạng:

- Mục đích xử lý được gộp vào một cờ `allow_data_use`.
- SDK phân tích tải ngay khi trang mở, trước khi người dùng quyết định.
- Người dùng có thể bật email quảng cáo nhưng phải liên hệ support để tắt.
- Hồ sơ hoàn thành khóa học mặc định công khai, API vẫn trả điểm ngay cả khi UI ẩn.
- Marketing và Recommendation cùng đọc một bảng sự kiện chi tiết.
- Khi người dùng rút consent, một vài batch và vendor vẫn giữ danh sách cũ.

### 25.1. Thiết kế lại theo từng bước

**Bước 1 — Kiểm kê mục đích:** tách `course_progress`, `in_app_recommendations`, `marketing_email`, `optional_product_analytics` và `certificate_sharing`. Xác định chính xác hoạt động nào dựa trên consent và hoạt động nào có căn cứ khác.

**Bước 2 — Giảm dữ liệu:** chỉ dùng tiến độ và chủ đề cần thiết cho gợi ý; không gửi raw IP hoặc lịch sử thanh toán. Với thống kê xu hướng, ưu tiên tổng hợp ở mức phù hợp khi đáp ứng mục đích.

**Bước 3 — Thiết kế mặc định:** không chạy SDK/phân tích tùy chọn khi điều kiện chưa có; hồ sơ không công khai ngoài phạm vi đã xác định; email marketing không tự bật nếu luật yêu cầu lựa chọn hợp lệ.

**Bước 4 — Tạo Privacy Center:** mỗi lựa chọn có tên, mô tả tác dụng, phạm vi dữ liệu, kênh thay đổi và link tới privacy notice. Có preview khi chia sẻ chứng chỉ.

**Bước 5 — Nguồn trạng thái:** Choice API ghi event theo mục đích, phiên bản, thời gian server và revision; current projection dùng cho xử lý runtime.

**Bước 6 — Cổng thực thi:** Recommendation, Analytics SDK, Marketing Worker, API chứng chỉ và Vendor Coordinator kiểm tra policy ở điểm phù hợp, không dựa vào màu nút.

**Bước 7 — Xử lý thay đổi:** dừng xử lý mới, xử lý job/cached output và đánh giá dữ liệu lịch sử cùng yêu cầu quyền theo căn cứ áp dụng.

**Bước 8 — Kiểm thử:** trạng thái chưa chọn, từ chối, rút lại, nhiều thiết bị, lỗi mạng, queue cũ, vendor callback, dữ liệu search, restore và người dùng bị khóa tài khoản.

**Bước 9 — Đo hiệu quả:** theo dõi độ trễ thực thi, các luồng còn sai trạng thái và khả năng tìm/hiểu lựa chọn; không tối ưu chỉ để tăng số người bật.

### 25.2. Bảng trước và sau

| Khía cạnh | Trước | Sau |
| --- | --- | --- |
| Mục đích | Một cờ toàn cục | Registry theo từng mục đích |
| Dữ liệu | Các consumer đọc dữ liệu thô | Data contract tối thiểu theo mục đích |
| Mặc định | SDK và chia sẻ bật trước | Mục đích tùy chọn chỉ chạy khi có điều kiện |
| Privacy UI | Khó tìm, nút tắt không hiệu lực | Privacy Center có lựa chọn và giải thích |
| Thực thi | Client giữ trạng thái riêng | Backend policy + enforcement tại đích |
| Chia sẻ | Vendor không được theo dõi | Danh mục bên nhận và workflow thay đổi |
| Truy vết | “Bấm OFF” là coi xong | Event, revision và bằng chứng kết quả thực thi |
| Dữ liệu cũ | Không có quy trình | Đánh giá rights/retention/erasure riêng |
| Kiểm thử | Chỉ test màu nút | End-to-end kể cả network, queue, cache và restore |

### 25.3. Ba câu trả lời người dùng cần có

**“Nếu tôi tắt gợi ý, tiến độ học có bị xóa không?”**  
Giải thích rằng việc ngừng dùng tiến độ cho gợi ý là một phạm vi xử lý riêng; dữ liệu tiến độ cần cho chức năng học tiếp được đánh giá theo căn cứ riêng. Nếu có yêu cầu xóa, cung cấp đường thực hiện quyền và nêu điều kiện áp dụng.

**“Nếu tôi không bật analytics, ứng dụng có dùng được không?”**  
Giải thích tác động thực tế. Nếu tính năng analytics là tùy chọn không thiết yếu và cần consent, không nên lấy việc từ chối làm lý do khóa chức năng cốt lõi một cách không phù hợp.

**“Nếu tôi hủy chia sẻ chứng chỉ, người từng tải có còn file không?”**  
Giải thích khả năng chặn **lượt truy cập mới** qua link/hệ thống do tổ chức kiểm soát, đồng thời nói rõ giới hạn với bản sao đã tải/được lưu bởi người nhận.

## 26. Câu hỏi tự kiểm tra

**Tình huống:** nhóm Product đề xuất thay Privacy Center bằng một popup duy nhất có nút “Đồng ý tất cả” màu nổi và liên kết “Cài đặt thêm” rất nhỏ. Người dùng vừa đăng ký sẽ mặc định có hồ sơ công khai; SDK phân tích và gợi ý chạy ngay khi tải trang. Khi người dùng chọn “Tắt theo dõi”, frontend ghi `localStorage=false` nhưng backend không thay đổi.

Hãy trả lời:

1. Những điểm nào trong thiết kế trên vi phạm mục tiêu **kiểm soát lựa chọn có ý nghĩa**?
2. Privacy by Default cần được thực hiện ở những lớp nào ngoài giao diện?
3. Vì sao một cờ `allow_data_use` không phù hợp cho email, gợi ý, analytics và chia sẻ chứng chỉ?
4. Có phải mọi xử lý phải dựa vào consent và có công tắc hay không?
5. Để tắt SDK phân tích thực sự, cần kiểm tra điều gì trong network và vòng đời SDK?
6. Khi đồng ý trên mobile nhưng rút trên web, backend cần cơ chế nhất quán nào?
7. Nếu người dùng tắt gợi ý nhưng muốn giữ tiến độ học, data model cần tách gì?
8. Nếu nhà cung cấp marketing đã nhận danh sách cũ, cần quy trình gì để dừng xử lý phù hợp?
9. Làm sao cho phép chia sẻ chứng chỉ mà không tạo cảm giác mọi bản sao đã tải đều có thể bị thu hồi?
10. Những chỉ số nào phản ánh chất lượng quyền kiểm soát tốt hơn tỷ lệ bấm “Đồng ý tất cả”?

### Gợi ý đáp án

- Không để mặc định thu thập/chia sẻ ngoài mục đích cần thiết; tách mục đích, cải thiện UX từ chối và privacy notice.
- Chặn dữ liệu tại SDK, API, broker, consumer, batch, cache, warehouse và vendor khi điều kiện không còn đáp ứng.
- Xác định **căn cứ xử lý theo hoạt động**, không gọi tất cả là consent.
- Dùng authoritative choice state, revision và kiểm tra tại điểm xử lý; `localStorage` đơn lẻ không đủ.
- Tách `course_progress` khỏi `in_app_recommendations`, xử lý dữ liệu dẫn xuất theo retention/quyền riêng.
- Chia sẻ chứng chỉ cần phạm vi, preview, hạn liên kết/thu hồi và giải thích giới hạn với bản sao đã được tải.
- Đo độ trễ thực thi, lỗi sau rút, khả năng hiểu lựa chọn, tỷ lệ thành công của đường từ chối và mức dữ liệu thu thêm.

## 27. Checklist đưa vào review sản phẩm và code

### Mục đích và nội dung lựa chọn

- [ ] Đã xác định mục đích, dữ liệu, căn cứ/điều kiện xử lý và bên nhận.
- [ ] Không dùng một consent toàn cục cho các mục đích độc lập.
- [ ] Lựa chọn được mô tả bằng ngôn ngữ dễ hiểu, đúng với hoạt động hệ thống.
- [ ] Có thông tin về kết quả khi bật/tắt, quyền dữ liệu và nơi liên hệ.
- [ ] Không giả tạo consent cho hoạt động có căn cứ khác hoặc bỏ quyền áp dụng.

### Mặc định và trải nghiệm

- [ ] Mặc định chỉ xử lý phạm vi dữ liệu cần thiết theo mục đích được đánh giá.
- [ ] Hoạt động tùy chọn cần consent không chạy khi chưa có lựa chọn hợp lệ.
- [ ] Đường từ chối/thay đổi/rút lại dễ tìm, không có dark pattern.
- [ ] Chia sẻ hồ sơ/chứng chỉ có phạm vi và bản xem trước phù hợp.
- [ ] Trải nghiệm hoạt động trên mobile, bàn phím và công nghệ hỗ trợ.
- [ ] Có phương án cho người không đăng nhập, tài khoản bị khóa và người đại diện khi áp dụng.

### Backend và nhiều dịch vụ

- [ ] Có purpose registry, current choice state và policy enforcement phù hợp.
- [ ] Server kiểm tra đúng chủ thể/tài nguyên, không tin client tự khai căn cứ xử lý.
- [ ] Có idempotency/revision để chống retry và cập nhật đảo thứ tự.
- [ ] SDK, consumer, job, cache và vendor thực thi thay đổi ở thời điểm phù hợp.
- [ ] Không mở rộng xử lý khi service trạng thái lỗi hoặc chưa có điều kiện.
- [ ] Có data map theo service boundary, nơi nhận, mục đích và retention.
- [ ] Vendor mới hoặc purpose/schema mới kích hoạt privacy review.

### Vòng đời và kiểm chứng

- [ ] Dữ liệu đã thu có chính sách xử lý khi tắt mục đích; không hứa xóa toàn bộ nếu chưa thực hiện.
- [ ] Quy trình quyền dữ liệu xử lý được truy cập, sửa, xóa, phản đối hoặc rút lại theo luật áp dụng.
- [ ] Evidence tối thiểu, phân quyền và giới hạn thời hạn lưu.
- [ ] Restore backup không tự đảo ngược quyền/lựa chọn còn hiệu lực.
- [ ] Có test end-to-end về lựa chọn, luồng network, batch, vendor và dữ liệu dẫn xuất.
- [ ] Theo dõi chất lượng UX và tính hiệu lực ở backend, không chỉ đo opt-in.
- [ ] Đã xem xét PIA/DPIA, tác động đối với trẻ em hoặc nhóm cần bảo vệ khi liên quan.

## Tài liệu tham khảo định hướng

- **GDPR — Quy định (EU) 2016/679:** [Văn bản chính thức](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Điều 5 (nguyên tắc), Điều 7 (điều kiện đồng ý khi áp dụng), Điều 12–14 (minh bạch), Điều 21 (phản đối) và Điều 25 (data protection by design and by default).
- **European Data Protection Board (EDPB):** *Guidelines 4/2019 on Article 25 Data Protection by Design and by Default* — tài liệu hướng dẫn về tích hợp bảo vệ dữ liệu vào thiết kế, mặc định và biện pháp thực thi. Nên tham khảo phiên bản được công bố chính thức tại [EDPB](https://www.edpb.europa.eu/).
- **EDPB:** *Guidelines 05/2020 on consent under Regulation 2016/679* — hỗ trợ phân biệt lựa chọn thực chất, sự đồng ý và rút lại trong phạm vi GDPR.
- **Việt Nam:** Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, các quy định chi tiết và pháp luật liên quan có hiệu lực tại thời điểm triển khai. Không coi các cơ chế trong GDPR là quy tắc áp dụng tự động cho mọi hệ thống tại Việt Nam.

Các nguồn là định hướng học tập; việc thiết kế sản phẩm thực tế cần được đánh giá theo khu vực pháp lý, vai trò tổ chức, mục đích, loại dữ liệu, đối tượng người dùng và các điều kiện xử lý cụ thể.

## Ghi nhớ

**Thiết kế để người dùng kiểm soát lựa chọn là biến sự minh bạch và quyền tự chủ thành hành vi hệ thống có thể kiểm chứng.** Bắt đầu từ mục đích và dữ liệu tối thiểu, chọn **mặc định bảo vệ quyền riêng tư**, trình bày lựa chọn rõ ràng và không gây áp lực, cho phép thay đổi dễ dàng khi áp dụng, rồi thực thi nhất quán từ **UI, API, SDK, queue, batch, cache tới nhà cung cấp**. Tránh đồng nhất consent với mọi căn cứ xử lý; tách quyền rút lại, phản đối và xóa dữ liệu theo điều kiện pháp lý. Privacy by Design chỉ thành công khi **người dùng thực sự hiểu và kiểm soát được điều hệ thống làm với dữ liệu của họ**, không phải khi sản phẩm chỉ có nhiều nút bật/tắt.
