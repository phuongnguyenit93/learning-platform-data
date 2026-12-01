# Safety impact: Tác động tới an toàn con người khi xử lý dữ liệu

> **Chương:** Tác động bảo mật  
> **Chủ đề:** Đánh giá mức độ mà việc thu thập, sử dụng, tiết lộ, thay đổi hoặc không thể sử dụng dữ liệu có thể ảnh hưởng đến **an toàn của con người**, rồi chuyển kết quả đánh giá thành chính sách phân loại và tối thiểu hóa dữ liệu có thể thực thi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **safety impact** trong bối cảnh bảo vệ dữ liệu và phân biệt nó với tính bí mật, toàn vẹn, sẵn sàng, quyền riêng tư và thiệt hại thuần túy về kinh doanh.
2. Nhận diện chuỗi **dữ liệu → sự kiện sai lệch → khả năng bị lợi dụng/hệ quả → tác hại đến con người**, kể cả khi một trường thông tin có vẻ không nhạy cảm nếu đứng riêng lẻ.
3. Đánh giá tác động theo mức độ nghiêm trọng, phạm vi ảnh hưởng, khả năng phục hồi, thời điểm và bối cảnh đối tượng bị ảnh hưởng; không dựa vào số lượng bản ghi như thước đo duy nhất.
4. Liên kết kết quả đánh giá với **nhãn phân loại**, mục đích sử dụng, giới hạn chi tiết, người nhận, masking, truy cập có điều kiện và vòng đời dữ liệu.
5. Thiết kế kiểm soát cho địa chỉ, vị trí, lịch trình, thông tin sức khỏe, dữ liệu về trẻ em và các tình huống mà rò rỉ hoặc sai lệch dữ liệu có thể gây nguy hiểm thực tế.
6. Cân bằng **tối thiểu hóa** với nhu cầu giữ thông tin đủ để vận hành dịch vụ an toàn, xử lý khẩn cấp và đáp ứng nghĩa vụ áp dụng.
7. Xây dựng ma trận rủi ro, tình huống kiểm thử và bằng chứng để phát hiện tác động an toàn ở cả API, event, log, cache, backup và môi trường thử nghiệm.

## 1. Safety impact là gì?

**Safety impact** là mức ảnh hưởng có thể xảy ra đối với **sự an toàn, sức khỏe và khả năng tránh bị tổn hại của con người** khi dữ liệu hoặc cơ chế xử lý dữ liệu bị tiết lộ, bị sửa, không sẵn sàng, bị dùng sai mục đích hay được kết hợp ngoài dự kiến.

Ví dụ:

- Địa chỉ nơi ở và lịch trình di chuyển bị công khai có thể làm tăng nguy cơ bị theo dõi hoặc tiếp cận ngoài ý muốn.
- Thông tin về người cần được bảo vệ, trẻ em hoặc người đang ở nơi trú ẩn bị chia sẻ sai bên nhận có thể tạo hậu quả lớn dù số bản ghi rất ít.
- Thông tin dị ứng, cảnh báo y tế hoặc trạng thái vận hành của hệ thống có tác động tới an toàn bị sửa sai có thể khiến người chịu trách nhiệm đưa ra quyết định nguy hiểm.
- Việc không thể truy cập dữ liệu tối thiểu cần thiết trong một công việc khẩn cấp cũng có thể gây nguy hiểm; không phải mọi quyết định bảo vệ đều là **xóa dữ liệu càng sớm càng tốt**.

Safety impact cần được đánh giá bằng **một kịch bản tác hại có thể giải thích được**, không chỉ bằng nhãn “nhạy cảm”. Nhãn và số lượng trường là tín hiệu quan trọng, nhưng hậu quả thực tế phụ thuộc dữ liệu nói về ai, được xem bởi ai, đúng lúc nào và được dùng vào hành động gì.

### 1.1. Safety khác security như thế nào?

| Khía cạnh | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Security impact** | Điều gì xảy ra khi bí mật, toàn vẹn hoặc sẵn sàng của thông tin/hệ thống bị xâm phạm? | Tài khoản bị chiếm quyền, hồ sơ bị sửa, dịch vụ ngừng hoạt động |
| **Privacy impact** | Việc xử lý có làm mất kiểm soát thông tin cá nhân, xâm phạm kỳ vọng hay quyền riêng tư không? | Dữ liệu cá nhân bị theo dõi và ghép hồ sơ ngoài mục đích |
| **Safety impact** | Sự kiện đó có thể dẫn tới tổn hại về an toàn, sức khỏe hoặc nguy cơ đối với con người không? | Tiết lộ vị trí người cần được bảo vệ làm tăng nguy cơ bị tiếp cận; cảnh báo an toàn bị sửa |
| **Business impact** | Tổ chức chịu tổn thất vận hành, tài chính hay uy tín ở mức nào? | Mất doanh thu, chi phí khắc phục, gián đoạn hoạt động |

Các chiều **giao nhau nhưng không đồng nhất**. Một rò rỉ dữ liệu có thể đồng thời ảnh hưởng bảo mật, quyền riêng tư, an toàn và uy tín. Ngược lại, một sự cố bảo mật nghiêm trọng với doanh nghiệp không nhất thiết gây nguy hại trực tiếp cho con người; còn một lần lộ vị trí của một cá nhân có nguy cơ cao có thể gây tác động an toàn lớn dù không dẫn tới tổn thất tài chính lớn.

### 1.2. Không suy ra tự động từ loại dữ liệu

Thông tin về thành phố thường ít chi tiết hơn địa chỉ, nhưng khi kết hợp với ca trực, tuyến di chuyển hoặc mã định danh có thể làm lộ vị trí của một cá nhân. Một mã giả danh cũng có thể bị liên kết ngược qua bảng ánh xạ hoặc dữ liệu công khai. Vì vậy, **phân loại theo tác động** phải xem xét ngữ cảnh, mức chi tiết và khả năng kết hợp, không chỉ dò các tên trường như `address`, `phone` hoặc `health_record`.

## 2. Con đường từ sai lệch dữ liệu đến tác hại an toàn

Một cách suy nghĩ có cấu trúc là mô tả chuỗi nhân quả:

```mermaid
flowchart LR
    A[Dữ liệu và ngữ cảnh] --> B[Sự kiện: lộ / sửa / không sẵn sàng / dùng sai]
    B --> C[Người nhận hoặc hệ thống đưa ra hành động]
    C --> D[Khả năng tiếp xúc với nguy cơ]
    D --> E[Tác hại đối với con người]
    E --> F[Đánh giá mức độ và biện pháp kiểm soát]
```

Ví dụ với dịch vụ quản lý đón trẻ:

