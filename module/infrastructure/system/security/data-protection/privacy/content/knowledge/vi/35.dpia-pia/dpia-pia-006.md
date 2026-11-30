# Xác định biện pháp giảm thiểu

## 1. Mục tiêu bài học và vị trí trong DPIA/PIA

Sau bài học này, người học có thể:

- Chuyển **rủi ro quyền riêng tư đã nhận diện** thành các biện pháp giảm thiểu cụ thể, có người chịu trách nhiệm và tiêu chí chứng minh hiệu quả.
- Phân biệt rủi ro ban đầu, rủi ro còn lại, nguyên nhân, đường tác động và hậu quả đối với **quyền, tự do và lợi ích của cá nhân**.
- Ưu tiên những thay đổi ở **mục đích và thiết kế xử lý dữ liệu** trước khi chỉ thêm công cụ bảo mật.
- Xác định bộ kiểm soát phù hợp cho từng giai đoạn: thu thập, sử dụng, truy cập, chia sẻ, lưu giữ, xóa và đáp ứng quyền của chủ thể dữ liệu.
- Đánh giá một biện pháp có thực sự giảm khả năng xảy ra, giảm mức độ nghiêm trọng hay chỉ tạo cảm giác an toàn.
- Lập kế hoạch triển khai, đo lường hiệu quả, đánh giá rủi ro còn lại và quyết định có thể triển khai, cần sửa thiết kế hoặc phải chuyển cấp xem xét.
- Tổ chức vòng rà soát lại khi mục đích, công nghệ, nhóm người dùng, dữ liệu hoặc bên xử lý thay đổi.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, mục tiêu là bảo vệ quyền riêng tư xuyên toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích**, **giảm thu thập**, **thông báo minh bạch**, **quyền của chủ thể dữ liệu**, **Privacy by Design**, **chia sẻ**, **lưu giữ**, **xóa** và **đánh giá tác động quyền riêng tư**. Ở chương **DPIA và PIA**, việc xác định biện pháp giảm thiểu là bước biến phân tích thành những thay đổi có thể thực hiện và kiểm chứng.

**DPIA** (*Data Protection Impact Assessment*) và **PIA** (*Privacy Impact Assessment*) là các cách tiếp cận đánh giá tác động của hoạt động xử lý dữ liệu đến quyền riêng tư. Phạm vi, tên gọi, trường hợp bắt buộc và thủ tục theo pháp luật có thể khác nhau tùy quốc gia và hoạt động. Bài này tập trung vào **phương pháp kỹ thuật và quản trị**, không đặt ra một biểu mẫu hay ngưỡng pháp lý áp dụng chung.

> **Nguyên tắc trọng tâm:** một DPIA/PIA chỉ nêu “rủi ro cao” mà không chỉ ra **sửa gì, ai sửa, kiểm tra bằng cách nào và còn rủi ro nào** thì chưa giúp sản phẩm an toàn hơn.

## 2. Biện pháp giảm thiểu là gì?

**Biện pháp giảm thiểu rủi ro quyền riêng tư** là một thay đổi về thiết kế, công nghệ, tổ chức hoặc quy trình làm giảm khả năng xảy ra hay hậu quả bất lợi của một hoạt động xử lý dữ liệu cá nhân. Nó cần gắn với một **rủi ro cụ thể** và có bằng chứng khả thi để đánh giá.

Ví dụ một ứng dụng muốn đo hiệu quả trang tìm kiếm:

- Rủi ro: lịch sử tìm kiếm thô có thể tiết lộ tình trạng sức khỏe, mối quan tâm cá nhân hoặc một danh tính có thể liên kết.
- Giảm thiểu ngay tại mục đích: chỉ đếm lượt tìm và nhóm số kết quả.
- Giảm thiểu ở thu thập: loại bỏ query_text, full URL và ID người dùng không cần thiết khỏi schema analytics.
- Giảm thiểu ở vận hành: collector từ chối property ngoài allowlist; kiểm tra network payload; giới hạn thời hạn raw event.
- Rủi ro còn lại: vẫn có thể suy luận từ nhóm quá nhỏ, thời điểm sự kiện hoặc metadata mạng. Cần đánh giá và điều chỉnh tiếp.

Một dòng ghi **“mã hóa dữ liệu”** không đủ nếu rủi ro là **thu thập quá nhiều dữ liệu**, **theo dõi sai mục đích**, **thiếu quyền lựa chọn**, **suy luận thiếu công bằng** hoặc **không thể xóa dữ liệu đã gửi cho đối tác**.

### 2.1. Bốn hướng xử lý rủi ro

| Hướng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tránh rủi ro** | Bỏ mục đích, dữ liệu hoặc hoạt động có nguy cơ không cần thiết. | Không thu âm thanh liên tục để đo số lượt mở bài học. |
| **Giảm rủi ro** | Thay đổi cách xử lý để hạn chế khả năng xảy ra hoặc mức độ tác hại. | Chỉ thu nhóm thời lượng, kiểm soát truy cập theo nhiệm vụ. |
| **Phân bổ trách nhiệm/điều kiện với bên liên quan** | Dùng hợp đồng, kiểm soát vendor, phân vai ứng phó; giúp quản lý một phần rủi ro. | Ràng buộc nhà cung cấp không sử dụng dữ liệu cho mục đích khác và có cơ chế xóa. |
| **Chấp nhận rủi ro còn lại** | Có người có thẩm quyền chấp nhận phần rủi ro vẫn còn sau khi đã xem xét. | Chấp nhận một phần sai số nhỏ trong số liệu tổng hợp sau khi kiểm tra. |

**Không thể chuyển giao toàn bộ trách nhiệm bảo vệ dữ liệu chỉ bằng hợp đồng.** Và **không được dùng “chấp nhận rủi ro” để hợp thức hóa hoạt động xử lý không đáp ứng các điều kiện bắt buộc theo pháp luật hoặc chính sách áp dụng**. Khi không có điều kiện xử lý hợp lệ hoặc tác động không thể giảm đến mức chấp nhận được, cần thay đổi hoặc dừng hoạt động.

## 3. Bắt đầu từ tác hại đối với con người

Trong đánh giá an ninh, tổ chức thường hỏi “hệ thống có mất dữ liệu, tiền hoặc uy tín không?”. DPIA/PIA cần thêm câu hỏi **“người có dữ liệu bị xử lý có thể chịu hậu quả gì?”**.

| Rủi ro kỹ thuật/quy trình | Hậu quả quyền riêng tư có thể xảy ra |
| --- | --- |
| API đọc chéo tenant | Một người lạ xem hồ sơ, mối quan hệ hoặc thông tin liên hệ của cá nhân. |
| Lộ dữ liệu sức khỏe | Kỳ thị, khó xử, phân biệt đối xử, mất niềm tin hoặc nguy cơ bị nhắm mục tiêu. |
| Định danh thiết bị kéo dài qua nhiều dịch vụ | Theo dõi hành vi và xây dựng hồ sơ ngoài mong đợi của người dùng. |
| Mô hình suy luận sai | Người dùng bị phân loại hoặc đối xử bất lợi dựa trên thông tin không chính xác. |
| Không xóa được dữ liệu tại đối tác | Dữ liệu tiếp tục tồn tại và được sử dụng sau khi mục đích kết thúc. |
| Thiếu lựa chọn thay thế cho sinh trắc học | Người không thể hoặc không muốn dùng sinh trắc bị cản trở tiếp cận dịch vụ. |
| Xử lý dữ liệu trẻ em thiếu giới hạn | Hồ sơ nhạy cảm có thể theo trẻ trong nhiều năm và ảnh hưởng quyền tự quyết. |
| Tiết lộ danh tính người nhận hỗ trợ | Gây mất an toàn, xâm phạm đời sống riêng hoặc các mối quan hệ nhạy cảm. |

Một biện pháp bảo mật có thể làm giảm nguy cơ rò rỉ nhưng không giải quyết **tính công bằng**, **khả năng tự quyết**, **minh bạch**, **khả năng tiếp cận** hoặc **tính tương xứng**. Vì vậy cần mô tả từng rủi ro bằng tác hại đối với con người.

### 3.1. Công thức phát biểu rủi ro

Sử dụng khuôn mẫu:

> Khi **[nguyên nhân/điều kiện]**, **[đường xử lý hoặc sự kiện]** có thể dẫn đến **[dữ liệu/nhóm người bị ảnh hưởng]**, gây **[hậu quả thực tế đối với cá nhân]**.

Ví dụ:

> Khi ứng dụng gửi URL đầy đủ cho hệ thống analytics bên thứ ba, query parameter có thể chứa chủ đề sức khỏe hoặc mã truy cập. Điều này có thể khiến người nhận ngoài mục đích ban đầu suy ra tình trạng sức khỏe hoặc truy cập tài khoản của người dùng.

Cách viết “Nguy cơ lộ dữ liệu” quá chung: người thiết kế khó biết cần loại trường nào, chặn đường truyền nào và đo thành công bằng gì.

## 4. Quy trình chuyển rủi ro thành biện pháp giảm thiểu