1. **Dữ liệu:** họ tên người giám hộ, điểm đón, giờ đón và danh sách người được phép nhận trẻ.
2. **Sự kiện:** một đường API trả thông tin của mọi gia đình cho người dùng không có quyền.
3. **Cơ chế gây hại:** người không được phép biết thời gian và vị trí cụ thể; thông tin có thể bị lợi dụng để tiếp cận.
4. **Hệ quả:** tăng nguy cơ an toàn đối với trẻ và người giám hộ.
5. **Kiểm soát:** lọc bản ghi theo quyền, dùng dữ liệu ít chi tiết cho vai trò không cần biết, cấm xuất lịch trình hàng loạt, bảo vệ log và bản sao.

Không cần chờ một sự cố thực tế xảy ra mới có thể mô tả kịch bản rủi ro. Tuy vậy, **khả năng bị lợi dụng** và **mức chắc chắn** của từng mắt xích phải được ghi nhận; không khẳng định hậu quả chắc chắn nếu chỉ mới có giả thuyết.

## 3. Những loại tác hại an toàn cần xem xét

Tác động an toàn không giới hạn ở việc tiết lộ bí mật:

| Loại tác hại | Kịch bản minh họa | Điểm cần đánh giá |
| --- | --- | --- |
| **Nguy cơ bị tiếp cận hoặc theo dõi** | Lộ địa chỉ, lịch trình, vị trí hiện tại | Độ chính xác và tính mới của dữ liệu, khả năng liên kết tới cá nhân |
| **Nguy cơ với người cần được bảo vệ** | Lộ nơi lưu trú an toàn, thông tin liên lạc bí mật | Bối cảnh dễ bị tổn thương và khả năng bảo vệ nguồn |
| **Ra quyết định sai ảnh hưởng sức khỏe** | Sai thông tin dị ứng, thuốc, cảnh báo an toàn | Độ tin cậy, tính toàn vẹn, quyền cập nhật và kiểm chứng |
| **Gián đoạn chức năng an toàn quan trọng** | Không có dữ liệu cần thiết cho phối hợp hỗ trợ khẩn cấp | Tính sẵn sàng, phương án dự phòng và dữ liệu tối thiểu bắt buộc |
| **Mạo danh hoặc lạm dụng quyền** | Lộ thông tin định danh và thông tin phục hồi tài khoản | Khả năng sử dụng để chiếm quyền, mức ảnh hưởng đến cá nhân |
| **Tổn hại tâm lý hoặc xã hội nghiêm trọng** | Phơi bày hồ sơ riêng tư có thể khiến người bị nhắm mục tiêu | Mức độ nhạy cảm, đối tượng nhận và bối cảnh |
| **Phân biệt đối xử dẫn đến hệ quả an toàn** | Dữ liệu nhạy cảm bị dùng làm đầu vào quyết định không phù hợp | Tính liên quan, kiểm soát mục đích, khả năng giải thích và con người giám sát |
| **Hậu quả do dữ liệu lỗi thời** | Chỉ dẫn hoặc trạng thái cảnh báo cũ được coi là hiện tại | Thời gian hiệu lực, đồng bộ, version và cách thể hiện độ tin cậy |

Những kịch bản này là **ví dụ để học cách phân tích**, không phải khẳng định rằng mọi dữ liệu cùng loại đều gây cùng mức độ rủi ro. Đánh giá phải được hiệu chỉnh theo hệ thống thực, nhiệm vụ và những người có thể bị ảnh hưởng.

## 4. Phân tích tác động theo bí mật, toàn vẹn và sẵn sàng

Trong mô hình an toàn, cả ba thuộc tính thông tin đều có thể dẫn tới hậu quả với con người.

### 4.1. Confidentiality: thông tin bị lộ

Một trường `current_location` có thể cần cho hoạt động điều phối hỗ trợ trong thời gian ngắn. Nếu bị chuyển sang hệ thống phân tích không cần thiết hoặc hiện trên dashboard cho quá nhiều người, vị trí và thời điểm có thể bị lộ. Giải pháp là giới hạn người nhận, độ chi tiết và thời gian sống; không mặc định xóa thông tin khỏi dịch vụ đang cần để xử lý yêu cầu.

### 4.2. Integrity: thông tin bị sửa hoặc giả mạo

Trong quy trình có ảnh hưởng đến an toàn, việc sửa danh sách người được phép đón, điểm hẹn an toàn, cảnh báo dị ứng hoặc trạng thái cấp quyền có thể gây hậu quả ngay cả khi dữ liệu không hề bị tiết lộ.

Các kiểm soát liên quan có thể gồm:

- xác thực và phân quyền **người được sửa**, không chỉ người được xem;
- xác thực dữ liệu đầu vào và quy trình hai bước cho thay đổi nhạy cảm khi phù hợp;
- lịch sử thay đổi có thể kiểm tra, tránh ghi dữ liệu thô quá mức;
- kiểm soát phiên bản và phát hiện cập nhật chồng lấn;
- cảnh báo khi thuộc tính quan trọng thay đổi bất thường.

### 4.3. Availability: không có dữ liệu khi cần

Một hệ thống cố giảm retention, TTL hoặc phạm vi truy cập quá mức có thể vô tình làm mất dữ liệu cần cho chức năng an toàn đang hoạt động. Cần xác định **mức tối thiểu đủ** cả về trường dữ liệu và **khả năng truy cập đúng thời điểm**.

Ví dụ, thay vì giữ toàn bộ lịch sử vị trí vô hạn, hệ thống điều phối có thể cần **vị trí hiện tại có giới hạn tuổi dữ liệu**, trạng thái cập nhật và cơ chế dự phòng khi mất kết nối. Các yêu cầu cụ thể do chủ nghiệp vụ và chuyên gia an toàn liên quan xác nhận.

## 5. Phân loại safety impact theo bối cảnh

Có thể dùng thang định tính để trao đổi rủi ro. Các mức dưới đây **chỉ là gợi ý nội bộ**, không phải chuẩn pháp lý hay hệ số tính chung cho mọi lĩnh vực.

| Mức tác động | Diễn giải tham khảo | Ví dụ giả định |
| --- | --- | --- |
| **Thấp** | Ít có khả năng tạo nguy cơ đối với an toàn con người trong bối cảnh đã xác định | Báo cáo số lượt sử dụng được tổng hợp, không cho phép suy ra cá nhân |
| **Trung bình** | Có thể gây lo ngại hoặc tạo tình huống ảnh hưởng gián tiếp, cần khắc phục | Lộ một thông tin liên lạc nhưng không kèm lịch trình hay bối cảnh nhạy cảm |
| **Cao** | Có kịch bản đáng tin cậy làm tăng nguy cơ bị tiếp cận, đe dọa hoặc quyết định sai | Lộ địa chỉ chi tiết cùng lịch trình của người có nhu cầu bảo vệ |
| **Rất cao / nghiêm trọng** | Có khả năng dẫn đến tổn hại nặng hoặc trực tiếp tới con người nếu sự kiện xảy ra | Sửa dữ liệu an toàn trọng yếu hoặc công khai vị trí người đang gặp nguy hiểm |

Đánh giá một trường hợp cụ thể cần tách:

- **Severity (mức độ hậu quả):** tổn hại có thể nghiêm trọng đến đâu?
- **Likelihood/exposure (khả năng và mức phơi lộ):** dữ liệu có thể bị khai thác hoặc gặp sự kiện sai lệch trong bối cảnh nào?
- **Population/context (đối tượng và bối cảnh):** có người dễ bị ảnh hưởng, thời điểm nhạy cảm hoặc phụ thuộc an toàn trọng yếu không?
- **Detectability (khả năng phát hiện):** có thể biết sự kiện đã xảy ra và giới hạn tiếp diễn không?
- **Reversibility (khả năng khắc phục):** có thể thu hồi thông tin, đổi secret, thay đổi điểm hẹn hoặc loại bỏ hậu quả không?
- **Uncertainty (độ bất định):** giả thuyết nào còn thiếu bằng chứng, cần đánh giá thêm?

Không nên tính một con số `risk = likelihood × severity` từ hai nhãn định tính rồi giả vờ có độ chính xác số học. Có thể dùng ma trận rủi ro được tổ chức thống nhất để **ưu tiên rà soát**, nhưng cần giữ mô tả kịch bản và lý do đằng sau mỗi mức.

### 5.1. Một bản ghi risk scenario nên gồm những gì?

```yaml
# Ví dụ metadata phân tích, không phải chuẩn policy bắt buộc.
scenario_id: SAFETY-DEMO-017
asset: school_pickup_schedule
affected_group: authorized_guardians_and_children
data_elements:
  - pickup_location
  - pickup_time
  - authorized_pickup_contacts
event: unauthorized_bulk_export
safety_concern: unwanted_disclosure_of_time_and_location
severity: high
likelihood: requires_assessment
classification_review: required
owner: safety_and_data_protection_owners
candidate_controls:
  - record_level_authorization
  - field_minimization
  - export_restrictions
  - restricted_operational_logging
review_state: pending_confirmation
```

Nên dùng dữ liệu giả và định danh tài sản thay vì đưa tên trẻ hoặc địa chỉ thật vào hồ sơ rủi ro. Hồ sơ rủi ro cũng là một tài sản cần kiểm soát vì có thể mô tả điểm yếu và đường dữ liệu nhạy cảm.

## 6. Mối quan hệ với classification level

Một tài sản có safety impact cao thường là tín hiệu cần cân nhắc **mức phân loại bảo vệ nghiêm ngặt**. Nhưng mức thực tế vẫn phụ thuộc taxonomy đã được doanh nghiệp định nghĩa.

Ví dụ một mô hình nội bộ có `Public`, `Internal`, `Confidential`, `Restricted`:

| Dữ liệu và ngữ cảnh | Safety impact giả định | Hướng đánh giá phân loại |
| --- | --- | --- |
| Bản đồ các khu vực công cộng đã công bố | Thấp trong mục đích thông thường | Có thể là Public |
| Danh sách phân ca của một nhóm thông thường | Tùy ngữ cảnh | Đánh giá Internal/Confidential theo thông tin kèm theo |
| Danh sách vị trí và lịch trình của người đang được bảo vệ | Cao | Ứng viên Restricted hoặc mức tương đương |
| Trường trạng thái dị ứng dùng trong quyết định chăm sóc | Cao nếu sai hoặc không sẵn sàng | Kiểm soát toàn vẹn/sẵn sàng nghiêm ngặt, mức nhãn tùy tổ chức |
| Dữ liệu định danh kết hợp tuyến đi lại và thời điểm cụ thể | Có thể cao hơn từng trường riêng | Đánh giá tập dữ liệu dẫn xuất và khả năng liên kết |
| Tập số liệu tổng hợp có nhóm đủ lớn | Có thể thấp hơn nguồn | Chỉ hạ mức sau khi đánh giá rủi ro suy diễn |

**Đừng hiểu nhãn `Restricted` là toàn bộ chính sách safety.** Với dữ liệu phục vụ quyết định an toàn, bảo đảm **toàn vẹn và sẵn sàng** đôi khi quan trọng không kém bảo mật. Cần thiết kế kiểm soát riêng cho từng con đường gây hại.

### 6.1. Safety impact không tự xác định căn cứ xử lý

Một dịch vụ có mục tiêu bảo vệ an toàn không mặc nhiên được phép thu thập mọi thông tin. Vẫn cần xác định mục đích, điều kiện xử lý phù hợp, phạm vi được phép và lựa chọn dữ liệu đủ. Trong những trường hợp khẩn cấp, việc sử dụng dữ liệu có thể chịu các điều kiện đặc biệt theo quy định áp dụng, nhưng **không nên suy ra một ngoại lệ pháp lý chung** chỉ từ nhãn `safety_critical`.

## 7. Safety impact và nguyên tắc tối thiểu hóa dữ liệu

Tối thiểu hóa phải trả lời hai câu hỏi cùng lúc:

1. **Cần lượng dữ liệu tối thiểu nào để thực hiện nhiệm vụ an toàn một cách đáng tin cậy?**
2. **Có thể tránh thu thập, sao chép, chia sẻ hoặc giữ những chi tiết nào mà không làm suy yếu nhiệm vụ đó?**

Ví dụ một hệ thống điều phối xe dịch vụ:

| Hoạt động | Dữ liệu có thể cần | Dữ liệu không nên mặc định đi theo |
| --- | --- | --- |
| Ước lượng thời gian tới điểm hẹn | Điểm hẹn hoặc khu vực và thông tin chuyến | Hồ sơ cá nhân đầy đủ, lịch sử di chuyển mọi chuyến |
| Điều phối chuyến đang hoạt động | Vị trí/tình trạng hiện thời ở độ chính xác và độ mới cần thiết | Lịch sử vị trí dài hạn khi không phục vụ điều phối |
| Chia sẻ trạng thái cho người được ủy quyền | Trạng thái và thời gian dự kiến | Vị trí chính xác nếu chỉ cần biết “đang tới” |
| Hỗ trợ khi có sự cố | Mã chuyến, liên hệ/cảnh báo cần thiết trong phạm vi được phép | Mọi dữ liệu tài khoản hoặc chi tiết nhạy cảm không liên quan |
| Thống kê chất lượng | Chỉ số tổng hợp theo kỳ và khu vực | Bản đồ di chuyển chi tiết từng người |
| Khắc phục lỗi | Mã tương quan, loại lỗi, trạng thái dịch vụ | Raw location history hoặc toàn bộ request body |

Đây là ví dụ phân tích, không phải danh sách trường bắt buộc cho mọi dịch vụ. Một chuyến hỗ trợ an toàn đặc biệt có thể cần dữ liệu bổ sung, nhưng phải có **điều kiện kích hoạt và người nhận rõ**. Mặt khác, bỏ một cảnh báo an toàn thực sự cần thiết chỉ để giảm số trường có thể làm tăng tác động nghiêm trọng.