~~~mermaid
flowchart TD
    A["Mục đích và bản đồ luồng dữ liệu"] --> B["Mô tả rủi ro đối với cá nhân"]
    B --> C["Đánh giá mức rủi ro ban đầu"]
    C --> D{"Có thể loại bỏ nhu cầu xử lý?"}
    D -->|"Có"| E["Bỏ trường / bỏ luồng / đổi thiết kế"]
    D -->|"Không"| F["Chọn biện pháp kỹ thuật và tổ chức"]
    E --> G["Phân chủ sở hữu, tiêu chí kiểm chứng, thời hạn"]
    F --> G
    G --> H["Triển khai và thử nghiệm"]
    H --> I["Đánh giá rủi ro còn lại"]
    I --> J{"Đạt điều kiện và mức chấp nhận?"}
    J -->|"Chưa"| K["Thiết kế lại / chuyển cấp / tạm dừng"]
    K --> D
    J -->|"Có"| L["Phê duyệt có căn cứ và giám sát tiếp"]
~~~

Mỗi biện pháp nên đi từ **nguồn rủi ro** đến **thay đổi thiết kế** và cuối cùng là **bằng chứng kiểm chứng**. Đừng đánh giá rủi ro còn lại thấp hơn chỉ vì “đã có kế hoạch làm”: cần phân biệt **đã triển khai**, **đã thử nghiệm**, **đang chờ**, và **chỉ là đề xuất**.

### 4.1. Mẫu liên kết rủi ro và biện pháp

| Trường | Câu hỏi |
| --- | --- |
| Risk ID | Rủi ro này được quản lý bằng mã nào? |
| Data flow/asset | Dữ liệu đi từ đâu đến đâu, qua dịch vụ và bên nhận nào? |
| Nhóm chủ thể dữ liệu | Ai bị ảnh hưởng, có trẻ em/nhóm dễ bị tổn thương không? |
| Tác hại | Nếu tình huống xảy ra, hậu quả đối với họ là gì? |
| Nguyên nhân | Quyền quá rộng, schema mở, retention vô hạn, mục đích mơ hồ...? |
| Rủi ro ban đầu | Mức nghiêm trọng và khả năng xảy ra trước biện pháp mới. |
| Phương án giảm thiểu | Thay đổi cần thực hiện và vì sao có tác dụng. |
| Owner | Ai triển khai, ai xác nhận hiệu lực, ai chấp nhận rủi ro còn lại? |
| Bằng chứng | Test, cấu hình, log audit, tài liệu quyết định, kết quả vendor review. |
| Rủi ro còn lại | Còn điều gì có thể xảy ra sau biện pháp đã được chứng minh? |
| Trạng thái | Đề xuất/đang triển khai/đã xác minh/cần sửa/đã đóng. |

## 5. Nhận diện nguyên nhân gốc để chọn đúng biện pháp

Đôi khi cùng một triệu chứng xuất phát từ các nguyên nhân khác nhau.

| Triệu chứng | Nguyên nhân có thể | Biện pháp tương ứng |
| --- | --- | --- |
| Đối tác nhận hồ sơ quá đầy đủ | Producer phát toàn bộ entity nội bộ | Projection và schema theo mục đích; chỉ gửi field cần thiết. |
| Người dùng thấy dữ liệu tenant khác | Thiếu kiểm tra quyền ở cấp đối tượng | Kiểm tra actor–action–resource–tenant phía server; negative tests. |
| Yêu cầu xóa không hoàn tất | Không kiểm kê cache, queue, backup và bên nhận | Data inventory, workflow xóa, đối soát và chứng cứ hoàn tất. |
| Hệ thống có dữ liệu tìm kiếm nhạy cảm | SDK tự lấy full URL hoặc query | Route template, tắt auto-capture, collector allowlist. |
| Người dùng không hiểu việc theo dõi | Thông báo mơ hồ, lựa chọn không có hiệu lực | Mô tả theo mục đích, thiết kế lựa chọn thực thi được, test trạng thái. |
| Trẻ bị nhận diện sai | Mô hình đối sánh không phù hợp bối cảnh | Đánh giá chất lượng theo nhóm, quy trình xác minh lại, lựa chọn thay thế. |
| Phát hiện dữ liệu bị truy cập quá muộn | Thiếu audit ở đường truy cập nhạy cảm | Thêm event nghiệp vụ, kiểm log coverage, cảnh báo truy cập bất thường. |

Ví dụ nếu một dữ liệu không cần được thu thập nhưng đang nằm trong hệ thống, **mã hóa tốt hơn** không giải quyết nguyên nhân chính. **Loại dữ liệu khỏi luồng thu thập** và xử lý bản sao cũ thường giảm nhiều rủi ro cùng lúc.

## 6. Ưu tiên giảm thiểu ngay từ thiết kế

Nên chọn giải pháp ở những tầng làm giảm rủi ro về bản chất, trước khi chỉ tìm cách kiểm soát hậu quả.

### 6.1. Thứ tự câu hỏi

1. **Có cần hoạt động xử lý này không?** Có đạt mục tiêu khi không xử lý dữ liệu cá nhân hoặc không dùng dữ liệu nhạy cảm?
2. **Có thể giảm phạm vi không?** Giảm trường, số đối tượng, thời gian, độ chính xác, tần suất, người nhận hoặc vùng địa lý?
3. **Có thể xử lý tại nguồn hoặc trên thiết bị không?** Có cần truyền dữ liệu gốc tới server hoặc đối tác?
4. **Có thể chỉ dùng thống kê hoặc kết quả tối thiểu không?** Thay vì nhận toàn bộ raw dữ liệu?
5. **Có thể tách các mục đích hoặc người nhận không?** Ngăn dữ liệu cho hỗ trợ bị dùng cho quảng cáo hoặc phân tích khác.
6. **Làm sao kiểm soát truy cập, chia sẻ, lưu giữ và xóa?**
7. **Làm sao chứng minh biện pháp hoạt động?** Test tự động, kiểm tra payload, kiểm toán, báo cáo và diễn tập.

### 6.2. So sánh ba lựa chọn

Một ứng dụng muốn biết người dùng hoàn thành bài tập vận động:

| Thiết kế | Dữ liệu | Đánh giá sơ bộ |
| --- | --- | --- |
| A. Ghi hình, giữ video liên tục và dùng nhận dạng khuôn mặt | Video, đặc trưng sinh trắc, lịch sử hoạt động | Rất nhiều dữ liệu, phạm vi tác động cao; cần chứng minh sự cần thiết. |
| B. Xử lý video tức thời tại thiết bị, chỉ gửi cờ hoàn thành | Dữ liệu tạm cục bộ, cờ hoàn thành | Có thể giảm lượng dữ liệu gửi lên server; vẫn đánh giá quyền camera và rủi ro thiết bị. |
| C. Người dùng bấm xác nhận hoàn thành | Trạng thái hoàn thành | Ít xâm lấn, nhưng độ chính xác phù hợp hay không tùy câu hỏi nghiệp vụ. |

Nếu phương án C đủ cho mục tiêu, chọn C có thể hiệu quả hơn hàng loạt kiểm soát bảo vệ dữ liệu video của A. Nếu cần đo chất lượng vận động cho mục đích chuyên môn, phương án B có thể phù hợp nhưng phải đánh giá chất lượng thuật toán, khả năng sử dụng và điều kiện xử lý.

## 7. Nhóm biện pháp về mục đích và sự cần thiết

Một DPIA/PIA cần chỉ ra biện pháp giải quyết rủi ro **xử lý dữ liệu ngoài mục đích hoặc không tương xứng**.

| Rủi ro | Biện pháp | Bằng chứng kiểm chứng |
| --- | --- | --- |
| Mục đích chung chung | Viết purpose statement rõ đầu ra, phạm vi dữ liệu, người dùng và giới hạn xử lý. | Tài liệu product/privacy đã được xem xét; mapping yêu cầu–trường dữ liệu. |
| Dùng lại dữ liệu cho mục đích mới | Purpose review, tách service/đích nhận, không tự backfill dữ liệu lịch sử. | Data-flow diff, policy, danh sách destination và kết quả test. |
| Thu quá nhiều dữ liệu | Loại field hoặc chuyển sang kết quả tổng hợp; dùng allowlist schema. | Payload thực tế, schema diff, test field không được phép. |
| Thu liên tục khi chỉ cần theo sự kiện | Chuyển sang thu tại thời điểm cần, giới hạn tần suất và thời lượng. | Cấu hình cảm biến/SDK, kiểm lưu lượng và dữ liệu lưu. |
| Suy luận dữ liệu nhạy cảm ngoài dự kiến | Giới hạn feature đầu vào, loại mô hình hoặc ràng buộc mục đích. | Model review, danh mục feature và kiểm thử đầu ra. |
| Dữ liệu phụ bị đưa vào telemetry | Cấu hình SDK, tắt auto-capture, rút gọn URL và error. | Kiểm network traffic, schema event, test có dữ liệu giả. |