### 7.1. Progressive disclosure và độ chi tiết thích hợp

Tùy quy trình, có thể áp dụng:

- Chỉ yêu cầu hoặc hiển thị vị trí chính xác khi bước điều phối cần; các màn hình báo cáo chỉ dùng mã vùng.
- Chỉ chuyển thông tin y tế có liên quan cho vai trò được phép trong nhiệm vụ cụ thể, không đưa toàn bộ hồ sơ vào thông báo chung.
- Trả về `verified=true/false` hoặc trạng thái hoàn tất khi phía nhận không cần chứng từ gốc.
- Giới hạn độ mới của vị trí, thời gian phiên chia sẻ và khả năng xem lại lịch sử.
- Giảm độ chính xác, ẩn, tổng hợp hoặc trì hoãn thông tin khi cách đó vẫn đáp ứng mục đích và an toàn.

Không có một mức làm mờ vị trí hoặc TTL chung an toàn cho mọi người và mọi tình huống. Thiết kế phải được đánh giá theo chức năng, hậu quả và nhu cầu thực tế.

## 8. Các kịch bản an toàn trọng yếu cần threat modeling

Mô hình đe dọa không chỉ xem “attacker lấy cắp database” mà cần phân tích **ai có thể sử dụng dữ liệu để tác động tới ai**, bao gồm lỗi trong tổ chức, quyền cấu hình sai, dữ liệu cũ và luồng nghiệp vụ ngoài dự kiến.

| Kịch bản | Tác nhân/sự kiện | Tác hại có thể xảy ra | Kiểm soát ưu tiên |
| --- | --- | --- | --- |
| Truy cập chéo tài khoản | API thiếu row-level authorization | Lộ lịch trình hoặc địa chỉ của người khác | Kiểm tra quyền theo tài nguyên/tenant |
| Xuất hàng loạt | Nhân viên hoặc job có quyền quá rộng | Lộ quy mô lớn dữ liệu vị trí/người cần bảo vệ | Giới hạn export, duyệt theo mục đích, phát hiện bất thường |
| Sai người nhận | Event/email được gửi tới địa chỉ hoặc consumer sai | Thông tin cá nhân đến người không được phép | Xác minh đích, ràng buộc quyền, DTO theo consumer |
| Dữ liệu bị sửa | Thay đổi người được phép đón hoặc trạng thái cảnh báo | Quyết định sai hoặc bỏ sót điều kiện an toàn | Phân quyền ghi, xác minh, lịch sử thay đổi và cảnh báo |
| Dữ liệu lỗi thời | Vị trí hoặc chỉ dẫn cũ hiển thị như mới | Điều phối sai hoặc phản ứng chậm | Timestamp, TTL, trạng thái độ mới, fallback |
| Debug log | Middleware ghi request/response body | Tiết lộ vị trí/nhân thân qua kho log | Log allowlist và lọc tại nguồn |
| Môi trường test | Snapshot production được sao chép | Dữ liệu nhạy cảm ở môi trường kiểm soát yếu hơn | Dữ liệu tổng hợp, cấm copy không có đánh giá |
| Mất sẵn sàng | Dịch vụ hoặc kho dữ liệu ngừng đáp ứng | Không truy cập thông tin an toàn khi cần | Phương án dự phòng, kiểm tra khôi phục và giám sát |

Trong các trường hợp có người bị ảnh hưởng đáng kể, đánh giá nên có chủ nghiệp vụ và chuyên gia an toàn liên quan tham gia; kỹ thuật đơn thuần không thể tự xác định mọi hậu quả.

## 9. Phân tích theo từng ranh giới dữ liệu

```mermaid
flowchart TD
    U[Người dùng hoặc thiết bị] --> I[Ingress: xác thực, mục đích, validation]
    I --> S[Service xử lý theo quyền]
    S --> DB[(Kho dữ liệu có phân loại)]
    S --> R[Kết quả tối thiểu theo vai trò]
    R --> P[Người nhận được ủy quyền]
    S --> E[Event và worker]
    S --> L[Log / tracing / metrics đã rút gọn]
    DB --> B[Backup và quy trình phục hồi]
    DB --> T[Môi trường thử nghiệm: dữ liệu giả]
```

Ở mỗi mũi tên, hỏi:

- Dữ liệu nào đi qua, ở **mức chi tiết** và **thời gian sống** nào?
- Người nhận có **mục đích** và **quyền** với đúng bản ghi không?
- Khi dữ liệu sai, thiếu, quá hạn hoặc bị xem trái phép, có kịch bản tác hại tới an toàn không?
- Có bản sao phát sinh ở log, cache, message broker, file xuất, bảng tạm, chỉ mục, backup hoặc test?
- Nếu một bước quan trọng thất bại, hệ thống có **phương án xử lý an toàn** không?

Một ranh giới kỹ thuật nằm “trong mạng nội bộ” không mặc nhiên là ranh giới tin cậy cho mọi dữ liệu safety-impact cao.

## 10. Thu thập và xử lý dữ liệu liên quan đến an toàn

### 10.1. Hợp đồng đầu vào theo mục đích

Ví dụ một yêu cầu chia sẻ vị trí tạm thời cho một chuyến đang hoạt động có thể được mô tả như sau:

```json
{
  "tripRef": "TRIP-DEMO-024",
  "location": {
    "regionCode": "REGION-DEMO-A",
    "observedAt": "2026-01-01T09:00:00Z"
  },
  "sharingMode": "ACTIVE_TRIP_ONLY"
}
```

Đây là payload giả dùng để minh họa; **không giả định mã vùng đủ** cho mọi nhiệm vụ an toàn. Một dịch vụ cần điều phối ở độ chính xác cao có thể cần tọa độ khi nhiệm vụ thực tế cho phép. Không nên thu thêm lịch sử hành trình, hồ sơ quan hệ hay địa chỉ thường trú chỉ vì một API đang có quyền nhận vị trí tạm.

Tại ingress:

1. Xác thực người gửi và đối tượng được phép chia sẻ.
2. Xác minh mục đích và trạng thái công việc đang hoạt động từ nguồn đáng tin, không tin mọi giá trị do client tự khai.
3. Kiểm tra phạm vi trường và giới hạn độ chi tiết theo use case.
4. Giới hạn số bản ghi, thời gian và khả năng gửi hàng loạt.
5. Không phản chiếu địa chỉ, vị trí, hồ sơ sức khỏe hoặc token trong thông báo lỗi.
6. Thiết kế hành vi khi dữ liệu thiếu/cũ/không hợp lệ mà không dẫn người dùng tới quyết định nguy hiểm.

### 10.2. Không lạm dụng tín hiệu “safety” để mở quyền