**Mục đích xử lý phải được mô tả và thực thi ở mức phù hợp.** Một purpose code trong log không có giá trị nhiều nếu service vẫn cho phép client gọi endpoint trả dữ liệu ngoài phạm vi đó.

## 8. Nhóm biện pháp về minh bạch và quyền tự quyết

Các rủi ro như **người dùng không biết dữ liệu được xử lý thế nào**, **không có lựa chọn thực tế** hoặc **đã từ chối nhưng hệ thống vẫn thu** thường không được giải quyết bằng mã hóa.

### 8.1. Các biện pháp có thể áp dụng

- Viết thông báo theo **mục đích và bối cảnh**, dễ hiểu, phù hợp với nhóm người dùng; giải thích nguồn, trường dữ liệu, bên nhận, thời hạn và quyền.
- Đưa thông báo tới **điểm người dùng đưa ra quyết định**, không chỉ đặt trong một tài liệu khó tìm.
- Thiết kế cơ chế đồng ý, từ chối, thay đổi hoặc rút lại lựa chọn **khi quy định và cơ sở xử lý áp dụng yêu cầu**, đồng thời kiểm tra trạng thái đó ở những điểm xử lý thực tế.
- Không kích hoạt SDK hoặc luồng chia sẻ thuộc mục đích cần điều kiện bổ sung trước khi điều kiện được xác nhận.
- Cung cấp **phương án ít xâm lấn** cho chức năng khi phù hợp, ví dụ mã truy cập thay sinh trắc học.
- Có quy trình xác minh danh tính và đáp ứng các quyền liên quan của chủ thể dữ liệu, không tiết lộ thông tin người khác.
- Thử toàn bộ luồng UI → API → queue → vendor khi lựa chọn thay đổi, kể cả sự kiện đã đưa vào hàng đợi.

### 8.2. Kiểm thử cơ chế lựa chọn

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Chưa có trạng thái cho mục đích yêu cầu đồng ý | Không phát sinh tracking hoặc thao tác xử lý thuộc mục đích chưa được phép. |
| Người dùng từ chối | Không gửi event, không tạo ID theo dõi ngoài phạm vi được phép. |
| Người dùng cho phép | Chỉ kích hoạt đúng mục đích và các trường đã khai báo. |
| Thu hồi sau khi SDK đã chạy | Dừng xử lý tiếp theo, xử lý queue/identifier và dữ liệu trước đó theo nghĩa vụ áp dụng. |
| Đổi thiết bị hoặc đăng nhập tài khoản khác | Không tự gán sai lựa chọn giữa người dùng hoặc phiên. |
| Trẻ em/đại diện hợp pháp | Điều kiện đại diện và quyền theo tuổi/bối cảnh phải được xác minh theo quy định áp dụng. |

Không giả định **mọi hoạt động xử lý đều phải dựa trên đồng ý**, hay đồng ý luôn đủ cho mọi mục đích. Cần xác định cơ sở và điều kiện xử lý theo pháp luật, loại dữ liệu và bối cảnh cụ thể.

## 9. Nhóm biện pháp về phân quyền và bảo mật dữ liệu

Khi rủi ro phát sinh do **truy cập không có thẩm quyền, rò rỉ, sửa sai hoặc mất dữ liệu**, biện pháp bảo mật là phần thiết yếu của DPIA/PIA.

| Kiểm soát | Rủi ro giảm được | Điều cần lưu ý |
| --- | --- | --- |
| Xác thực mạnh và danh tính workload | Tài khoản/ứng dụng giả mạo | Xác thực không tự xác minh mục đích hoặc quyền trên bản ghi. |
| RBAC/ABAC và quyền cấp tài nguyên | Truy cập sai vai trò, tenant, người dùng | Kiểm ở service sở hữu dữ liệu, không chỉ ở giao diện. |
| Phân tách môi trường và tenant | Một sự cố ảnh hưởng nhiều dữ liệu | Kiểm cả backup, analytics, export và job nền. |
| API projection và field-level authorization | Trả quá nhiều thông tin trong response | Không serialize nguyên entity database. |
| Mã hóa khi truyền và lưu | Nghe lén hoặc lấy cắp vật liệu lưu trữ | Kẻ có quyền giải mã vẫn có thể đọc được plaintext. |
| Quản lý khóa KMS/HSM | Lộ hoặc sử dụng sai vật liệu khóa | Giới hạn quyền decrypt, có quy trình xoay và thu hồi. |
| Rate limit và giới hạn export | Trích xuất hàng loạt dễ dàng | Không thay kiểm tra quyền theo tài nguyên. |
| Audit log truy cập | Khó phát hiện/điều tra lạm dụng | Log chỉ metadata tối thiểu, bảo vệ và có retention. |
| Secure SDLC, kiểm thử và quản lý bản vá | Lỗi lập trình và cấu hình kéo dài | Có người phụ trách, test bao phủ rủi ro cụ thể. |

### 9.1. Tránh “bảo mật hóa” mọi vấn đề quyền riêng tư

Cần phân biệt:

- **Bảo mật:** một nhân viên không có quyền đọc bệnh án đã bị hệ thống chặn.
- **Giới hạn mục đích:** ngay cả nhân viên có quyền, họ chỉ dùng dữ liệu cho nhiệm vụ được phép.
- **Giảm dữ liệu:** màn hình hỗ trợ không cần toàn bộ bệnh án.
- **Minh bạch:** người dùng được thông tin phù hợp về hoạt động xử lý.
- **Quyền:** người dùng có thể thực hiện những yêu cầu hợp lệ đối với dữ liệu của mình.

Một hệ thống có mật mã mạnh nhưng thu quá nhiều dữ liệu, giữ vô hạn và chia sẻ sai mục đích vẫn có thể mang rủi ro quyền riêng tư đáng kể.

## 10. Nhóm biện pháp trong lưu giữ, xóa và đáp ứng quyền

### 10.1. Phân biệt thời hạn theo dữ liệu và mục đích

| Vấn đề | Biện pháp cần xác định | Bằng chứng |
| --- | --- | --- |
| Raw dữ liệu lưu vô thời hạn | Retention theo mục đích và thời điểm kết thúc xử lý, TTL phù hợp. | Chính sách retention, job xóa và kiểm tra mẫu. |
| Bản sao ở nhiều hệ thống | Data inventory, lineage và bản đồ hệ thống nhận. | Danh sách nguồn–đích, kết quả đối soát. |
| Backup giữ dữ liệu sau khi xóa | Lịch lưu/loại bỏ bản sao, kiểm soát restore và quy trình xử lý sau khôi phục. | Kiểm thử restore và xử lý trạng thái xóa. |
| Dữ liệu phát lại từ queue | Giới hạn retention/replay, xét lại điều kiện trước khi xử lý. | Test replay sau yêu cầu xóa hoặc thay đổi quyền. |
| Không xác định được dữ liệu của một người | Thiết kế ID ánh xạ có kiểm soát và workflow xử lý yêu cầu. | End-to-end rights test, audit tiến độ. |
| Đối tác không xóa được | Thỏa thuận và cơ chế kỹ thuật/API xóa hoặc xác nhận xử lý. | Kết quả thử nghiệm với vendor và chứng cứ hoàn tất. |
| Audit log tự lưu nhiều PII | Chỉ giữ metadata cần thiết, quyền hạn chế và retention riêng. | Schema log, truy vấn kiểm tra và cấu hình. |

### 10.2. Crypto-erasure có phù hợp không?

**Xóa bằng mật mã (cryptographic erasure)** có thể làm dữ liệu mã hóa không còn giải mã được khi khóa phù hợp bị hủy. Tuy nhiên, nó chỉ là một biện pháp hiệu quả trong phạm vi đã thiết kế:

- Dữ liệu cần xóa phải được bảo vệ bởi khóa có phạm vi thích hợp; khóa dùng chung nhiều người có thể không cho phép xóa chọn lọc.
- Không còn plaintext có thể dùng ở bản xuất, log, cache, vendor hoặc bản sao khác.
- Khả năng khôi phục khóa qua backup và các phiên bản cũ được xử lý đúng chính sách.
- Không gây mất dữ liệu cần giữ theo nghĩa vụ hợp lệ.

Không đánh dấu yêu cầu xóa hoàn tất chỉ vì đã xóa một khóa trong KMS mà chưa đối soát bản sao và hậu quả ở các hệ thống liên quan.

## 11. Nhóm biện pháp khi chia sẻ và dùng bên thứ ba

Một dịch vụ có thể kiểm soát cơ sở dữ liệu nội bộ tốt nhưng vẫn gặp rủi ro khi dữ liệu được gửi đến nhà cung cấp analytics, cloud, bảo hiểm, trung gian thanh toán hoặc đối tác xử lý hồ sơ.

### 11.1. Cách chọn biện pháp