Một client gửi `reason=safety` không tự chứng minh được tình huống khẩn cấp hoặc quyền xem vị trí của người khác. Quyết định phải dựa trên nhiệm vụ, quyền, bối cảnh và dữ liệu từ các nguồn đáng tin.

Các quyền hỗ trợ an toàn đặc biệt cần được **định nghĩa và kiểm thử trước**. Không dùng một trường lý do tự do để bỏ qua kiểm tra quyền ở toàn bộ hệ thống.

## 11. Quyền truy cập và tiết lộ có điều kiện

Áp dụng **need-to-know** và quyền tối thiểu, nhưng cần xét cả yêu cầu truy cập đúng thời điểm trong một chức năng liên quan đến an toàn.

| Vai trò/đường dùng | Thông tin cần thiết có thể khác nhau | Kiểm soát |
| --- | --- | --- |
| Người dùng tự xem dữ liệu của mình | Trạng thái và thông tin của đúng tài nguyên | Xác thực và authorization theo bản ghi |
| Người được ủy quyền trong nhiệm vụ đang hoạt động | Chi tiết cần cho nhiệm vụ, có thời hạn | Phạm vi nhiệm vụ, thời gian và audit |
| Nhân viên hỗ trợ thông thường | Mã vụ việc và trạng thái xử lý | Masking hoặc projection, không xem dữ liệu gốc nếu không cần |
| Bộ phận chuyên trách trong quy trình an toàn | Dữ liệu tăng thêm theo quy trình được phê duyệt | Đánh giá quyền, điều kiện, giám sát và kết thúc quyền |
| Bộ phận phân tích | Dữ liệu tổng hợp/giảm chi tiết | Kiểm tra nhóm nhỏ và khả năng suy diễn |
| Đối tác bên ngoài | Chỉ trường phục vụ nghĩa vụ/nhiệm vụ được xác định | Hợp đồng dữ liệu, bảo vệ truyền, đối soát nơi nhận |

**Truy cập khẩn cấp (break-glass)**, nếu cần, phải được thiết kế theo nhiệm vụ với chủ thể có thẩm quyền, lý do, phạm vi, thời hạn, audit, cảnh báo và rà soát sau sự kiện. Đây không phải tài khoản dùng chung hay đường vòng cho mọi nhân viên.

Một thiết kế quá hạn chế có thể cản trở xử lý an toàn, nhưng một thiết kế mở toàn bộ quyền dưới danh nghĩa khẩn cấp có thể gây tác hại khác. Cân bằng phải có tiêu chí và bằng chứng thực nghiệm.

## 12. Đảm bảo toàn vẹn và tính mới của dữ liệu

Trong các chức năng liên quan đến an toàn, **dữ liệu sai** đôi khi nguy hiểm hơn dữ liệu không có. Cần quy định nguồn đáng tin và trạng thái xác thực.

Có thể lưu hoặc truyền metadata tối thiểu:

```json
{
  "eventType": "SafetyStatusUpdated",
  "caseRef": "CASE-DEMO-017",
  "status": "REVIEW_REQUIRED",
  "observedAt": "2026-01-01T09:00:00Z",
  "sourceType": "AUTHORIZED_OPERATOR"
}
```

Đây không phải bằng chứng tuyệt đối dữ liệu là đúng. Hệ thống thực tế cần xác thực nguồn gửi, tính hợp lệ của chuyển trạng thái, version hoặc sequence, xử lý duplicate/out-of-order, thời gian hiệu lực và thông báo khi dữ liệu không còn mới.

### 12.1. Trạng thái không chắc chắn

Tránh hiển thị dữ liệu cũ như thông tin đang được xác nhận. Trong quy trình an toàn, có thể cần các trạng thái `UNKNOWN`, `STALE`, `UNVERIFIED`, `CONFIRMED` thay vì chỉ `true/false`. Khi không có đủ bằng chứng, thiết kế hành vi dự phòng phù hợp nhiệm vụ thay vì âm thầm đoán trạng thái.

### 12.2. Hạn chế dữ liệu dẫn xuất gây quyết định sai

Nếu một hệ thống dùng kết quả mô hình hoặc quy tắc tự động để hỗ trợ an toàn, cần ghi rõ mục đích, độ tin cậy, giới hạn áp dụng và tình huống cần người chịu trách nhiệm kiểm tra. Không tự xem điểm dự đoán là sự thật hoặc cho phép một thuộc tính nhạy cảm bị suy diễn trở thành cơ sở quyết định ngoài mục đích đã được duyệt.

## 13. Log, trace, metrics và bản sao vận hành

Log có thể giúp điều tra sự cố, nhưng chính việc ghi chi tiết cũng có thể làm lộ địa chỉ, vị trí hoặc thông tin người cần bảo vệ.

Ví dụ log tối giản khi truy cập vị trí bị từ chối:

```json
{
  "event": "location.read.denied",
  "resourceRef": "CASE-DEMO-017",
  "actorRole": "standard_support",
  "reasonCode": "NOT_ASSIGNED",
  "correlationId": "CORR-DEMO-033"
}
```

Khi kiểm tra log thực tế, cần xem cả HTTP proxy, SDK, middleware, tracing baggage, exception handler, APM, thông báo cảnh báo và các log của bên thứ ba.

| Nơi chứa phụ | Dữ liệu có thể rò rỉ | Kiểm soát phù hợp |
| --- | --- | --- |
| HTTP access log | URL, query, đôi khi header có mã định danh/vị trí | Tránh dữ liệu nhạy cảm trong URL; lọc trước khi ghi |
| Request/response debug | Payload vị trí, dữ liệu trẻ em/sức khỏe | Không capture body mặc định; allowlist |
| Distributed tracing | `userId`, location hoặc hành trình trong span attribute | Không dùng PII làm tag, chỉ giữ metadata cần |
| Metrics | Email, ID cá nhân làm nhãn | Dùng nhóm trạng thái/tác vụ thay định danh chi tiết |
| Cache/session | Đối tượng đầy đủ và bản sao dài hạn | Chỉ cache kết quả đủ, TTL và scope phù hợp |
| Event/retry/DLQ | Payload được nhân bản khi thất bại | Schema tối giản, TTL, kiểm soát replay |
| Crash dump | Snapshot bộ nhớ chứa giá trị đã giải mã | Kiểm soát tạo, quyền, lưu giữ và xóa |
| File export/screenshot | Tập dữ liệu được sao chép thủ công | Giới hạn export, xử lý an toàn và có lịch kết thúc |

**Masking trên giao diện xem log không đủ** nếu giá trị gốc đã đến collector. Tốt hơn là **không tạo log chứa giá trị thừa**, sử dụng schema log và lọc tại điểm phát sinh.

Audit cho truy cập đặc biệt có thể phải đủ để giải trình quyết định, nhưng vẫn nên ghi mã hành động, vai trò, phạm vi và thời điểm thay vì sao chép toàn bộ dữ liệu cá nhân vào hồ sơ audit.