1. **Xem lại nhu cầu chia sẻ:** đối tác thật sự cần thông tin cá nhân nào? Có thể dùng chỉ số tổng hợp không?
2. **Giảm field ở nguồn:** API/webhook/SDK chỉ gửi schema được duyệt; không truyền toàn bộ hồ sơ rồi yêu cầu vendor tự bỏ trường dư.
3. **Xác định vai trò và trách nhiệm:** ai quyết định mục đích, ai xử lý theo chỉ dẫn, ai tiếp nhận yêu cầu quyền và sự cố.
4. **Kiểm soát người nhận tiếp theo:** subprocessor, destination phụ, việc chuyển dữ liệu qua khu vực pháp lý khác và mục đích sử dụng tiếp.
5. **Đặt điều kiện hợp đồng và kiểm tra thực tế:** quyền truy cập, bảo mật, thời hạn, xóa/trả dữ liệu, kiểm toán và thông báo sự cố.
6. **Hạn chế quyền vận hành:** credential riêng, scope tối thiểu, hạn mức, thu hồi quyền và giám sát export.
7. **Chuẩn bị cách dừng chia sẻ:** tắt destination, thu hồi link, xử lý queue, xác nhận các bản đã nhận.
8. **Đối soát quyền:** quy trình đáp ứng yêu cầu hợp lệ phải bao phủ cả bên nhận và bản sao có liên quan.

**Một hợp đồng không thay thế bằng chứng kỹ thuật.** Ví dụ một điều khoản “chỉ giữ dữ liệu 30 ngày” nên được đối chiếu với cấu hình retention thực tế, bản sao, khả năng xóa và kết quả thử nghiệm.

### 11.2. Chia sẻ xuyên biên giới

Nếu dữ liệu được xử lý tại khu vực pháp lý khác hoặc có truy cập từ quốc gia khác, nhóm phụ trách cần đánh giá yêu cầu về chuyển dữ liệu, vai trò của các bên và biện pháp bảo vệ theo quy định áp dụng. Không mặc định rằng mã hóa dữ liệu hoặc ký hợp đồng là đủ cho mọi hoạt động chuyển dữ liệu.

## 12. Nhóm biện pháp cho dữ liệu nhạy cảm và trẻ em

Dữ liệu sức khỏe, sinh trắc học, dữ liệu trẻ em và các thông tin có thể gây hậu quả lớn cần đánh giá rủi ro với bối cảnh cụ thể, thay vì chỉ tăng một điểm hệ số.

| Tình huống | Biện pháp ưu tiên | Rủi ro còn phải xét |
| --- | --- | --- |
| Thu ảnh mặt trẻ để đăng nhập | Ưu tiên xác thực thiết bị/khoá bảo mật hoặc cách ít xâm lấn khi đáp ứng mục tiêu. | Quyền đại diện, khả năng thay thế, tính công bằng, truy cập thiết bị chia sẻ. |
| Theo dõi sức khỏe liên tục | Chỉ số/thời điểm cần thiết; xử lý tại thiết bị nếu phù hợp; tách chức năng chăm sóc và phân tích. | Dữ liệu suy luận, lỗi cảm biến, hạn chế truy cập, lưu giữ. |
| AI dự đoán tình trạng nhạy cảm | Giới hạn feature, thẩm định mục đích, chất lượng và hậu quả sai. | Sai lệch, khả năng giải thích, quyền xem xét lại quyết định. |
| Chia sẻ hồ sơ trẻ với người chăm sóc | Kiểm tra tư cách đại diện, quyền từng hồ sơ và thay đổi theo thời gian. | Rủi ro tiết lộ cho người không có quyền, quan hệ gia đình nhạy cảm. |
| Lưu template sinh trắc tập trung | Xem xét đối sánh tại thiết bị, tách template, giới hạn truy cập và hủy đăng ký. | Template vẫn có thể liên kết, lạm dụng lâu dài; khó thay đổi đặc điểm sinh học. |
| Báo cáo sức khỏe theo nhóm nhỏ | Làm thô, gộp nhóm, suppression hoặc kỹ thuật phù hợp. | Tái nhận dạng từ đặc điểm hiếm và các nguồn khác. |

**Lưu ý:** một bộ dữ liệu có thể được pseudonymize nhưng vẫn là dữ liệu cá nhân khi có khả năng liên kết trở lại. Kỹ thuật nhận dạng/ẩn danh phải được đánh giá theo bối cảnh và khả năng tấn công, không chỉ theo tên thuật toán.

### 12.1. Tránh biện pháp tạo thiệt hại mới

Ví dụ yêu cầu tất cả trẻ em dùng nhận dạng khuôn mặt để hạn chế gian lận tài khoản có thể làm tăng rủi ro theo dõi, cản trở quyền tiếp cận dịch vụ hoặc phân biệt đối xử. Một biện pháp giảm rủi ro an ninh có thể tạo **rủi ro quyền riêng tư mới**, cần đưa vào cùng sổ rủi ro.

## 13. Kỹ thuật tăng cường quyền riêng tư (PETs) và giới hạn

Một số **privacy-enhancing technologies (PETs)** có thể hỗ trợ giảm xử lý dữ liệu cá nhân, nhưng hiệu quả phụ thuộc vào cấu hình và mục tiêu.

| Kỹ thuật | Phù hợp khi | Không nên hiểu nhầm |
| --- | --- | --- |
| **Pseudonymization/tokenization** | Cần tách định danh trực tiếp khỏi dữ liệu phân tích hoặc xử lý. | Không tự biến dữ liệu thành ẩn danh; bảng ánh xạ phải được bảo vệ. |
| **Aggregation** | Chỉ cần số liệu theo nhóm hoặc theo thời gian. | Nhóm quá nhỏ vẫn có thể lộ cá nhân. |
| **Generalization/bucketing** | Không cần giá trị chi tiết như vị trí chính xác hay timestamp mili giây. | Kết hợp nhiều thuộc tính vẫn có thể tái nhận dạng. |
| **Differential privacy** | Công bố/tính toán thống kê có thể thiết kế bảo đảm quyền riêng tư định lượng. | Cần cơ chế, tham số và ngân sách riêng tư được đánh giá; không chỉ thêm nhiễu tùy ý. |
| **Xử lý trên thiết bị** | Nguồn dữ liệu không cần rời thiết bị để đạt mục tiêu. | Thiết bị, đồng bộ, SDK và telemetry vẫn có rủi ro. |
| **Mã hóa và quản lý khóa** | Cần bảo vệ dữ liệu khi truyền/lưu hoặc kiểm soát khả năng giải mã. | Người dùng/ứng dụng được phép giải mã vẫn có thể sử dụng sai mục đích. |
| **Tách mục đích/tenant/khóa** | Giảm khả năng liên kết và phạm vi ảnh hưởng của một sự cố. | Cần kiểm cả cache, backup, export và đường truy cập phụ. |
| **Secure computation phù hợp** | Một số bài toán cần tính toán trên dữ liệu với giới hạn tiếp cận. | Tính khả thi, threat model, hiệu năng và đầu ra vẫn cần đánh giá. |

**Đừng chọn công nghệ trước khi xác định rủi ro.** Nếu nhu cầu chỉ là số lượt sử dụng tính năng, một bộ đếm tổng hợp có thể đơn giản và ít rủi ro hơn xây dựng hệ thống mã hóa để lưu từng chuỗi hành vi.

## 14. Chấm điểm rủi ro trước và sau giảm thiểu

Tổ chức có thể dùng ma trận định tính hoặc bán định lượng để giúp ưu tiên. Mọi thang điểm trong phần này **chỉ là ví dụ đào tạo**, không phải công thức pháp lý hay ngưỡng DPIA bắt buộc.

### 14.1. Xác định hai chiều riêng

- **Mức độ nghiêm trọng (S):** nếu sự kiện xảy ra, tác hại tới quyền, tự do, lợi ích và an toàn của cá nhân lớn thế nào?
- **Khả năng xảy ra (L):** dựa trên đường truy cập, phơi bày, khả năng khai thác, biện pháp hiện có và bằng chứng, sự kiện có khả năng xảy ra tới đâu?

Có thể dùng thang 1–5:

| Mức | S — nghiêm trọng (minh họa) | L — khả năng xảy ra (minh họa) |
| --- | --- | --- |
| 1 | Tác động hạn chế và có thể khắc phục dễ | Khó xảy ra với điều kiện được kiểm chứng |
| 2 | Bất tiện hoặc xâm phạm nhẹ, có đường khắc phục | Ít xảy ra |
| 3 | Ảnh hưởng đáng kể đến quyền riêng tư hoặc lựa chọn | Có khả năng trong một số điều kiện |
| 4 | Tổn hại lớn, nhạy cảm, khó khắc phục | Khả năng cao với bối cảnh hiện tại |
| 5 | Hậu quả rất nghiêm trọng, kéo dài hoặc khó đảo ngược | Có thể xảy ra thường xuyên/đang diễn ra |

Một cách thể hiện đơn giản là **điểm tham khảo S × L**, ví dụ S=4 và L=3 thì được 12. Nhưng **không nên giảm mọi quyết định về một tích số**: sự cố có mức độ nghiêm trọng 5, khả năng 1 vẫn có thể đòi hỏi chú ý đặc biệt. Cần xét loại dữ liệu, nhóm dễ bị tổn thương, số lượng chủ thể, khả năng phục hồi, mức bất định và các yêu cầu pháp lý độc lập.

### 14.2. Rủi ro ban đầu và rủi ro còn lại

**Rủi ro ban đầu (inherent risk)**: ước lượng cho hoạt động được đề xuất trước các biện pháp cụ thể đang đánh giá, theo phạm vi đánh giá đã thống nhất.

**Rủi ro còn lại (residual risk)**: rủi ro vẫn tồn tại sau các biện pháp **thực sự được áp dụng và chứng minh hiệu lực**. Nếu một biện pháp chưa triển khai, cần ghi mức dự kiến riêng; không dùng mức dự kiến để quyết định go-live.

| Risk ID | S/L ban đầu (ví dụ) | Biện pháp | S/L còn lại khi đã xác minh (ví dụ) |
| --- | --- | --- | --- |
| R01 — SDK lộ URL nhạy cảm | S=4, L=4 | Bỏ full URL, route template, collector allowlist và test payload | S=4, L=1 |
| R02 — API truy cập chéo tenant | S=5, L=3 | Kiểm quyền tại service và truy vấn, negative tests, giám sát export | S=5, L=1 |
| R03 — Lưu dữ liệu hành vi vô hạn | S=3, L=4 | Thay bằng tổng hợp và retention có kiểm chứng | S=2, L=2 |
| R04 — Bản sao đối tác không xóa | S=4, L=3 | Giảm chia sẻ, workflow xóa, đối soát vendor và backup | S=4, L=2 |

Các điểm chỉ minh họa phương pháp. Ví dụ R02 vẫn giữ S=5 vì nếu một lỗ hổng nghiêm trọng vượt qua kiểm soát, hậu quả tiềm năng có thể không đổi; biện pháp đã làm giảm xác suất. Ở R03, loại bỏ một phần dữ liệu thô có thể giảm cả khả năng và mức độ nghiêm trọng.

### 14.3. Ghi rõ giả định và độ tin cậy

Nên ghi:

- Dữ liệu nào và nhóm cá nhân nào được xét?
- Đường tấn công hoặc lạm dụng nào được mô hình hóa?
- Biện pháp hiện tại đã được thử hay chỉ được mô tả?
- Đánh giá phụ thuộc vendor/SDK, cấu hình hay sự thay đổi hành vi người dùng?
- Có khoảng trống log hoặc không rõ về bản sao bên nhận không?
- Khi nào phải đánh giá lại?

**Không có bằng chứng đầy đủ** không đồng nghĩa “rủi ro thấp”. Trong trường hợp chưa đo được một biện pháp, cần thể hiện mức bất định và kế hoạch xác minh.

## 15. Lựa chọn biện pháp theo hiệu quả, chi phí và rủi ro phụ

Một biện pháp tốt cần trả lời **rủi ro nào được giảm**, **giảm bằng cơ chế gì**, **có thể kiểm chứng không**, **có tạo rủi ro mới không**.

### 15.1. Bảng đánh giá phương án

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Mức giảm rủi ro** | Giảm được nguyên nhân, khả năng xảy ra hay mức độ hậu quả? |
| **Bao phủ** | Có áp dụng cho toàn bộ đường dữ liệu, service, tenant, bản sao và vendor không? |
| **Tính khả thi** | Phù hợp kiến trúc, người dùng, chi phí, thời hạn và yêu cầu nghiệp vụ không? |
| **Bằng chứng** | Có thể kiểm thử tự động, audit hoặc đối soát thực tế không? |
| **Ảnh hưởng tới người dùng** | Có cản trở quyền, accessibility, quyền lựa chọn hoặc dịch vụ thiết yếu không? |
| **Rủi ro phụ** | Có tạo thêm tracking, logging, sao chép, false positive hoặc yêu cầu thu dữ liệu mới không? |
| **Tính bền vững** | Có người sở hữu, giám sát drift và quy trình cập nhật không? |
| **Thời gian áp dụng** | Cần ngay trước go-live hay có thể triển khai sau nếu rủi ro cho phép? |

Ví dụ thêm xác thực sinh trắc học để chống chiếm tài khoản có thể giảm rủi ro một loại truy cập, nhưng lại tạo thêm rủi ro thu giữ mẫu, sai lệch đối sánh và thiếu lựa chọn. Có thể cần một phương thức xác thực mạnh khác ít dữ liệu hơn.

### 15.2. Phân lớp biện pháp

Với rủi ro cao, thường cần nhiều lớp **bổ trợ**:

1. **Ngăn từ nguồn:** không thu/truyền dữ liệu không cần.
2. **Giới hạn ở điểm thực thi:** kiểm purpose, resource, tenant và quyền tại server/collector.
3. **Bảo vệ khi lưu/chia sẻ:** mã hóa, quyền tối thiểu, retention.
4. **Phát hiện:** audit log, cảnh báo thay đổi schema, export bất thường.
5. **Ứng phó/khôi phục:** thu hồi quyền, dừng destination, xử lý bản sao và hỗ trợ người dùng.

Nhiều lớp không thay thế nhau, đặc biệt khi một lỗi cấu hình hoặc một quyền quá rộng có thể làm vô hiệu nhiều kiểm soát cùng lúc.

## 16. Ví dụ xuyên suốt: DPIA cho ứng dụng theo dõi sức khỏe gia đình

### 16.1. Bối cảnh và luồng xử lý

Giả định một ứng dụng cho phép người chăm sóc theo dõi lịch hẹn, nhập chỉ số sức khỏe và nhận nhắc lịch cho thành viên trong gia đình, có thể gồm trẻ em. Ứng dụng dùng mobile SDK, API, hệ thống thông báo, database, analytics và một nhà cung cấp đám mây.

Thiết kế ban đầu:

- Khi mở màn hình, SDK gửi **full URL/screen title, user ID và thông tin thiết bị** tới analytics.
- API trả **hồ sơ gia đình đầy đủ**, dù màn hình chỉ cần trạng thái lịch hẹn.
- Một quyền caregiver có thể xem **mọi hồ sơ trong tài khoản gia đình** mà không kiểm tra tư cách từng người.
- Raw events và bản sao export chưa có thời hạn lưu giữ thống nhất.
- Đối tác analytics có cơ chế truy vấn nhưng chưa kiểm chứng được việc xóa dữ liệu đã nhận.

~~~mermaid
flowchart LR
    A["Người chăm sóc / người dùng"] --> B["Ứng dụng mobile"]
    B --> C["API lịch hẹn và hồ sơ"]
    C --> D[("Cơ sở dữ liệu sức khỏe")]
    B --> E["SDK analytics"]
    E --> F["Nhà cung cấp analytics"]
    C --> G["Notification service"]
    C --> H["Audit metadata"]
    D --> I["Backup"]
    J["Quyền / yêu cầu xóa"] --> C
    J --> F
~~~

### 16.2. Viết risk register trước khi chọn giải pháp

| Risk ID | Rủi ro đối với cá nhân | Nguyên nhân chính |
| --- | --- | --- |
| R01 | Nhà cung cấp analytics có thể suy ra thông tin sức khỏe hoặc lịch hẹn của một người. | Tên màn hình, URL, định danh được gửi tự động. |
| R02 | Một người chăm sóc xem nhầm thông tin nhạy cảm của người không thuộc quyền đại diện. | Phân quyền theo tài khoản gia đình quá rộng. |
| R03 | Người dùng không thể kiểm soát việc theo dõi analytics. | SDK khởi tạo trước khi kiểm điều kiện mục đích. |
| R04 | Dữ liệu tiếp tục tồn tại sau khi mục đích hết hoặc yêu cầu xóa hợp lệ. | Không có inventory, retention và propagation tới vendor/backup. |
| R05 | Rò rỉ một tài khoản dịch vụ làm lộ dữ liệu lớn. | API trả toàn bộ entity và service account quyền rộng. |
| R06 | Biện pháp xác thực mới gây cản trở tiếp cận cho một số người chăm sóc. | Thiết kế dự kiến bắt buộc sinh trắc học, thiếu phương án khác. |

### 16.3. Biện pháp được lựa chọn

| Risk ID | Biện pháp chính | Kiểm soát hỗ trợ | Bằng chứng chấp nhận |
| --- | --- | --- | --- |
| **R01** | Tắt auto-capture, chuyển sang event đã giảm dữ liệu. | Route template, collector allowlist, kiểm destination. | Test payload có giá trị sức khỏe và token giả, vendor không nhận trường nhạy cảm. |
| **R02** | Server kiểm tư cách đại diện theo từng người và loại hồ sơ. | Resource-level authorization, thu hồi quyền và audit. | Test quyền người chăm sóc A/B, trạng thái hết hạn và cache. |
| **R03** | Purpose gate trước khi khởi tạo/gửi SDK. | Test từ chối, thay đổi lựa chọn, queue pending. | Network capture chứng minh không có event không được phép. |
| **R04** | Data inventory và retention theo loại dữ liệu/mục đích. | Xóa xuyên hệ thống, đối soát vendor và restore backup. | End-to-end deletion rehearsal có bằng chứng từng điểm xử lý. |
| **R05** | API projection theo trường cần cho màn hình. | IAM tối thiểu, giới hạn export, tách quyền dịch vụ. | Response/log không chứa trường dư; thử đọc sai tenant. |
| **R06** | Không bắt buộc thu mẫu sinh trắc; ưu tiên phương án ít dữ liệu. | Phương án đăng nhập thay thế, test accessibility. | Người dùng có thể truy cập dịch vụ hợp lệ mà không cung cấp ảnh/template. |