## 14. Dữ liệu tại đối tác, backup và môi trường thử nghiệm

### 14.1. Chia sẻ với bên ngoài

Một đối tác thực hiện nhiệm vụ an toàn có thể cần dữ liệu chính xác trong khoảng thời gian ngắn. Phải xác định **đúng bên nhận, điều kiện kích hoạt, mức chi tiết, kênh truyền, khả năng chia sẻ tiếp và điều kiện kết thúc**. Việc bên nhận là “đối tác đã ký hợp đồng” không tự đủ để nhận toàn bộ dữ liệu safety-impact cao.

Nên xem cả **response** và dữ liệu đối tác có thể lưu tiếp, không chỉ payload gửi đi.

### 14.2. Backup và khôi phục

Backup có thể cần cho tính sẵn sàng và khả năng khôi phục chức năng liên quan đến an toàn. Tuy vậy, backup cũng là nơi chứa dữ liệu nhạy cảm, cần mã hóa, quyền và thời hạn riêng, kiểm tra phục hồi có kiểm soát.

Xóa một bản ghi ở kho chính không đồng nghĩa nó biến mất ngay khỏi mọi bản backup bất biến. Chính sách cần làm rõ vòng đời bản sao và cách **không tái kích hoạt dữ liệu đã hết quyền sử dụng hoặc quá hạn** khi restore.

### 14.3. Dữ liệu thử nghiệm

Để kiểm tra chức năng nhận biết trạng thái, quyền xem vị trí hay quy tắc người được đón, ưu tiên **dữ liệu giả/tổng hợp** dựng được các trường hợp thường, lỗi và ngoại lệ. Không dùng dữ liệu thật của trẻ em, người dễ bị tổn thương hoặc lịch trình nhạy cảm cho demo/test khi dữ liệu giả đã đủ.

Nếu có trường hợp đặc biệt cần dữ liệu từ production, phải có mục đích và quy trình phê duyệt, giảm khả năng nhận diện, quyền truy cập, thời gian lưu, log và bảo vệ artifact CI; không tự mặc định rằng đổi tên thành tên giả là đủ để ẩn danh.

## 15. Retention và quyền xóa dưới góc nhìn an toàn

Tối thiểu hóa giúp giảm **cửa sổ phơi lộ**: thông tin càng nhiều bản sao và tồn tại càng lâu thì phạm vi có thể bị dùng sai càng lớn. Nhưng với nhiệm vụ an toàn, giữ **không đủ lâu** hoặc xóa trường cần thiết quá sớm cũng có thể gây hại.

Cần phân biệt:

1. **Giai đoạn đang hoạt động:** dữ liệu cần cho nhiệm vụ hiện tại, với giới hạn thời gian và quyền tương ứng.
2. **Giai đoạn hoàn tất:** loại bớt vị trí/thông tin tức thời không còn cần; giữ những hồ sơ có mục đích hoặc nghĩa vụ riêng.
3. **Điều tra và khiếu nại:** nếu có nhu cầu giữ hợp lệ, xác định đúng tập dữ liệu, quyền và mốc kết thúc.
4. **Bản sao phụ:** cache, event, log, export, warehouse, backup và môi trường test có lịch và khả năng xóa khác nhau.
5. **Phục hồi hệ thống:** cần quy trình tránh đưa dữ liệu cũ trở lại dùng ngoài mục đích sau restore.

Ví dụ metadata vòng đời minh họa:

```yaml
purpose_id: ACTIVE_TRIP_COORDINATION
active_window: while_trip_is_active
data_requirements:
  - trip_reference
  - current_location_when_necessary
  - status_and_freshness
on_end:
  - stop_active_location_sharing
  - invalidate_unneeded_cache_entries
  - process_secondary_copies_per_approved_policy
exceptions:
  reviewed_by: responsible_owner
  require_scope_and_expiration: true
```

Không có một giá trị TTL hay số ngày cụ thể đúng cho mọi ứng dụng. Thời gian giữ phải được định nghĩa từ nhiệm vụ, rủi ro, quy định và điều kiện thực tế; **nhãn `safety` không tự cho phép lưu vô hạn**.

## 16. Đánh giá thay đổi và diễn tập

Safety impact có thể thay đổi khi một tính năng hoặc consumer mới xuất hiện, ngay cả khi bảng dữ liệu nguồn không đổi:

- Thêm khả năng chia sẻ vị trí thời gian thực hoặc hiển thị lịch sử.
- Mở rộng người nhận thông báo, nhóm hỗ trợ hoặc đối tác.
- Tạo export hàng loạt hoặc dashboard dữ liệu nhạy cảm.
- Bật APM, debug logging hoặc hệ thống phân tích event mới.
- Đổi chính sách TTL, giảm dự phòng hoặc thay cách khôi phục.
- Ghép thêm cột/nguồn cho phép suy diễn danh tính, lịch trình hoặc trạng thái sức khỏe.
- Dùng dữ liệu thật để thử nghiệm hay huấn luyện hệ thống dự đoán.
- Thêm trường ảnh hưởng quyết định quyền, danh sách người được phép hoặc cảnh báo an toàn.

Quy trình review nên kiểm tra: **mục đích**, **độ nhạy cảm**, **kịch bản tác hại**, **nơi nhận**, **tính đủ/chính xác**, **vòng đời**, **kiểm soát dự kiến** và **bằng chứng sau triển khai**.

### 16.1. Kiểm soát tự động có giới hạn

Scanner/classifier có thể phát hiện `precise_location`, `medical_alert` hoặc `child_contact` và gợi ý đánh giá safety impact, nhưng việc máy thấy từ khóa không chứng minh hậu quả. Cần owner xác nhận ngữ cảnh, khả năng liên kết và độ tin cậy.

Nếu dữ liệu từ một cột nhạy cảm đi qua phép biến đổi, các kết quả dẫn xuất cũng cần được đánh giá. **Hash, tokenization hoặc masking không tự động khiến dữ liệu vô danh**, và không có trong lineage không có nghĩa dữ liệu chưa từng được sao chép.

## 17. Ma trận kiểm soát safety theo giai đoạn