### 16.4. Nhận diện rủi ro còn lại

Sau khi triển khai và kiểm thử R01, có thể vẫn còn metadata mạng ở endpoint nhận request; do đó phải kiểm tra chính sách logging, địa chỉ IP và retention của nhà cung cấp. Với R02, quyền theo tư cách đại diện có thể thay đổi trong thực tế; hệ thống cần cập nhật và kiểm tra quyền theo thời gian. Với R04, một số backup có thời hạn cố định theo nghĩa vụ hoặc cơ chế kỹ thuật; cần cách xử lý hợp lệ khi restore.

Điểm quan trọng là **không xếp mọi dòng thành “LOW” sau khi viết một bảng biện pháp**. Những giới hạn chưa kiểm được cần chủ sở hữu, kế hoạch và người có thẩm quyền quyết định trước rollout.

## 17. Từ biện pháp đề xuất đến kế hoạch triển khai

Một biện pháp không nên dừng ở cụm từ “cải thiện quyền truy cập” hoặc “đào tạo nhân viên”. Hãy ghi **hành động, phạm vi, owner, thời hạn, cách thử và tiêu chí hoàn tất**.

### 17.1. Ví dụ bản ghi kế hoạch theo cấu trúc

~~~yaml
risk_id: R02
risk_statement: >
  Người chăm sóc có thể xem hồ sơ sức khỏe ngoài phạm vi
  được phép do API chỉ kiểm quyền ở mức tài khoản gia đình.
mitigation_id: M02
control_type: preventive
action: >
  Bổ sung kiểm tra quyền đại diện theo subject và resource
  tại service, áp dụng cho read, search, export và cache.
owner: identity-and-access-team
reviewers:
  - privacy-team
  - security-team
priority: must_complete_before_rollout
status: in_progress
acceptance_criteria:
  - "Caregiver A không đọc được hồ sơ chỉ thuộc quyền caregiver B"
  - "Quyền hết hạn/đã thu hồi không còn hiệu lực qua session hoặc cache"
  - "Audit ghi quyết định cho phép/từ chối bằng metadata tối thiểu"
evidence:
  - "integration-test-report"
  - "api-policy-configuration"
  - "audit-sample"
residual_risk_review: pending
~~~

Đây là **ví dụ biểu diễn kế hoạch**, không phải định dạng bắt buộc. Đường dẫn bằng chứng thực tế phải đủ bảo mật, có khả năng truy xuất cho người được phép và không chứa hồ sơ cá nhân nguyên văn nếu không cần.

### 17.2. Phân vai thực tế

| Vai trò | Trách nhiệm |
| --- | --- |
| **Chủ xử lý/chủ sản phẩm** | Xác định mục đích, tính cần thiết, quyết định thiết kế nghiệp vụ và nguồn lực. |
| **Privacy/Legal/DPO tùy cấu trúc** | Đánh giá điều kiện xử lý, quyền, rủi ro tới cá nhân, việc cần tham vấn và thông báo. |
| **Engineering/Architecture** | Thay đổi API, schema, pipeline, dữ liệu, test và khả năng xóa. |
| **Security** | Đánh giá mối đe dọa, kiểm soát truy cập, mật mã, logging, ứng phó sự cố. |
| **Data/Analytics/AI** | Giảm dữ liệu, độ hạt thống kê, data lineage, fairness/quality khi liên quan. |
| **Vendor management/Procurement** | Kiểm soát hợp đồng, subprocessor, lưu giữ, bằng chứng xóa và giao tiếp sự cố. |
| **Owner chấp nhận rủi ro** | Ra quyết định cuối theo thẩm quyền và mức rủi ro được ghi lại; không đẩy ngầm trách nhiệm cho người viết DPIA. |

Chính sách của tổ chức có thể quy định ai phải ký duyệt, và luật áp dụng có thể yêu cầu những bước xem xét riêng. Bài học không giả định một chức danh có thẩm quyền phê duyệt tất cả mọi dự án.

## 18. Thiết kế tiêu chí chấp nhận có thể kiểm chứng

### 18.1. Viết điều kiện đạt thay vì lời hứa

| Cam kết mơ hồ | Tiêu chí kiểm chứng cụ thể hơn |
| --- | --- |
| “Sẽ không thu dữ liệu nhạy cảm” | API/SDK gửi theo allowlist; test với email, số điện thoại, token giả không xuất hiện trong payload. |
| “Chỉ người có quyền mới truy cập” | Test đọc/search/export chéo tenant và quyền hết hạn đều bị từ chối ở server. |
| “Dữ liệu được xóa khi hết hạn” | Job retention chạy định kỳ; đối soát bản chính, cache, queue và quy trình backup. |
| “Vendor không dùng dữ liệu sai mục đích” | Mapping field được duyệt, cấu hình đích và quy trình kiểm tra/xóa đã được xác nhận. |
| “Dữ liệu được ẩn danh” | Đánh giá nguy cơ tái nhận dạng theo nhóm, liên kết dữ liệu ngoài và quy trình công bố. |
| “Đồng ý được tôn trọng” | Test từng trạng thái lựa chọn ở client, collector, job và destination. |
| “Có giám sát” | Audit log bao phủ hành động truy cập rủi ro cao; cảnh báo có người xử lý và diễn tập. |

### 18.2. Kiểm cả hiệu quả và tác dụng phụ

Một biện pháp chặn truy cập dữ liệu có thể gây gián đoạn hoạt động hợp lệ; biện pháp masking có thể khiến nhân viên không đủ thông tin xử lý một yêu cầu chính đáng; biện pháp xác thực sinh trắc có thể loại trừ một nhóm người dùng. Test cần xét **khả năng hoạt động**, **khả năng tiếp cận**, **tính công bằng** và **nguy cơ phát sinh dữ liệu mới**, không chỉ xác nhận điều kiện bảo mật đã bật.

## 19. Kiểm chứng bằng code và kiểm thử ở pipeline

Đối với một event tracking, biện pháp giảm thiểu có thể được triển khai thành **schema allowlist** trước khi gửi và lặp lại tại collector.

~~~typescript
type Event =
  | {
      name: "appointment_reminder_viewed";
      properties: {
        channel: "app" | "web";
        reminder_type: "scheduled" | "rescheduled";
      };
    }
  | {
      name: "feature_used";
      properties: {
        feature_code: "calendar" | "notifications";
      };
    };

type PurposeState = { analyticsAllowed: boolean };

function makeSafeEvent(event: Event, state: PurposeState): object | null {
  if (!state.analyticsAllowed) return null;

  if (event.name === "appointment_reminder_viewed") {
    const { channel, reminder_type } = event.properties;
    if (!["app", "web"].includes(channel)) return null;
    if (!["scheduled", "rescheduled"].includes(reminder_type)) return null;
    return {
      name: event.name,
      properties: { channel, reminder_type }
    };
  }

  if (event.name === "feature_used") {
    const { feature_code } = event.properties;
    if (!["calendar", "notifications"].includes(feature_code)) return null;
    return {
      name: event.name,
      properties: { feature_code }
    };
  }

  return null;
}

// Không thêm họ tên, mã bệnh án, ghi chú khám, URL đầy đủ.
// Collector cũng phải kiểm schema vì TypeScript không bảo vệ dữ liệu runtime.
~~~

**Giới hạn quan trọng:** ví dụ chỉ kiểm payload do wrapper tạo. SDK hoặc nhà cung cấp có thể tự động thêm IP, cookie ID, user agent hoặc các trường khác; cần kiểm lưu lượng thực tế, cấu hình thiết bị, collector, kho lưu trữ và đích nhận. Mã ví dụ không phải một hệ thống quản lý consent hay pháp lý hoàn chỉnh.

### 19.1. Tập kiểm thử ưu tiên

1. Gửi input chứa email, mã truy cập, dữ liệu sức khỏe giả; xác minh field đó không xuất hiện trong event.
2. Thay đổi lựa chọn người dùng trước, trong và sau khi SDK khởi tạo; kiểm event pending.
3. Truy cập hồ sơ cùng tenant/sai tenant, còn quyền/hết quyền, và kiểm cache.
4. Xóa một hồ sơ thử nghiệm rồi rà database, read model, queue, analytics, backup và đích vendor trong phạm vi chính sách.
5. Bật quyền nâng cao của một dịch vụ; xác minh service khác vẫn không thể export dữ liệu ngoài nhiệm vụ.
6. Thay đổi schema/API/SDK và xác minh không có thuộc tính nhạy cảm tự xuất hiện.
7. Kiểm quyền và audit của người truy vấn raw logs, export và dataset dùng cho AI.
8. Giả lập mất kết nối hoặc lỗi xóa vendor; bảo đảm có retry, báo cáo trạng thái chưa hoàn tất và người chịu trách nhiệm.