| Giai đoạn | Nguy cơ chính | Kiểm soát và cách kiểm chứng |
| --- | --- | --- |
| **Thiết kế mục đích** | Thu thập rộng dưới danh nghĩa an toàn | Tuyên bố mục đích cụ thể, ma trận trường cần, owner duyệt |
| **Thu thập** | Lấy trường/độ chính xác vượt nhu cầu | Schema allowlist, validation, chỉ thu theo điều kiện |
| **Gắn nhãn** | Đánh giá thiếu bối cảnh hoặc không cập nhật | Taxonomy + safety risk scenario + review khi đổi luồng |
| **Xử lý** | Service đọc sai người/sai hồ sơ, sử dụng dữ liệu cũ | Authorization theo bản ghi, timestamp, kiểm tra tính toàn vẹn |
| **Hiển thị** | Người không cần biết thấy địa chỉ/lịch trình | Projection theo vai trò, masking, giới hạn độ chính xác |
| **Truyền/chia sẻ** | Sai consumer, đối tác hoặc tập trường | Contract, field allowlist, authorization và kiểm tra egress |
| **Vận hành** | Lộ qua log, trace, DLQ, cache | Cấu hình không log raw payload, TTL, audit metadata |
| **Không sản xuất** | Bản sao dữ liệu thật gây rủi ro | Dữ liệu tổng hợp, kiểm tra artifact và lịch xóa |
| **Lưu/khôi phục** | Mất dữ liệu cần hoặc giữ quá lâu | Retention theo mục đích, backup/restore, kiểm soát quyền |
| **Kết thúc** | Dữ liệu tiếp tục chia sẻ khi nhiệm vụ đã xong | Invalidation, ngừng chia sẻ, kiểm tra bản sao |
| **Sự cố** | Tác hại tiếp diễn do xử lý chậm | Phát hiện, khoanh vùng, quy trình xử lý có owner |

Cần ưu tiên kiểm thử **đường lỗi, hết hạn, thay đổi quyền, chuyển trạng thái và khôi phục**, vì nhiều vấn đề an toàn chỉ xuất hiện ngoài đường đi thành công thông thường.

## 18. Tiêu chí kiểm thử và đo lường

Một bộ test minh họa cho hệ thống chia sẻ lịch trình:

```text
Given:
  - hồ sơ có vị trí và lịch trình ở mức chi tiết cao
  - một người dùng không có quyền với hồ sơ đó
When:
  - người dùng gọi API xem chi tiết hoặc yêu cầu export
Then:
  - request bị từ chối đúng chính sách
  - không trả field vị trí/lịch trình trong response hoặc lỗi
  - log/trace không chứa các giá trị nhạy cảm
  - không có event/export mới chứa dữ liệu trái phép

Given:
  - người được ủy quyền chỉ cần xem trạng thái
When:
  - họ yêu cầu trạng thái nhiệm vụ
Then:
  - response chỉ chứa trạng thái, mốc thời gian và mã tham chiếu đủ dùng
  - không mặc định trả toàn bộ lịch sử vị trí

Given:
  - nhiệm vụ đã kết thúc
When:
  - quy trình đóng nhiệm vụ chạy
Then:
  - chia sẻ thời gian thực kết thúc
  - dữ liệu trong cache/event phụ được xử lý theo lịch được duyệt
  - dữ liệu cần giữ theo nghĩa vụ riêng được bảo vệ đúng phạm vi
```

Các tiêu chí khác nên bao gồm:

| Trường hợp | Mong đợi |
| --- | --- |
| Dữ liệu vị trí cũ vượt ngưỡng hiệu lực | Không hiển thị như vị trí hiện tại; có trạng thái rõ |
| Người được ủy quyền bị thu hồi quyền | Không thể xem hay xuất dữ liệu sau khi quyền kết thúc |
| Nhân viên dùng break-glass | Chỉ trong điều kiện hợp lệ, có giới hạn và audit |
| Consumer event mới đăng ký | Phải đánh giá mục đích, trường và tác động trước khi nhận |
| Hệ thống log bật debug | Không ghi dữ liệu cá nhân safety-impact cao |
| Bản sao test từ production | Bị ngăn hoặc phải qua đánh giá và bảo vệ riêng |
| Backup được phục hồi | Đánh giá lại dữ liệu quá hạn/bị hạn chế và quyền |
| Dữ liệu quan trọng bị sửa | Lưu được lịch sử thay đổi và phát hiện hành vi bất thường |
| Dịch vụ phục vụ nhiệm vụ an toàn bị gián đoạn | Có cơ chế dự phòng theo nhu cầu thực tế được phê duyệt |

### 18.1. Các chỉ số hữu ích

- Tỷ lệ luồng dữ liệu safety-impact cao đã có owner và scenario review.
- Số endpoint/consumer cho phép truy cập trái phạm vi hoặc export vượt field allowlist.
- Số trường vị trí/lịch trình trong log, trace, DLQ, file test và bản sao không được duyệt.
- Thời gian thu hồi quyền sau khi nhiệm vụ kết thúc; số phiên chia sẻ vị trí quá hạn.
- Số tình huống dữ liệu lỗi thời được phát hiện trước khi gây quyết định sai.
- Kết quả diễn tập dự phòng/restore cho chức năng cần tính sẵn sàng.
- Số finding chưa khắc phục có tác động an toàn cao và thời gian đóng sau khi kiểm chứng.

Chỉ số “tất cả dữ liệu đã được gắn nhãn” không chứng minh đủ: **cần kiểm tra nhãn chính xác, quyền và dòng dữ liệu thực sự được thực thi**.

## 19. Quy trình xử lý khi phát hiện sự cố có tác động an toàn

Khi phát hiện dữ liệu vị trí hoặc thông tin an toàn nhạy cảm bị lộ hay bị thay đổi, quy trình phải ưu tiên **giảm nguy cơ tiếp diễn** đồng thời bảo toàn khả năng điều tra phù hợp.

1. **Xác minh và phân loại:** xác định dữ liệu, số người có thể bị ảnh hưởng, ngữ cảnh, kênh lộ/sửa và độ tin cậy của bằng chứng.
2. **Khoanh vùng:** chặn đường xuất tiếp diễn, thu hồi quyền hoặc token liên quan, hạn chế truy cập bản sao theo khả năng.
3. **Đánh giá sự an toàn của người bị ảnh hưởng:** phối hợp đội chịu trách nhiệm chuyên môn; nếu có nguy cơ hiện hữu, ưu tiên quy trình bảo vệ con người thay vì chỉ xử lý hệ thống.
4. **Khắc phục nguồn:** sửa authorization, serializer, logger, mapping, event, cấu hình export hoặc kiểm soát toàn vẹn.
5. **Rà soát bản sao:** kiểm tra log, cache, file, DLQ, APM, backup và môi trường test; chọn biện pháp xử lý phù hợp từng nơi.
6. **Kiểm chứng:** tái hiện bằng dữ liệu giả để chứng minh đường lỗi đã được khắc phục; không dùng hồ sơ nhạy cảm thật để trình diễn sự cố.
7. **Giải trình:** lưu dấu vết quyết định và đánh giá các yêu cầu thông báo/phản ứng theo điều kiện áp dụng; không khẳng định thời hạn thông báo chung khi chưa xác định khuôn khổ pháp lý.

Không chia sẻ bừa bãi chi tiết sự cố (nhất là vị trí hoặc danh tính người gặp nguy cơ) trong các kênh công khai hoặc ticket đông người; **báo cáo sự cố cũng cần được tối thiểu hóa dữ liệu**.

## 20. Bài tập tình huống có hướng dẫn