## 20. Đánh giá lại rủi ro còn lại và quyết định triển khai

Sau khi thử nghiệm, ghi đánh giá lại từng rủi ro. Mục tiêu là có quyết định có căn cứ, minh bạch với các bên chịu trách nhiệm.

### 20.1. Các câu hỏi bắt buộc trước khi đóng rủi ro

- Biện pháp có **đã triển khai** trong môi trường thực tế hoặc môi trường kiểm chứng phù hợp chưa?
- Có bằng chứng khách quan, tái lập được và đúng phiên bản cấu hình/code không?
- Còn đường nào chưa được bao phủ: cache, job, export, vendor, SDK, dữ liệu lịch sử?
- Có còn rủi ro với nhóm dễ bị tổn thương hoặc loại dữ liệu đặc biệt?
- Có biện pháp nào tạo rủi ro mới cần ghi nhận trong sổ rủi ro?
- Rủi ro có vượt mức chấp nhận của tổ chức hoặc đòi hỏi thủ tục pháp lý bổ sung không?
- Người quyết định có đủ thẩm quyền, đã được cung cấp phần bất định và biện pháp còn mở không?

### 20.2. Ba tình trạng quyết định minh họa

| Tình trạng | Cách hiểu |
| --- | --- |
| **Sẵn sàng triển khai theo điều kiện đã phê duyệt** | Biện pháp trọng yếu có bằng chứng; rủi ro còn lại trong mức có thể chấp nhận theo quy trình. |
| **Triển khai có giới hạn/tiếp tục đánh giá** | Chỉ thực hiện trong phạm vi kiểm soát thích hợp nếu chính sách và nghĩa vụ áp dụng cho phép; biện pháp còn mở có owner và hạn rõ. |
| **Chưa được triển khai hoặc phải sửa thiết kế** | Còn rủi ro nghiêm trọng hoặc điều kiện xử lý chưa đáp ứng; cần bỏ luồng, bổ sung biện pháp hoặc chuyển cấp. |

Ở nơi pháp luật yêu cầu **tham vấn cơ quan giám sát trước khi tiến hành** trong một số trường hợp còn rủi ro cao sau giảm thiểu, tổ chức phải xác định và thực hiện nghĩa vụ đó theo quy định áp dụng. Không có một điểm số hay ngưỡng thống nhất toàn cầu để thay cho việc xem xét pháp lý.

**Chấp nhận rủi ro phải là quyết định có ghi nhận**, gắn người phê duyệt, phạm vi, điều kiện, thời điểm, bằng chứng và thời hạn rà soát; không mặc định “im lặng là đồng ý”.

## 21. Theo dõi hiệu lực sau khi triển khai

Một biện pháp có thể hoạt động lúc kiểm thử nhưng mất hiệu lực khi SDK cập nhật, dữ liệu mới xuất hiện, policy đổi hoặc nhân sự thay đổi. DPIA/PIA nên xác định **tín hiệu theo dõi** và điều kiện đánh giá lại.

| Chỉ số/tín hiệu | Ý nghĩa |
| --- | --- |
| Schema violation và property mới | Phát hiện dữ liệu vượt danh mục tracking được duyệt. |
| Truy cập bị từ chối và export bất thường | Kiểm tra phân quyền và hành vi khai thác dữ liệu. |
| Số lần lỗi xử lý yêu cầu xóa | Phát hiện bản sao không được xử lý hoặc kết nối vendor lỗi. |
| Dataset quá hạn retention | Phát hiện dữ liệu giữ lâu hơn mục đích đã phê duyệt. |
| Vendor/destination mới | Phát hiện thay đổi luồng chia sẻ chưa được đánh giá. |
| Quyền truy cập đặc quyền, policy change | Phát hiện tăng phạm vi tiếp cận. |
| Drift dữ liệu đầu vào/mô hình | Có thể thay đổi suy luận, sai lệch hoặc nhóm bị ảnh hưởng. |
| Phàn nàn của người dùng và khiếu nại quyền riêng tư | Tín hiệu về tác hại thực tế chưa được dự báo. |
| Thay đổi nhóm người dùng hoặc tăng quy mô | Rủi ro với trẻ em/nhóm dễ bị tổn thương và hậu quả có thể tăng. |
| Sự cố, near-miss, kết quả diễn tập | Kiểm hiệu lực playbook và các giả định của DPIA. |

Các tín hiệu này nên có **owner**, lịch xem xét và ngưỡng phản ứng có căn cứ. Không cần thu thêm dữ liệu cá nhân không cần thiết để chứng minh một biện pháp hiệu quả; có thể dùng chỉ số tổng hợp và audit metadata tối thiểu.

### 21.1. Trigger đánh giá lại

Cần xem lại biện pháp khi:

- Thay đổi mục đích xử lý hoặc cơ sở/điều kiện xử lý áp dụng.
- Thêm trường dữ liệu, dữ liệu nhạy cảm hoặc nhóm chủ thể như trẻ em.
- Đổi kiến trúc, SDK, nhà cung cấp, quốc gia/vị trí xử lý, cách chia sẻ.
- Thay đổi retention, quyền truy cập, thuật toán, mô hình AI hoặc cơ chế nhận dạng.
- Có sự cố, lỗ hổng mới, khiếu nại hoặc bằng chứng kỹ thuật trái với giả định ban đầu.
- Tăng đáng kể quy mô hoạt động hoặc thay đổi cách một kết quả được dùng để quyết định đối với cá nhân.

**DPIA/PIA là hồ sơ sống.** Việc hoàn thành một biểu mẫu tại thời điểm phát hành không thay thế quá trình đánh giá khi hệ thống tiến hóa.

## 22. Những lỗi thường gặp khi xác định biện pháp giảm thiểu

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ ghi “mã hóa”, “đào tạo nhân viên”, “tuân thủ chính sách” | Không biết rủi ro nào được giảm và bằng chứng nào đủ. | Nêu nguyên nhân, thay đổi cụ thể, owner và test. |
| Đánh giá nguy cơ chỉ từ phía doanh nghiệp | Bỏ sót tổn hại cho cá nhân và quyền riêng tư. | Mô tả hậu quả tới người dùng, kể cả nhóm dễ bị tổn thương. |
| Không hỏi có thật sự cần thu dữ liệu không | Phải bảo vệ một kho dữ liệu lẽ ra không cần tồn tại. | Bắt đầu bằng loại bỏ/giảm dữ liệu và mục đích. |
| Coi pseudonymization là ẩn danh tuyệt đối | Đánh giá thấp khả năng liên kết/tái nhận dạng. | Kiểm bảng ánh xạ, metadata và dữ liệu kết hợp. |
| Cho rằng hợp đồng với vendor đã chuyển hết trách nhiệm | Không phát hiện chia sẻ tiếp hoặc retention sai. | Data-flow review, quyền audit và đối soát kỹ thuật. |
| Dùng bảng điểm để che giấu tình huống nghiêm trọng | Bỏ qua hậu quả lớn chỉ vì xác suất ước lượng thấp. | Xem xét riêng severity, uncertainty, hậu quả khó đảo ngược. |
| Hạ rủi ro còn lại trước khi triển khai | Go-live dựa trên kiểm soát chỉ mới dự định. | Tách dự kiến và đã được chứng minh. |
| Không kiểm dữ liệu lịch sử và bản sao | Xóa/thu hồi chỉ hiệu quả đối với dữ liệu mới. | Inventory, backfill review, tests trên kho và vendor. |
| Giải pháp tăng giám sát người dùng | Thêm tracking hoặc giảm quyền tự quyết. | Đánh giá tác hại phụ và phương án ít dữ liệu. |
| Chỉ giao trách nhiệm cho đội pháp chế | Kiểm soát không được đưa vào code và vận hành. | Giao owner kỹ thuật, tiêu chí nghiệm thu và kiểm thử. |
| Không xác định ai chấp nhận rủi ro | Các biện pháp mở tồn đọng không ai xử lý. | Quy trình duyệt, thẩm quyền và thời hạn rõ ràng. |
| Không rà soát khi mục đích hoặc SDK đổi | Kiểm soát mất hiệu lực sau phát hành. | Trigger đánh giá lại, giám sát, schema review và diễn tập. |

## 23. Quy trình workshop xác định biện pháp

Một buổi làm việc hiệu quả có thể tổ chức theo các bước dưới đây:

1. **Chốt mục đích và phạm vi:** chức năng, người dùng, dữ liệu, luồng xử lý, các hệ thống/bên nhận.
2. **Đọc các risk statements:** mỗi câu cần nói rõ nguyên nhân, đường tác động và hậu quả với cá nhân.
3. **Đánh giá ban đầu:** mức nghiêm trọng, khả năng xảy ra, độ tin cậy của chứng cứ và những giả định.
4. **Tìm phương án tránh/giảm tại nguồn:** loại bỏ trường, xử lý cục bộ, tách mục đích, giảm độ hạt.
5. **Bổ sung kiểm soát kỹ thuật và tổ chức:** phân quyền, retention, thông báo, quyền, chia sẻ, audit và ứng phó.
6. **Chọn phương án có thể kiểm chứng:** nêu hiệu lực dự kiến, rủi ro phụ, ảnh hưởng người dùng và chi phí.
7. **Giao owner và tiêu chí chấp nhận:** ưu tiên trước rollout hay theo một kế hoạch được phép.
8. **Kiểm thử và ghi bằng chứng:** xác nhận trong môi trường có ý nghĩa và từng đích nhận.
9. **Đánh giá rủi ro còn lại:** nêu phần chưa giải quyết, độ bất định và yêu cầu chuyển cấp.
10. **Quyết định có thẩm quyền và thiết lập monitoring:** phê duyệt, dừng/sửa hoặc thử phạm vi hạn chế nếu phù hợp.

Các nhóm nên tham gia gồm sản phẩm, kỹ thuật, bảo mật, dữ liệu/AI khi liên quan, quyền riêng tư/pháp chế, vận hành và bên sở hữu quy trình nghiệp vụ. Khi thích hợp, có thể lấy ý kiến của người dùng hoặc đại diện nhóm chịu tác động, nhất là khi cần hiểu tác hại mà nhóm phát triển có thể chưa hình dung.

## 24. Danh sách kiểm tra trước khi chốt DPIA/PIA

- [ ] Mỗi rủi ro có mô tả nguyên nhân, đường xử lý, nhóm người bị ảnh hưởng và hậu quả đối với quyền riêng tư.
- [ ] Mục đích và tính cần thiết của từng nhóm dữ liệu đã được xác định; đã cân nhắc phương án ít dữ liệu hơn.
- [ ] Rủi ro ban đầu được đánh giá bằng phương pháp nhất quán và có ghi nhận giả định.
- [ ] Biện pháp giải quyết nguyên nhân chính, không chỉ thêm công cụ bảo mật chung chung.
- [ ] Đã đánh giá kiểm soát về minh bạch, điều kiện xử lý, lựa chọn và quyền của chủ thể dữ liệu khi áp dụng.
- [ ] API, SDK, logs, analytics, microservices, vendor và các bản sao không nhận dữ liệu ngoài mục đích cần thiết.
- [ ] Có biện pháp phù hợp về quyền truy cập, mật mã, quản lý khóa, audit và ứng phó sự cố.
- [ ] Có retention theo mục đích, cơ chế xóa và đối soát qua queue, backup, export, vendor.
- [ ] Đã xem xét trẻ em, dữ liệu sức khỏe/sinh trắc hoặc nhóm chịu rủi ro cao nếu có.
- [ ] Đã đánh giá tác dụng phụ của biện pháp đối với khả năng tiếp cận, tự quyết và công bằng.
- [ ] Mọi biện pháp có owner, mức ưu tiên, trạng thái và tiêu chí kiểm chứng rõ ràng.
- [ ] Kiểm thử đã chứng minh hiệu lực đối với đường tấn công/xử lý thực tế.
- [ ] Rủi ro còn lại được đánh giá dựa trên biện pháp đã xác minh, ghi rõ độ bất định.
- [ ] Phần rủi ro chưa chấp nhận được có quyết định sửa thiết kế, dừng hoặc chuyển cấp phù hợp.
- [ ] Có người có thẩm quyền xác nhận, lưu bằng chứng và lịch/trigger đánh giá lại.
- [ ] Việc đánh giá không tự cho phép xử lý trái với điều kiện pháp lý và chính sách áp dụng.

## 25. Câu hỏi tự kiểm tra và bài tập

**Câu hỏi 1.** Một hệ thống lưu ảnh khuôn mặt để đếm lượt đến cửa hàng. Nhóm phát triển đề xuất mã hóa ảnh và đặt mật khẩu mạnh cho nhân viên. Vì sao DPIA/PIA vẫn phải xem xét phương án không thu ảnh hoặc chỉ đếm tại thiết bị?

*Gợi ý:* bản thân việc thu dữ liệu sinh trắc có cần thiết và tương xứng với mục đích đếm lượt hay không?

**Câu hỏi 2.** Một risk register ghi “Rủi ro: lộ dữ liệu; biện pháp: tuân thủ bảo mật; residual risk: LOW”. Hãy viết lại thành một rủi ro cụ thể, ba biện pháp liên quan và cách kiểm chứng.

*Gợi ý:* nêu actor, đường truy cập, trường dữ liệu, tác hại và negative tests.

**Câu hỏi 3.** Nhóm sản phẩm đã tạo chức năng yêu cầu xóa nhưng data warehouse và nhà cung cấp analytics chưa hỗ trợ xử lý. Biện pháp “thêm nút xóa” có đủ không?

*Gợi ý:* data lineage, queue, bản sao, retention, xác nhận từ bên nhận và trạng thái xử lý yêu cầu.

**Câu hỏi 4.** Tại sao rủi ro về sai lệch của thuật toán phân loại hồ sơ sức khỏe không được giải quyết chỉ bằng phân quyền và mã hóa?

*Gợi ý:* kết quả có thể không chính xác hoặc gây đối xử bất lợi dù mọi truy cập đều hợp lệ.

**Câu hỏi 5.** Sau khi viết kế hoạch triển khai quyền truy cập theo tenant nhưng chưa có test, tổ chức có nên giảm điểm rủi ro còn lại không?

*Gợi ý:* phân biệt hiệu lực dự kiến, hiệu lực đã chứng minh và giới hạn của bằng chứng.

### Bài tập tình huống: xác định biện pháp giảm thiểu cho hệ thống giáo dục

Một nền tảng học trực tuyến thu tên, tuổi, trường học, lịch sử bài tập và lượt xem video. Nhóm sản phẩm đề xuất thêm **nhận dạng khuôn mặt** để điểm danh và gửi dữ liệu hành vi của học sinh cho bên thứ ba để phân tích mức độ tập trung. Dữ liệu được lưu không xác định thời hạn; quyền của phụ huynh/đại diện và học sinh chưa được mô hình hóa rõ.

Hãy:

1. Viết ít nhất **sáu risk statements**, trong đó có rủi ro về mục đích, thu thập dư thừa, sinh trắc học, chia sẻ, quyền trẻ em và lưu giữ/xóa.
2. Xác định nhóm chủ thể bị ảnh hưởng, dữ liệu, đường luồng và hậu quả thực tế.
3. Đánh giá rủi ro ban đầu theo thang minh họa, ghi giả định và mức bất định.
4. Đề xuất trước tiên các phương án **không cần sinh trắc học** hoặc **không truyền dữ liệu hành vi thô**.
5. Chọn biện pháp kỹ thuật và tổ chức cho mỗi rủi ro: quyền theo hồ sơ, event schema, minh bạch, lựa chọn/đại diện, vendor, retention và xử lý quyền.
6. Gắn mỗi biện pháp với **owner**, bằng chứng, kiểm thử và trạng thái trước rollout.
7. Đánh giá tác dụng phụ như loại trừ học sinh không thể dùng nhận dạng khuôn mặt hoặc kết quả chấm điểm thiếu công bằng.
8. Tính minh họa rủi ro còn lại của ít nhất ba rủi ro, giải thích vì sao severity và likelihood có thể thay đổi khác nhau.
9. Xác định trường hợp cần dừng thiết kế, chuyển cấp hoặc xem xét nghĩa vụ DPIA/PIA theo quy định áp dụng.
10. Đề xuất trigger đánh giá lại khi thêm vendor, đổi SDK, đổi mục đích hoặc học sinh thay đổi nhóm tuổi/quyền đại diện.

**Tiêu chí đánh giá bài tập:** mỗi rủi ro phải được nối trực tiếp với một hoặc nhiều biện pháp làm giảm nguyên nhân hoặc hậu quả; biện pháp có thể kiểm chứng; phạm vi quyền riêng tư bao phủ toàn bộ vòng đời và người chịu trách nhiệm nhận biết rủi ro còn lại.

## 26. Kết luận

**Xác định biện pháp giảm thiểu** trong DPIA/PIA là hoạt động thiết kế và ra quyết định dựa trên hậu quả đối với con người. Thay vì chỉ ghi danh sách “mã hóa, phân quyền, đào tạo”, nhóm triển khai phải liên hệ rủi ro với **mục đích, lượng dữ liệu, điểm xử lý, người nhận, quyền, thời hạn lưu giữ và cách kiểm chứng**.

Một biện pháp đáng tin có **nguyên nhân cần xử lý, thay đổi cụ thể, chủ sở hữu, bằng chứng và đánh giá rủi ro còn lại**. Ưu tiên loại bỏ việc xử lý không cần thiết, giảm dữ liệu ngay từ nguồn, bảo vệ và giới hạn những gì thật sự phải xử lý, đồng thời giám sát khi hệ thống thay đổi. Đó là cách chuyển Privacy by Design từ nguyên tắc thành một kết quả có thể kiểm tra.