Một nền tảng tổ chức phương tiện đón người học có dữ liệu `learner_id`, `guardian_contact`, `pickup_point`, `pickup_time`, `authorized_pickup_person`, `live_vehicle_location` và `health_alert` (khi có nhu cầu cụ thể). Đội phát triển xây API `GET /trips/{tripId}` trả toàn bộ dữ liệu cho mọi tài khoản được đăng nhập. Dashboard hỗ trợ lưu lịch trình chi tiết trong 6 tháng “để tiện tìm lại”. Log ghi nguyên JSON response; event `TripStatusChanged` mang theo toàn bộ đối tượng chuyến; staging dùng snapshot production. Khi muốn giảm dữ liệu, một kỹ sư đề xuất xóa luôn cảnh báo quan trọng và không lưu bất kỳ trạng thái nào khi chuyến đang chạy.

**Yêu cầu:** Đánh giá safety impact và thiết kế lại chính sách phân loại/tối thiểu hóa mà vẫn bảo đảm nhiệm vụ an toàn có đủ thông tin.

### 20.1. Phân tích kịch bản và phân loại

| Điểm thiết kế | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Tài khoản đăng nhập nào cũng xem mọi chuyến | Lộ điểm đón, lịch trình, người được phép nhận | Authorization theo quan hệ/người được ủy quyền và đúng chuyến |
| Dashboard lưu lịch sử chi tiết lâu mặc định | Tăng khả năng theo dõi và lộ bản sao | Chứng minh thời hạn và độ chi tiết cần; ưu tiên trạng thái tổng hợp |
| Raw JSON trong log | Nhân bản thông tin an toàn sang log collector | Log sự kiện/mã lỗi tối thiểu, lọc tại nguồn |
| Event chứa full trip | Consumer không cần vẫn nhận chi tiết nhạy cảm | Event trạng thái với mã tham chiếu, kiểm tra quyền khi lấy bổ sung |
| Staging dùng production | Môi trường test tăng số nơi chứa dữ liệu trẻ em | Dùng dữ liệu giả; chỉ xử lý bản sao thật theo quy trình riêng nếu bắt buộc |
| Xóa cảnh báo an toàn vô điều kiện | Mất thông tin cần trong nhiệm vụ đang hoạt động | Chỉ giữ/hiển thị cảnh báo cần thiết cho người có nhiệm vụ; có mốc kết thúc |
| Không giữ trạng thái trong chuyến | Giảm khả năng điều phối và phản ứng khi có sự cố | Giữ trạng thái/độ mới tối thiểu phù hợp nhiệm vụ và phương án dự phòng |

Đánh giá safety impact đối với `pickup_point + pickup_time + learner_id` nên xét **tập kết hợp**, không phân loại từng cột tách biệt. `health_alert` có thể cần bảo vệ nghiêm ngặt, nhưng quyết định hiện diện trong dữ liệu phải dựa trên nhu cầu thực tế, quyền và điều kiện áp dụng.

### 20.2. Thiết kế lại response theo mục đích

Cho người giám hộ được ủy quyền xem chuyến liên quan, phản hồi có thể được rút gọn:

```json
{
  "tripRef": "TRIP-DEMO-024",
  "status": "IN_PROGRESS",
  "updatedAt": "2026-01-01T09:00:00Z",
  "estimatedArrival": "2026-01-01T09:20:00Z"
}
```

Một màn hình điều phối chuyên trách có thể cần điểm đón hoặc vị trí chi tiết hơn trong thời gian chuyến đang hoạt động, theo phân quyền và thời hạn. Trường cảnh báo an toàn nếu thật sự cần phải được cấp đúng người, đúng nhiệm vụ và không mặc định xuất hiện ở mọi response. Mẫu JSON là minh họa, không thay cho phân tích nghiệp vụ thực.

### 20.3. Kế hoạch khắc phục

1. Kiểm kê các trường, nguồn, nơi nhận, bản sao, người xem và chính sách hiện tại.
2. Viết mục đích riêng cho điều phối, người giám hộ xem trạng thái, hỗ trợ, ghi log và báo cáo thống kê.
3. Đánh giá tác hại về bí mật, toàn vẹn và sẵn sàng; xác định mức phân loại theo taxonomy được duyệt.
4. Tách DTO/API theo nhiệm vụ và phân quyền theo bản ghi, không chỉ xác thực đăng nhập.
5. Rút gọn event, log, cache và dashboard; ngăn tạo bản sao ngoài mục đích.
6. Thiết kế retention theo giai đoạn chuyến và ngoại lệ hợp lệ; xử lý backup/staging và quy trình restore.
7. Thêm kiểm thử chéo quyền, thay đổi trạng thái, dữ liệu lỗi thời, log, DLQ, thời điểm kết thúc và mất kết nối.
8. Xác minh bằng dữ liệu giả; lưu bằng chứng kiểm soát với metadata tối thiểu.

### Câu hỏi tự kiểm tra

1. Vì sao một lần lộ một lịch trình nhạy cảm có thể nguy hiểm hơn lộ nhiều bản ghi ít ảnh hưởng?
2. Safety impact có thể xuất hiện do dữ liệu bị **sửa** hoặc **không sẵn sàng** như thế nào?
3. Khi một dịch vụ chỉ cần cờ `approved`, vì sao không nên chuyển cả hồ sơ xác minh gốc?
4. Khi nào việc giảm retention quá mức có thể làm suy yếu nhiệm vụ an toàn?
5. Tokenization hoặc che một phần vị trí có luôn làm dữ liệu trở thành vô danh không?
6. Tại sao kiểm soát quyền theo vai trò đơn thuần chưa đủ cho dữ liệu vị trí của nhiều gia đình?
7. Nếu hệ thống đã tắt raw response ở API nhưng APM vẫn ghi body, kết luận giảm rủi ro có đúng không?
8. Một chức năng khẩn cấp cần truy cập dữ liệu nhạy cảm phải có các giới hạn và bằng chứng gì?

## 21. Điểm ghi nhớ

**Safety impact** đặt trọng tâm vào **hậu quả đối với con người**, không chỉ vào tổn thất kỹ thuật hoặc tài chính khi dữ liệu bị lộ. Đánh giá tốt phải mô tả được dữ liệu, bối cảnh, sự kiện sai lệch, đường dẫn tới tác hại, mức độ và sự không chắc chắn.

Để đưa đánh giá vào thiết kế, cần **xác định mục đích → chọn mức dữ liệu đủ để vận hành an toàn → phân loại tác động → hạn chế người nhận và thời gian sống → bảo vệ tính toàn vẹn/sẵn sàng → kiểm soát log, event, bản sao, dữ liệu test → xác minh và ứng phó sự cố**. Tối thiểu hóa có trách nhiệm là **giảm thông tin không cần thiết mà không loại bỏ thông tin thực sự cần cho chức năng an toàn**.

