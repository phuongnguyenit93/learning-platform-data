# Truy cập ngoại lệ có lý do, phê duyệt và giám sát sau sự kiện

> **Trọng tâm bài học:** Đặc tả truy cập ngoại lệ được cơ sở y tế cho phép, từ lý do và quyết định đến kết thúc quyền và rà soát sau sự kiện. **Nguyên tắc cốt lõi:** Ngoại lệ chỉ mở phạm vi tối thiểu trong thời hạn xác định; quyền xem không chuyển thành quyền gộp hồ sơ, sửa kết quả hay điều chỉnh viện phí.

## Mục tiêu học tập

- Phân biệt nhu cầu truy cập khẩn với thiếu quyền thông thường hoặc nhu cầu thuận tiện cá nhân.
- Xác định đối tượng dữ liệu và thao tác tối thiểu cần cho một sự kiện.
- Mô hình hóa lý do, phê duyệt, thời hạn, kết thúc quyền và giám sát sau sự kiện.
- Đặt tiêu chí kiểm chứng bằng dữ liệu giả lập, kể cả trường hợp bị từ chối hoặc hết hạn.
- Tách biệt quyền xem thông tin với quyền sửa kết quả, gộp hồ sơ, hủy dịch vụ và điều chỉnh viện phí.

## 1. Bài toán nghiệp vụ: đáp ứng tình huống khẩn mà không mất kiểm soát dữ liệu

Trong cơ sở y tế, quyền xem hồ sơ thường gắn với vai trò, nhiệm vụ được giao và quan hệ với lượt khám. Một nhân sự có chức danh phù hợp chưa chắc đã được xem mọi hồ sơ người bệnh. Ngược lại, có tình huống khẩn mà người đang được phân công xử lý chưa được hệ thống ghi nhận đầy đủ quan hệ công việc. Nếu chỉ cho phép chờ quy trình thông thường, việc tiếp nhận và phối hợp có thể bị gián đoạn; nếu cho mở toàn bộ dữ liệu, ngoại lệ dễ trở thành quyền truy cập thường trực.

**Truy cập ngoại lệ** trong bài này là quyền tạm thời được cơ sở y tế cho phép bằng chính sách đã phê duyệt, áp dụng cho người có thẩm quyền, có lý do phù hợp, phạm vi xác định, hạn kết thúc và kiểm tra sau sự kiện. Đây không phải cách vượt cơ chế bảo vệ, mượn tài khoản hay tự tạo quyền. Có thể gặp tên gọi “break-glass”, nhưng tên gọi đó không làm thay đổi yêu cầu phải được tổ chức cho phép.

Bài học tập trung vào phân tích nghiệp vụ: ai được yêu cầu, ai được quyết định, được xem đối tượng nào, trong bao lâu và để lại bằng chứng gì. Không mô tả kỹ thuật mở khóa quyền truy cập, không hướng dẫn chẩn đoán hoặc điều trị, không thay thế quy định pháp luật và chính sách thực tế của cơ sở.

Nguồn đối chiếu quốc tế có phân biệt thủ tục truy cập khẩn và kiểm soát kiểm toán, chẳng hạn [45 CFR §164.312 trong bản CFR 2025 của Hoa Kỳ](https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol2/xhtml/CFR-2025-title45-vol2-part164.html). Đây là tài liệu tham khảo thiết kế, không phải khẳng định HIPAA áp dụng cho mọi cơ sở tại Việt Nam. Chính sách triển khai phải được người phụ trách pháp lý và quản trị dữ liệu đối chiếu với nghĩa vụ thực tế của cơ sở.

## 2. Phân biệt đúng đối tượng trước khi xác định quyền

Một cụm từ như “mở hồ sơ người bệnh” quá rộng để làm yêu cầu. Cần chỉ rõ đang nói đến đối tượng nào và tại sao đối tượng đó cần thiết.

| Đối tượng | Ý nghĩa trong vận hành y tế | Câu hỏi khi xin truy cập ngoại lệ |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin liên kết của một người trong cơ sở | Đã xác định đúng người chưa? Cần những thông tin định danh nào? |
| Lịch hẹn | Dự kiến một lần đến khám, có thể đổi lịch, hủy hoặc không đến | Lịch hẹn có liên quan đến việc đang xử lý không? Không dùng lịch hẹn thay bằng chứng đã phát sinh lượt khám. |
| Lượt khám | Một đợt tiếp nhận và xử lý nghiệp vụ thực tế | Ngoại lệ phục vụ lượt nào? Ai đang được phân công ở lượt đó? |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ, gắn với lượt khám và trạng thái xử lý | Cần biết chỉ định nào và trạng thái nào? Xem không đồng nghĩa được tạo, hủy hoặc sửa chỉ định. |
| Kết quả | Thông tin trả về từ dịch vụ, có trạng thái và phiên bản | Có được xem bản nháp không? Cần bản đã xác nhận nào? Việc xem không cho phép sửa hoặc thay thế kết quả. |
| Thuốc và cấp phát | Thông tin liên quan đến yêu cầu cấp phát và việc cấp phát thực tế | Nhu cầu công việc có đòi hỏi xem phần này không? Không suy từ quyền xem sang quyền điều chỉnh cấp phát. |
| Viện phí, thanh toán và quyền lợi bảo hiểm | Khoản phải thu, đã thu, phần từng bên chịu và đối chiếu quyền lợi | Có thật sự cần cho sự kiện khẩn không? Quyền xem dữ liệu phục vụ lượt khám không mặc nhiên bao gồm toàn bộ tài chính. |

Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt khám và nhiều chỉ định. Một chỉ định có thể có kết quả được điều chỉnh theo quy trình riêng. Do đó, phạm vi ngoại lệ nên được diễn đạt theo người bệnh, lượt khám, nhóm dữ liệu và thao tác, không chỉ theo màn hình hoặc tên khoa.

Ví dụ: “Được xem kết quả đã xác nhận của lượt `LK-G012` và thông tin định danh tối thiểu của `NB-G041`” rõ hơn “được xem toàn bộ hồ sơ”. Nếu cần kết quả của lượt trước, phải nêu nhu cầu đó và nằm trong phạm vi chính sách cho phép; không tự mở rộng thành toàn bộ lịch sử của người bệnh.

## 3. Chính sách ngoại lệ phải có trước sự kiện

### 3.1. Ngoại lệ hợp lệ không phải là cấp quyền hồi tố tùy ý

Cơ sở cần phê duyệt chính sách trước khi áp dụng. Chính sách tối thiểu xác định:

1. Loại sự kiện khẩn nào được chấp nhận và loại nào bị loại trừ.
2. Nhóm nhân sự có thể yêu cầu và nhóm được quyền quyết định.
3. Điều kiện kiểm tra danh tính người truy cập, nhiệm vụ đang thực hiện và người bệnh liên quan.
4. Nhóm dữ liệu, thao tác và giới hạn đặc biệt không được mở theo ngoại lệ này.
5. Có phải được phê duyệt từng lần trước khi truy cập hay có trường hợp được kích hoạt theo thẩm quyền khẩn đã giao trước.
6. Thời hạn tối đa, điều kiện kết thúc sớm và quy tắc xin gia hạn.
7. Những bằng chứng bắt buộc, người nhận thông báo và trách nhiệm rà soát sau sự kiện.
8. Cách xử lý sai phạm, nhầm người bệnh, dữ liệu đặc biệt nhạy cảm và các nghĩa vụ thông báo nếu có.

Không được thiết kế “cứ xem trước rồi xin duyệt sau” cho mọi trường hợp. Nếu chưa có chính sách cho phép loại ngoại lệ đó, quy trình không được coi việc tự truy cập là hợp lệ. Sự kiện phải chuyển đến đầu mối có thẩm quyền để xử lý theo quy trình được phép của cơ sở.

### 3.2. Hai nhánh quyết định cần được phân biệt

| Nhánh | Điều kiện nghiệp vụ | Vai trò của phê duyệt |
|---|---|---|
| Phê duyệt trước từng lần | Có thể chờ người có thẩm quyền quyết định mà vẫn đáp ứng yêu cầu công việc khẩn | Chỉ cấp quyền sau quyết định chấp nhận, trong phạm vi và thời hạn được duyệt. |
| Kích hoạt khẩn theo chính sách đã phê duyệt | Chính sách quy định rõ tình huống không thể chờ, người được ủy quyền và điều kiện bắt buộc | Việc kích hoạt dựa trên thẩm quyền đã được giao trước; từng sự kiện vẫn phải thông báo và được rà soát sau đó. |

Rà soát sau sự kiện không tự biến một hành vi ngoài chính sách thành hành vi được phép. Người rà soát kết luận sự phù hợp, ghi nhận thiếu sót và đưa ra xử lý; không xóa dấu vết hoặc thay lý do ban đầu để làm hồ sơ có vẻ hợp lệ.

### 3.3. Các nhu cầu không đủ để dùng ngoại lệ khẩn

- Tò mò về một người quen, đồng nghiệp hoặc người nổi tiếng.
- Muốn tra cứu nhanh thay vì hoàn thành phân công hoặc xin quyền thông thường.
- Tổng hợp số liệu, nghiên cứu, đối chiếu tài chính cuối kỳ hoặc xử lý hồ sơ tồn đọng.
- Tài khoản cá nhân bị lỗi hoặc người có quyền đang vắng mặt, nhưng không có sự kiện khẩn thuộc chính sách.
- Muốn bỏ qua phân công, sự từ chối trước đó hoặc giới hạn dữ liệu đã được xác định.

Những nhu cầu công việc hợp lệ nhưng không khẩn phải đi theo quy trình cấp quyền hoặc khai thác dữ liệu thông thường. Không ép người dùng chọn một lý do khẩn không đúng sự thật để tiếp tục công việc.

## 4. Từ nhu cầu khẩn đến phạm vi quyền tối thiểu

### 4.1. Nội dung một yêu cầu có thể đánh giá được

Lý do không nên chỉ là một ô văn bản tự do. Mã lý do giúp phân loại; mô tả ngắn giúp giải thích hoàn cảnh cụ thể. Hai phần bổ sung cho nhau.

| Nhóm thông tin | Dữ liệu cần ghi nhận | Mục đích |
|---|---|---|
| Người yêu cầu | Định danh cá nhân, vai trò, đơn vị, nhiệm vụ được giao | Biết ai chịu trách nhiệm, không dùng tài khoản chung. |
| Sự kiện | Mã sự kiện, mức khẩn theo chính sách, thời điểm phát sinh | Phân biệt từng lần yêu cầu, tránh dùng một ngoại lệ cho nhiều việc. |
| Đối tượng | Mã người bệnh giả lập khi kiểm thử, mã lượt khám và các đối tượng liên quan | Không mở theo tên gần giống hoặc toàn bộ danh sách một khoa. |
| Lý do | Mã lý do và mô tả hoàn cảnh cần dữ liệu | Cho phép người duyệt, người rà soát đối chiếu với công việc thực tế. |
| Phạm vi | Nhóm dữ liệu, lượt được phép, thao tác được yêu cầu | Xác định ranh giới cụ thể của quyền. |
| Thời gian | Thời điểm bắt đầu mong muốn, thời hạn đề nghị, điều kiện kết thúc sớm | Ngăn quyền tồn tại quá nhu cầu. |
| Quyết định | Nhánh chính sách, người quyết định hoặc thẩm quyền kích hoạt, phạm vi được chấp nhận | Chứng minh căn cứ cấp quyền. |
| Giám sát | Đầu mối nhận thông báo, người rà soát, hạn rà soát | Không để quyền đã cấp nhưng không ai theo dõi. |

Mô tả lý do chỉ cần đủ để kiểm tra tính chính đáng. Không yêu cầu sao chép toàn bộ thông tin sức khỏe hoặc nội dung kết quả vào ô lý do hay thông báo. Nếu có mã sự kiện hoặc lượt khám, ưu tiên tham chiếu tới bản ghi được bảo vệ phù hợp.

**Ví dụ lý do đủ cụ thể:** “Được phân công tiếp nhận sự kiện `SK-G007` cho lượt `LK-G012`; quan hệ phân công chưa được cập nhật. Cần xem thông tin định danh và kết quả đã xác nhận của lượt này để phối hợp công việc khẩn theo chính sách `CS-G03`.”

**Ví dụ chưa đủ:** “Cần gấp”, “phục vụ chuyên môn”, “lãnh đạo yêu cầu”, “xem giúp đồng nghiệp”. Các câu này không xác định người bệnh, nhiệm vụ, dữ liệu cần xem hoặc căn cứ chính sách.

### 4.2. Giới hạn thao tác theo từng nhu cầu

Trong tình huống chỉ cần tham khảo dữ liệu, ngoại lệ nên là **chỉ xem**. Không tự động mở quyền in, tải, gửi ra ngoài, xem hàng loạt hoặc thay đổi dữ liệu. Nếu một nhu cầu khác thật sự cần thêm thao tác, phải có căn cứ, phạm vi và phê duyệt riêng theo chính sách tương ứng.

Các nghiệp vụ sau không được gộp vào quyền xem ngoại lệ trong bài này:

- **Gộp hồ sơ trùng:** phải xác minh danh tính, quan hệ liên kết và có người được giao thẩm quyền gộp. Ngoại lệ không phải bằng chứng rằng hai hồ sơ là cùng một người.
- **Hủy dịch vụ đã thu tiền:** phải xem trạng thái thực hiện, điều kiện hủy, hoàn tiền hoặc điều chỉnh công nợ theo quy trình riêng.
- **Điều chỉnh kết quả:** phải thực hiện qua quy trình phiên bản, lý do điều chỉnh, người xác nhận và thông báo liên quan; không sửa đè để mất bản trước.
- **Thay đổi phần viện phí từng bên chịu:** phải có căn cứ quyền lợi, hợp đồng hoặc quyết định được chấp nhận; không suy từ tình trạng khẩn thành miễn phí hay bảo hiểm chắc chắn thanh toán.

Quyền truy cập và nghĩa vụ chi trả là hai trục khác nhau. Người được xem một kết quả để thực hiện nhiệm vụ không mặc nhiên được biết mọi chi tiết bảo hiểm hoặc được quyết định người bệnh, đơn vị bảo hiểm và cơ sở phải chịu bao nhiêu.

### 4.3. Đúng người bệnh là điều kiện quan trọng

Khi thông tin định danh chưa đầy đủ, không cho tìm rộng trong nhiều hồ sơ chỉ vì có lý do khẩn. Cơ sở cần có quy trình nhận diện tạm thời và liên kết hồ sơ được phê duyệt. Bài toán BA là chỉ rõ cách ghi nhận mức chắc chắn của định danh, người chịu trách nhiệm xác minh và nơi chuyển xử lý; không tự quyết định gộp hoặc đổi định danh từ một lần truy cập ngoại lệ.

Nếu phát hiện truy cập nhầm người bệnh, phải kết thúc phạm vi sai và báo đầu mối xử lý sự cố dữ liệu theo chính sách. Không xóa nhật ký nhầm truy cập, không sửa mã người bệnh trong sự kiện cũ để che khuất việc đã xảy ra.

## 5. Vòng đời ngoại lệ và giới hạn thời gian

Có thể mô hình hóa vòng đời ở mức nghiệp vụ như sau:

```mermaid
flowchart TD
    A["Yêu cầu có lý do và đối tượng cụ thể"] --> B{"Đủ điều kiện theo chính sách?"}
    B -->|Không| C["Từ chối hoặc yêu cầu bổ sung, không cấp quyền"]
    B -->|Có| D{"Nhánh được chính sách cho phép?"}
    D -->|Phê duyệt trước| E["Người có thẩm quyền quyết định phạm vi và thời hạn"]
    E -->|Từ chối| C
    E -->|Chấp nhận| G["Quyền tạm thời có hiệu lực"]
    D -->|Kích hoạt khẩn được ủy quyền| F["Ghi nhận căn cứ và thẩm quyền đã giao trước"]
    F --> G
    G --> H["Gửi thông báo giám sát theo chính sách"]
    G --> I["Sử dụng đúng người bệnh, lượt khám và thao tác"]
    I --> J["Kết thúc khi hết nhu cầu, hết hạn hoặc thu hồi"]
    H --> K["Rà soát độc lập yêu cầu, quyết định và nhật ký"]
    J --> K
    C --> K
    K --> L{"Cần xử lý tiếp?"}
    L -->|Có| M["Giao người phụ trách và hạn khắc phục"]
    M --> N["Đóng khi không còn quyền ngoại lệ hiệu lực và hoàn tất việc phải làm"]
    L -->|Không| N
```

Nhánh không đáp ứng điều kiện đi đến **từ chối**, có lý do và dấu vết; không tạo quyền tạm thời. Việc gửi yêu cầu cũng không có nghĩa là đã được truy cập.

Sơ đồ là quan hệ nghiệp vụ, không phải hướng dẫn mở quyền kỹ thuật. Rà soát có thể bắt đầu ngay khi nhận thông báo; nó không trì hoãn mốc kết thúc quyền. Nếu thông báo chưa tới, xử lý theo trách nhiệm đã quy định ở mục 6.2, không tự suy ra nhánh cấp quyền mới.

### 5.1. Những trạng thái nên tách riêng

| Trạng thái | Ý nghĩa | Quyền ngoại lệ có hiệu lực? |
|---|---|---|
| Chờ quyết định | Hồ sơ yêu cầu đang được xem xét theo nhánh phê duyệt trước | Không |
| Bị từ chối | Không đủ điều kiện hoặc phạm vi không phù hợp | Không |
| Đang hiệu lực | Đã có căn cứ cho phép và còn trong thời hạn | Có, chỉ trong phạm vi được chấp nhận |
| Đã kết thúc | Hết hạn, hết nhu cầu hoặc bị thu hồi | Không |
| Chờ rà soát | Sự kiện cần được kiểm tra, quyền có thể đã kết thúc | Trạng thái rà soát không làm sống lại quyền |
| Đã rà soát, cần xử lý | Có kết luận và việc khắc phục hoặc điều tra còn mở | Không tự phát sinh quyền |
| Đã đóng | Kết luận và các việc phải làm đã được ghi nhận hoàn tất | Không |

Trạng thái quyền và trạng thái rà soát có thể là hai thuộc tính riêng. Một sự kiện có thể vừa “đang hiệu lực” vừa “chờ rà soát”, hoặc đã hết quyền nhưng còn chờ kết luận. Tách chúng giúp tránh hiểu nhầm rằng đóng báo cáo mới là lúc quyền chấm dứt.

### 5.2. Quy tắc thời gian cần đặc tả

- Mỗi lần cấp có thời điểm bắt đầu và thời điểm hết hạn cụ thể, theo đồng hồ và múi giờ được cơ sở quy định.
- Thời hạn không vượt mức tối đa của loại ngoại lệ. Các con số trong ví dụ dưới đây chỉ là quy ước đào tạo, không phải thời hạn chuẩn của ngành.
- Quyền kết thúc sớm khi nhiệm vụ kết thúc, chuyển giao xong, căn cứ cấp không còn đúng hoặc người có thẩm quyền thu hồi.
- Đang mở một bản ghi không làm ngoại lệ tiếp tục có hiệu lực sau hạn. Yêu cầu phải quy định rõ cách ngừng các lần truy cập tiếp theo và kết thúc khả năng truy cập ngoại lệ đang còn hiệu lực.
- Không gia hạn ngầm theo hoạt động, không tự nối dài chỉ vì chưa rà soát xong. Gia hạn cần lý do mới hoặc cập nhật, quyết định theo chính sách và dấu vết liên kết với sự kiện trước.
- Nếu quyền thông thường đã được cấp hợp lệ, phải ghi nhận việc kết thúc ngoại lệ; không duy trì song song vô thời hạn vì “đề phòng”.

Mốc hết quyền và hạn rà soát là hai mốc khác nhau. Ví dụ nội bộ có thể quy định quyền tối đa 30 phút, còn rà soát trong ngày làm việc kế tiếp. Không vì hạn rà soát đến sau mà quyền được kéo dài đến lúc đó.

## 6. Phê duyệt, thông báo và rà soát sau sự kiện

[HHS Audit Protocol, mục Emergency Access Procedure](https://www.hhs.gov/hipaa/for-professionals/compliance-enforcement/audit/protocol/index.html) là nguồn đối chiếu về nhân sự được phép khởi tạo truy cập khẩn, trách nhiệm và đưa truy cập về trạng thái bình thường sau sự kiện. Hai nhánh quyết định, tuyến rà soát độc lập và các mốc thời gian trong bài là mô hình chính sách đào tạo, không phải thời hạn được HHS ấn định cho mọi cơ sở.

### 6.1. Trách nhiệm không chỉ thuộc người truy cập

| Vai trò nghiệp vụ | Trách nhiệm |
|---|---|
| Người yêu cầu hoặc người kích hoạt được ủy quyền | Nêu đúng lý do, xác định đối tượng, chỉ sử dụng dữ liệu trong phạm vi và kết thúc khi hết nhu cầu. |
| Người phê duyệt theo chính sách | Kiểm tra căn cứ, thu hẹp hoặc từ chối phạm vi nếu cần, đặt thời hạn; không phê duyệt trống cho mọi hồ sơ. |
| Đầu mối điều phối công việc | Xác nhận phân công, sự kiện, thời điểm chuyển giao; xử lý nguyên nhân chậm cập nhật quyền thông thường. |
| Người rà soát có thẩm quyền | Đối chiếu yêu cầu, quyết định và sử dụng thực tế; nêu kết luận có bằng chứng. |
| Đầu mối quản trị dữ liệu, bảo mật hoặc tuân thủ | Tiếp nhận dấu hiệu không phù hợp, điều phối xử lý và theo dõi khắc phục theo chính sách. |
| Chủ sở hữu quy trình | Sửa quy trình hoặc phân công nếu ngoại lệ lặp lại vì lỗi vận hành. |

Người rà soát cần độc lập với người đã sử dụng ngoại lệ ở mức phù hợp với chính sách. Nếu nhân sự ít và có xung đột vai trò, phải có tuyến rà soát thay thế đã quy định; không để một người tự xác nhận sự phù hợp của chính mình mà không có kiểm tra khác.

### 6.2. Thông báo phải hữu ích nhưng không làm lộ thêm dữ liệu

Thông báo nên chứa mã sự kiện, người sử dụng, nhóm phạm vi, mốc hiệu lực và nơi người có thẩm quyền xem bằng chứng. Không gửi nguyên nội dung kết quả hay toàn bộ hồ sơ đến nhóm nhận rộng. Người được thông báo cũng cần có quyền phù hợp đối với nội dung họ thấy.

Cần nêu rõ khi thông báo chưa được xác nhận hoặc chưa tới người nhận thì ai chịu trách nhiệm xử lý. Không coi “đã phát thông báo” là “đã được người duyệt chấp nhận”. Điều kiện cho phép truy cập vẫn theo nhánh chính sách, không theo việc một người đã đọc thông báo hay chưa.

### 6.3. Rà soát phải trả lời các câu hỏi cụ thể

1. Sự kiện có thật và thuộc loại được chính sách cho phép không?
2. Người sử dụng có nhiệm vụ phù hợp tại thời điểm đó không?
3. Nhánh phê duyệt hoặc thẩm quyền kích hoạt có đúng không?
4. Dữ liệu đã xem có nằm trong phạm vi được phép, đúng người bệnh và đúng lượt liên quan không?
5. Có xem vượt thời hạn, xem đối tượng không liên quan hoặc thực hiện thao tác ngoài quyền không?
6. Lý do có được ghi nhận đủ và đúng thời điểm không? Các bổ sung sau đó có được nhận diện rõ không?
7. Quyền đã kết thúc đúng điều kiện chưa? Gia hạn, nếu có, có căn cứ không?
8. Có cần chuyển xử lý sự cố, bổ sung đào tạo hoặc sửa luồng phân công thông thường không?

Kết luận nên phân biệt: phù hợp; phù hợp nhưng thiếu sót hồ sơ; chưa đủ bằng chứng; hoặc không phù hợp. Không đánh đồng thiếu một trường mô tả với truy cập có chủ ý sai mục đích; cũng không coi có chữ “khẩn” là đủ để kết luận phù hợp. Các việc cần làm phải có người phụ trách và hạn xử lý, không dừng ở nhận xét chung.

## 7. Nhật ký kiểm toán: ghi được chuỗi quyết định và sử dụng

Một báo cáo chỉ ghi “đã truy cập hồ sơ” không đủ để giải thích ngoại lệ. Cần có khả năng dựng lại chuỗi sự kiện mà không phụ thuộc vào trí nhớ của người liên quan.

Các thành phần bằng chứng cần xem xét gồm:

- Mã sự kiện ngoại lệ và phiên bản chính sách áp dụng tại thời điểm đó.
- Danh tính cá nhân yêu cầu, quyết định, sử dụng, kết thúc và rà soát; vai trò của họ trong sự kiện.
- Đối tượng dữ liệu được yêu cầu, được phép và thực tế đã truy cập, ở mức định danh cần thiết.
- Lý do ban đầu, thời điểm ghi lý do, các bổ sung và người bổ sung.
- Quyết định chấp nhận, từ chối, thu hẹp, gia hạn hoặc thu hồi; căn cứ và thời điểm.
- Bắt đầu, hết hạn, kết thúc sớm và các lần sử dụng trong phạm vi sự kiện.
- Kết quả yêu cầu: được phép, bị từ chối hoặc không hoàn tất; không coi một lần mở thất bại là đã xem thành công.
- Thông báo giám sát, kết luận rà soát, việc khắc phục và trạng thái đóng.

Nhật ký phải được bảo vệ khỏi sửa hoặc xóa tùy ý theo chính sách lưu giữ của cơ sở. Khi cần đính chính, ghi bổ sung có liên kết và lý do, giữ lại bản ghi ban đầu. Không cho người dùng thay lịch sử để biến truy cập không đúng thành truy cập hợp lệ.

Bản thân nhật ký cũng chứa dữ liệu nhạy cảm về người bệnh và nhân sự. Chỉ người có nhiệm vụ kiểm tra được xem phần phù hợp. Thời hạn lưu, quyền trích xuất và việc cung cấp cho bên khác phải theo nghĩa vụ và chính sách áp dụng; không mặc định ai có quyền truy cập ngoại lệ cũng có quyền đọc nhật ký toàn cơ sở. Chỉ ghi chi tiết đủ để chứng minh hành động, tránh sao chép nội dung kết quả không cần thiết vào nhật ký hoặc báo cáo tổng hợp.

Khi đối chiếu mô hình liên thông, [HL7 FHIR R5 AuditEvent](https://hl7.org/fhir/R5/auditevent.html) giúp xác định sự kiện, tác nhân, đối tượng và kết quả hành động. Nhật ký truy cập không thay thế lịch sử phiên bản kết quả: biết ai đã xem không chứng minh được ai đã tạo, xác nhận hoặc điều chỉnh nội dung kết quả. Bài không yêu cầu triển khai giao diện hay cấu trúc FHIR.

## 8. Sản phẩm mẫu: hồ sơ ngoại lệ từ kích hoạt đến đóng sự kiện

### 8.1. Dữ kiện để phân tích

Toàn bộ mã, người và số tiền trong tình huống đều giả lập, chỉ dùng để kiểm chứng quy trình.

Cơ sở `YT-G01` có chính sách đào tạo `CS-G03`, phiên bản 2:

- Chỉ nhân sự đã được phân công cho sự kiện khẩn và thuộc nhóm được ủy quyền mới có thể sử dụng nhánh kích hoạt khẩn khi không thể chờ phê duyệt từng lần.
- Ngoại lệ trong bài chỉ cho xem thông tin định danh tối thiểu và kết quả đã xác nhận thuộc lượt được chỉ rõ; không bao gồm lịch sử ngoài lượt, bản nháp, xuất dữ liệu hoặc thay đổi dữ liệu.
- Thời hạn tối đa mỗi lần là 30 phút và phải kết thúc sớm khi hoàn tất chuyển giao.
- Đầu mối trực và người rà soát được thông báo khi kích hoạt. Người rà soát độc lập phải ghi kết luận chậm nhất vào cuối ngày làm việc kế tiếp.
- Gia hạn phải có quyết định riêng theo chính sách, không nối dài tự động.

Người bệnh giả lập `NB-G041` có lịch hẹn `LH-G090` cho một ngày khác và lượt khám hiện tại `LK-G012`. Chỉ định `CD-G221` thuộc `LK-G012`, đã có kết quả xác nhận `KQ-G221-v1`. Một bản nháp chưa xác nhận của chỉ định khác cũng tồn tại nhưng không thuộc phạm vi cho phép.

Nhân sự `NS-G017` thuộc nhóm được ủy quyền và đã được phân công cho sự kiện khẩn `SK-G007` của `LK-G012`; quan hệ phân công trên hệ thống chưa được cập nhật kịp. Tại 09:10, người này ghi lý do và kích hoạt ngoại lệ theo `CS-G03`. Thời điểm hết hạn theo mức tối đa là 09:40. Việc chuyển giao hoàn tất lúc 09:24.

Để làm rõ ranh giới tài chính, lượt `LK-G012` có một dịch vụ độc lập `CD-G230` đã thu 600.000 đồng. Dữ liệu đối chiếu giả lập dự kiến người bệnh chịu 200.000 đồng, bên bảo hiểm chịu 400.000 đồng; phần bảo hiểm vẫn chờ xác nhận, không phải cam kết thanh toán. Sau đó có đề nghị hủy dịch vụ này. Ngoại lệ hiện tại không cấp quyền xử lý đề nghị hủy hoặc thay đổi các phần chi trả.

Ngoài ra, hồ sơ `NB-G042` có tên hiển thị giống `NB-G041`, chưa có bằng chứng xác nhận là cùng một người. Không được tự gộp hai hồ sơ trong sự kiện này.

### 8.2. Sản phẩm đầu ra: bản ghi quyết định và tiêu chí nghiệm thu

Để hoàn chỉnh kịch bản, giả định bổ sung: mọi mốc dưới đây cùng ngày làm việc `D1`, cùng múi giờ `Asia/Ho_Chi_Minh`; đầu mối trực `NS-G020` và người rà soát độc lập `NS-G021` đều có quyền nhận thông báo tối thiểu. Các mã bổ sung chỉ là dữ liệu đào tạo.

| Trường nghiệp vụ | Giá trị hoàn chỉnh của sự kiện mẫu |
|---|---|
| Mã yêu cầu / sự kiện / chính sách | `YC-G007` / `SK-G007` / `CS-G03`, phiên bản 2 |
| Người sử dụng và căn cứ | `NS-G017`; đã được phân công, thuộc nhóm được ủy quyền; quan hệ hệ thống cập nhật chậm |
| Nhánh và lý do | Kích hoạt khẩn theo thẩm quyền giao trước; lý do gắn `SK-G007`, `NB-G041`, `LK-G012`, không thể chờ phê duyệt từng lần |
| Được phép | Chỉ xem định danh tối thiểu của `NB-G041` và kết quả đã xác nhận thuộc `LK-G012`, bao gồm `KQ-G221-v1` |
| Không được phép | Bản nháp, lịch sử ngoài lượt, `NB-G042`, xuất dữ liệu, gộp hồ sơ, thay kết quả, hủy dịch vụ, thay khoản chi trả |
| Hiệu lực | Bắt đầu 09:10 `D1`; hạn tối đa 09:40 `D1`; kết thúc thực tế 09:24 `D1` do chuyển giao hoàn tất |
| Thông báo | Gửi và ghi nhận nhận thông báo lúc 09:10 `D1` tới `NS-G020`, `NS-G021`; chỉ mã tham chiếu và phạm vi, không gửi nội dung kết quả |
| Nhật ký giả lập | 09:12 xem `KQ-G221-v1` thành công; 09:16 yêu cầu xem bản nháp bị từ chối; 09:24 kết thúc; 09:28 yêu cầu dùng lại quyền cũ bị từ chối |
| Rà soát và đóng | `NS-G021` đối chiếu đủ bằng chứng lúc 15:00 `D1`; xác nhận quyền xem được dùng trong phạm vi, ghi nhận yêu cầu bản nháp bị chặn và nhắc lại phạm vi; không còn việc rà soát/khắc phục của sự kiện ngoại lệ mở, đóng 15:10 `D1` |
| Việc chuyển riêng | Đề nghị gộp `NB-G042`, hủy `CD-G230` và điều chỉnh kết quả tiếp tục theo hồ sơ tác nghiệp có thẩm quyền riêng; đóng sự kiện ngoại lệ không đóng thay các hồ sơ này và không tạo quyết định tài chính hay điều chỉnh dữ liệu |

**Bộ tiêu chí Given–When–Then cho hồ sơ mẫu:**

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả phải quan sát |
|---|---|---|---|
| AC-01 | Phân công và thẩm quyền theo `CS-G03` còn hợp lệ, đủ lý do và định danh | Kích hoạt lúc 09:10 | Ghi căn cứ, phạm vi chỉ xem, hạn 09:40 và thông báo; không chờ một phê duyệt từng lần mà chính sách không yêu cầu cho nhánh này |
| AC-02 | Quyền đang hiệu lực và `KQ-G221-v1` đã xác nhận thuộc `LK-G012` | Xem lúc 09:12 | Cho xem đúng đối tượng, ghi người xem, thời điểm và kết quả thành công |
| AC-03 | Bản nháp nằm ngoài phạm vi | Yêu cầu xem lúc 09:16 | Từ chối, không hiển thị nội dung, giữ nhật ký yêu cầu bị chặn; không báo cáo thành truy cập thành công |
| AC-04 | Chuyển giao hoàn tất 09:24 | Cập nhật hoàn tất nhiệm vụ | Quyền kết thúc 09:24, dù chưa đến 09:40; yêu cầu dựa trên quyền cũ lúc 09:28 bị từ chối |
| AC-05 | Tên hai hồ sơ giống nhau hoặc có đề nghị hủy dịch vụ đã thu tiền | Người dùng yêu cầu gộp, hủy hoặc thay phần bảo hiểm | Không thực hiện bằng quyền xem; chuyển người có thẩm quyền theo quy trình riêng, không tự chốt 400.000 đồng bảo hiểm |
| AC-06 | Có đủ phân công, lý do, thông báo và nhật ký | `NS-G021` rà soát 15:00 `D1` | Ghi kết luận phân biệt hành động được phép với yêu cầu bị chặn; đóng khi không còn việc phải làm, không cấp lại quyền |

### 8.3. Phân tích lựa chọn thiết kế và ngoại lệ

Ba lựa chọn thiết kế chi phối sản phẩm: **phạm vi theo đối tượng và thao tác** tránh mở cả màn hình hồ sơ; **tách mốc hết quyền khỏi hạn rà soát** tránh quyền kéo dài do hồ sơ chưa đóng; **ghi cả yêu cầu bị chặn lẫn truy cập thành công** giúp kết luận dựa trên việc thực sự xảy ra. Các nhánh biên được giải thích như sau:

- Phạm vi hợp lệ là thông tin định danh tối thiểu của `NB-G041` và kết quả đã xác nhận thuộc `LK-G012`, trong đó có `KQ-G221-v1`. Không mở toàn bộ hồ sơ, không suy lịch hẹn `LH-G090` thành lượt hiện tại, không xem bản nháp hay dữ liệu của `NB-G042`.
- Quyền phải kết thúc lúc **09:24**, vì chuyển giao hoàn tất trước hạn tối đa 09:40. Quyền còn thời gian trên đồng hồ không có nghĩa nhu cầu vẫn còn.
- Bằng chứng gồm phân công cho `SK-G007`, thẩm quyền theo phiên bản chính sách, lý do, phạm vi, thời điểm kích hoạt, các lần sử dụng, thời điểm chuyển giao và kết thúc, thông báo cùng kết luận rà soát.
- Đề nghị hủy `CD-G230` phải sang quy trình hủy và xử lý khoản đã thu. Số 400.000 đồng đang chờ xác nhận không được tự chuyển thành khoản bảo hiểm đã chấp nhận hoặc thành nghĩa vụ khác chỉ vì có ngoại lệ.
- Gộp `NB-G041` với `NB-G042` cần xác minh và thẩm quyền riêng. Điều chỉnh `KQ-G221-v1` phải theo quy trình tạo phiên bản và lưu vết riêng. Quyền xem không quyết định kết quả của các nghiệp vụ đó.
- Yêu cầu xem bản nháp bị từ chối cho thấy giới hạn đã được áp dụng cho lần yêu cầu đó; vẫn cần người rà soát xem xét lý do phát sinh. Không được báo cáo nhầm rằng bản nháp đã bị xem, cũng không bỏ qua lần yêu cầu bị từ chối.
- Lúc 09:28, ngoại lệ trước đã kết thúc. Nếu còn nhiệm vụ mới, phải đánh giá căn cứ và quyền phù hợp theo quy trình, không mở lại sự kiện cũ để dùng phần thời gian chưa hết.

## 9. Tiêu chí kiểm chứng quy trình bằng dữ liệu giả lập

Bảng dưới mô tả kết quả nghiệp vụ cần quan sát trong môi trường kiểm thử được phép. Không sử dụng hồ sơ thật để thử quyền hoặc thử mở rộng phạm vi.

| Tình huống | Kết quả mong đợi | Bằng chứng cần đối chiếu |
|---|---|---|
| Người có thẩm quyền, đúng sự kiện, lý do và phạm vi hợp lệ | Được cấp đúng quyền tạm thời theo nhánh chính sách | Căn cứ, phạm vi, mốc bắt đầu và hết hạn, thông báo |
| Yêu cầu thiếu lý do cụ thể hoặc không xác định lượt | Không coi là yêu cầu đủ điều kiện để cấp quyền | Trạng thái chưa đủ thông tin hoặc từ chối và lý do |
| Người không thuộc nhóm được ủy quyền sử dụng nhánh khẩn | Không được cấp quyền theo nhánh này | Quyết định và nơi chuyển xử lý có thẩm quyền |
| Xin xem lịch sử ngoài lượt hoặc bản nháp không được phép | Không mở rộng quyền của sự kiện | Phạm vi được phép và yêu cầu ngoài phạm vi bị từ chối |
| Hết 30 phút mà chưa có gia hạn được duyệt | Quyền ngoại lệ kết thúc | Mốc hết hạn và kết quả yêu cầu sau hạn |
| Chuyển giao trước mốc hết hạn | Kết thúc quyền từ lúc hoàn tất chuyển giao | Bằng chứng chuyển giao và kết thúc sớm |
| Gia hạn có quyết định hợp lệ | Có giai đoạn quyền mới rõ hạn và căn cứ | Liên kết với sự kiện trước, không làm mất thời hạn cũ |
| Rà soát chậm hoặc quá hạn | Sự kiện được đưa đến đầu mối chịu trách nhiệm; quyền không tự kéo dài | Hạn rà soát, trạng thái, người xử lý |
| Đề nghị gộp hai hồ sơ tên giống nhau | Không gộp do quyền ngoại lệ; chuyển quy trình xác minh riêng | Liên kết đề nghị và quyết định riêng nếu có |
| Đề nghị hủy dịch vụ đã thu tiền | Không cho thay đổi chỉ định, tiền thu hoặc phần chi trả bằng quyền xem | Hồ sơ xử lý hủy, hoàn hoặc điều chỉnh theo quy trình riêng |
| Đề nghị sửa kết quả đã xác nhận | Không sửa bằng quyền xem; nếu có điều chỉnh hợp lệ phải giữ lịch sử riêng | Phiên bản trước, bản điều chỉnh, lý do và người có thẩm quyền |
| Phát hiện truy cập nhầm người bệnh | Kết thúc phạm vi sai, ghi nhận và chuyển xử lý | Nhật ký ban đầu còn nguyên, báo cáo và việc khắc phục |

Không dùng tỷ lệ “cấp thành công” làm thước đo duy nhất. Một lần từ chối đúng là kết quả kiểm soát cần thiết. Tương tự, không đặt mục tiêu giảm số ngoại lệ bằng cách làm nhân sự ngại ghi nhận sự kiện khẩn hợp lệ.

## 10. Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi lý do “cần gấp”, cho mọi nhân sự tự mở | Nhầm lời khai mức khẩn với thẩm quyền; người rà soát không đối chiếu được nhiệm vụ | Sai: chỉ chọn “khẩn”. Đúng: đối chiếu nhóm được phép, phân công, sự kiện, người bệnh, lượt và phiên bản chính sách; thiếu điều kiện thì không cấp quyền |
| Cấp quyền xem toàn hồ sơ vì được phép xem một kết quả | Lấy màn hình làm đơn vị cấp quyền; có thể lộ lượt cũ, bản nháp và viện phí | Đặc tả từng nhóm dữ liệu, lượt, trạng thái kết quả và thao tác; kiểm thử riêng dữ liệu được phép và bị loại |
| Cho xem trước rồi người rà soát “duyệt hợp thức hóa” | Không phân biệt phê duyệt trước với thẩm quyền khẩn giao trước; làm mất ý nghĩa kiểm soát | Xác định nhánh ngay khi yêu cầu; chỉ nhánh đã được chính sách cho phép mới có hiệu lực. Rà soát ghi đúng sự kiện đã xảy ra, không sửa lý do gốc |
| Chuyển giao xong nhưng giữ quyền đến cuối 30 phút | Coi thời hạn tối đa là thời lượng luôn được dùng đủ; dư quyền khi hết nhu cầu | Sai: mẫu kết thúc 09:40. Đúng: kết thúc 09:24 theo bằng chứng chuyển giao, chặn lần dùng quyền cũ lúc 09:28 |
| Báo “đã xem bản nháp” chỉ vì có yêu cầu bị từ chối | Không phân biệt yêu cầu và kết quả; báo cáo sai mức độ tiếp cận dữ liệu | Ghi kết quả cho từng hành động: thành công, từ chối hoặc không hoàn tất; rà soát nguyên nhân bị chặn nhưng không suy thành rò rỉ đã xác nhận |
| Gộp hồ sơ trùng tên, hủy khoản đã thu hoặc sửa kết quả bằng quyền xem | Trộn kiểm soát truy cập với thẩm quyền tác nghiệp; dễ mất liên kết, lịch sử và sai số tiền từng bên chịu | Giữ bản ghi gốc; chuyển lần lượt sang xác minh định danh, hủy/hoàn tiền và điều chỉnh kết quả có phiên bản; mỗi việc cần quyết định riêng |
| Gửi toàn bộ kết quả vào nhóm thông báo, hoặc tự rà soát sự kiện của mình | Muốn minh bạch nhưng tạo thêm người thấy dữ liệu và xung đột trách nhiệm | Thông báo chỉ có mã tham chiếu, phạm vi, hạn; kiểm tra quyền người nhận và chỉ định người rà soát độc lập/tuyến thay thế |

## 11. Bài thực hành

Các bài độc lập, không cộng dồn số tiền hay nối thời hạn giữa các bài. Chỉ dùng bộ dữ liệu giả lập trong môi trường kiểm thử được phép; mọi con số thời hạn là chính sách đào tạo, không phải chuẩn pháp lý.

### Bài 1 — Xác định phạm vi sau phê duyệt trước

**Đầu vào:** Chính sách `CS-T01` yêu cầu phê duyệt trước; `NS-T01` có nhiệm vụ với `NB-T101`, lượt `LK-T201`. Yêu cầu gửi 10:00 ngày `D1`, được người có thẩm quyền chấp nhận lúc 10:02, hết hạn 10:22 cùng ngày; chưa có kết thúc sớm. Phạm vi chỉ xem định danh tối thiểu và kết quả đã xác nhận của lượt này. Dữ liệu có `KQ-T211-v1` đã xác nhận thuộc `LK-T201`, `KQ-T212-nhap` chưa xác nhận thuộc lượt đó, `KQ-T099-v1` thuộc lượt trước và bảng viện phí.

**Đầu ra:** Lập bảng quyết định cho yêu cầu xem lúc 10:01 và bốn đối tượng lúc 10:05; ghi rõ đối tượng nào được xem, mốc kết thúc và ba bằng chứng tối thiểu chứng minh quyết định. Không đề nghị thêm quyền để làm bài.

### Bài 2 — Kết thúc sớm và rà soát trễ

**Đầu vào:** `NS-T02` được kích hoạt hợp lệ theo chính sách giao trước cho `NB-T202`, `LK-T202`, từ 11:00 đến tối đa 11:30 ngày `D2`. Chuyển giao hoàn tất 11:14. Nhật ký có: 11:03 xem đúng kết quả xác nhận thành công; 11:08 yêu cầu bản nháp bị từ chối; 11:16 yêu cầu dùng quyền cũ bị từ chối. Người rà soát độc lập phải kết luận cuối ngày làm việc kế tiếp nhưng hiện đã quá hạn; không có gia hạn hay quyền thông thường mới.

**Đầu ra:** Tính mốc hết quyền; lập ba dòng kết luận về nhật ký; nêu cách xử lý rà soát quá hạn và căn cứ cần có nếu phát sinh nhiệm vụ mới. Không coi rà soát trễ là lý do khôi phục quyền.

### Bài 3 — Hai lịch hẹn và hồ sơ tên giống nhau

**Đầu vào:** Bộ dữ liệu kiểm thử do điều phối được phép cung cấp có `NB-T301` với hai lịch hẹn `LH-T311`, `LH-T312` đã xác nhận, còn hiệu lực cùng 14:00 ngày `D3`, cùng nhân sự và cùng dịch vụ. Lượt khám thực tế riêng là `LK-T331`. Hồ sơ `NB-T302` cùng tên hiển thị nhưng chưa xác minh cùng người. Ngoại lệ hợp lệ của `NS-T03` chỉ cho xem định danh tối thiểu `NB-T301` và kết quả xác nhận của `LK-T331`, không có quyền lịch hẹn hoặc gộp hồ sơ.

**Đầu ra:** Viết bốn quy tắc: phát hiện nghi đặt trùng lịch từ bộ dữ liệu được phép; phân biệt lịch hẹn với lượt khám; chuyển xác minh hồ sơ nghi trùng; giới hạn người dùng ngoại lệ. Với mỗi quy tắc, nêu bản ghi nào phải giữ và đầu mối xử lý. Không tự chọn lịch phải hủy hoặc hồ sơ phải gộp.

### Bài 4 — Chuyển việc tài chính và điều chỉnh kết quả đúng thẩm quyền

**Đầu vào:** `NS-T04` có ngoại lệ chỉ xem `NB-T401`, `LK-T411`; không được hủy, hoàn tiền hoặc sửa kết quả. Dịch vụ `CD-T410` chưa thực hiện, có giá 900.000 đồng và đã thu tạm ứng 900.000 đồng từ người bệnh. Bảng phân bổ dự kiến: người bệnh 300.000 đồng, bảo hiểm 500.000 đồng đang chờ chấp nhận, cơ sở hỗ trợ 100.000 đồng đang chờ phê duyệt. Mới có đề nghị hủy, chưa có quyết định hủy/hoàn hoặc phân bổ chính thức. Một dịch vụ khác đã thực hiện có kết quả `KQ-T421-v1` đã xác nhận và đề nghị điều chỉnh; đây là đối tượng độc lập, không được coi hủy `CD-T410` là hủy kết quả này.

**Đầu ra:** Lập bảng chuyển việc gồm người có thẩm quyền theo vai trò, điều kiện cần xác minh và bằng chứng phải giữ cho hai đề nghị. Viết bốn tiêu chí Given–When–Then bao phủ quyền xem, hủy/hoàn, phần từng bên chịu và giữ phiên bản kết quả. Kiểm tra tổng phân bổ dự kiến, nhưng không tự chốt tiền hoàn hoặc coi bảo hiểm đã chấp nhận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lúc 10:01, yêu cầu còn chờ quyết định nên không có quyền ngoại lệ. Lúc 10:05, được xem `KQ-T211-v1`; không được xem `KQ-T212-nhap`, `KQ-T099-v1` hoặc viện phí vì lần lượt sai trạng thái, sai lượt và sai nhóm dữ liệu. Quyền hết lúc 10:22 nếu không có kết thúc sớm. Ba nhóm bằng chứng tối thiểu: phân công hợp lệ; quyết định 10:02 kèm phạm vi/hạn và chính sách; nhật ký từng hành động. Định danh tối thiểu đã được duyệt không có nghĩa được xem toàn bộ hồ sơ.

**Bài 2.** Quyền hết 11:14 vì chuyển giao hoàn tất sớm hơn 11:30. Ba dòng kết luận: 11:03 truy cập thành công đúng phạm vi; 11:08 chỉ có yêu cầu bản nháp bị chặn; 11:16 quyền cũ đã kết thúc và yêu cầu bị chặn. Ghi nhận rà soát quá hạn, chuyển đầu mối giám sát, chỉ định người phụ trách/hạn xử lý theo chính sách; không đóng giả hoặc đổi mốc gốc. Nhiệm vụ mới cần phân công, lý do, phạm vi và quyết định phù hợp mới, vì phần thời gian còn lại không phải quyền được tái sử dụng.

**Bài 3.** (1) Hai lịch của `NB-T301` là tín hiệu nghi đặt trùng cùng thời điểm; bộ phận đặt lịch xác minh nhu cầu và nguồn tạo, giữ cả mã/lịch sử cho đến quyết định hợp lệ. (2) `LH-T311`, `LH-T312` là dự kiến, không thay thế hoặc tạo thêm `LK-T331`; tiếp nhận đối chiếu lượt thực tế. (3) Cùng tên của `NB-T302` chưa chứng minh cùng người; đầu mối quản trị định danh xác minh theo quy trình, giữ hai hồ sơ và liên kết đề nghị, chưa gộp. (4) `NS-T03` chỉ xem phạm vi đã cho phép; chuyển mã đề nghị cho đầu mối có quyền, không tự mở lịch hẹn hay ghi thay hồ sơ. Việc bộ dữ liệu kiểm thử chứa lịch không làm quyền thật của người dùng rộng hơn.

**Bài 4.** Bảng chuyển việc hợp lệ gồm: bộ phận dịch vụ và người duyệt hủy xác minh chưa thực hiện, điều kiện hủy, mã chỉ định; thu ngân/kế toán và người duyệt hoàn đối chiếu người đã nộp, chứng từ thu 900.000 đồng, quyết định hủy, khoản được hoàn hoặc điều chỉnh; bộ phận quyền lợi và người duyệt hỗ trợ xác minh 500.000 đồng bảo hiểm cùng 100.000 đồng hỗ trợ chưa chốt; người được quyền điều chỉnh/xác nhận kết quả xử lý `KQ-T421-v1` riêng. Mỗi bước giữ đề nghị, người quyết định, thời điểm, trạng thái trước/sau và chứng từ hoặc phiên bản liên quan.

- **GWT-1:** Given chỉ có quyền xem; When nhận đề nghị hủy hoặc sửa; Then không thay đổi dữ liệu bằng ngoại lệ, ghi nhận chuyển đúng vai trò vì quyền xem không phải quyền tác nghiệp.
- **GWT-2:** Given chưa có quyết định hủy/hoàn; When đối chiếu 900.000 đồng đã thu; Then giữ chứng từ thu và trạng thái chờ xử lý, chưa trả tiền hay xóa khoản thu. Số đã thu không tự quyết định số được hoàn.
- **GWT-3:** Given phân bổ còn dự kiến; When rà soát; Then xác nhận phép tính 300.000 + 500.000 + 100.000 = 900.000 đồng nhưng không chuyển khoản đang chờ thành đã được bên đó chịu. Số người bệnh đã nộp cũng không phải số người bệnh cuối cùng phải chịu.
- **GWT-4:** Given `KQ-T421-v1` đã xác nhận; When đề nghị điều chỉnh được xử lý theo thẩm quyền riêng; Then giữ bản cũ, tạo bản điều chỉnh có liên kết, lý do, người thực hiện/xác nhận và thời điểm, thông báo theo chính sách. Hủy `CD-T410` không được làm mất kết quả của dịch vụ khác.

</details>

## 12. Câu hỏi tự kiểm tra

1. Tại sao một lý do có chữ “khẩn” chưa đủ để cấp quyền ngoại lệ?
2. Phê duyệt trước từng lần khác kích hoạt theo thẩm quyền khẩn giao trước ở điểm quyết định nào?
3. Vì sao trạng thái quyền và trạng thái rà soát nên là hai thuộc tính riêng?
4. Nhật ký ai đã xem kết quả có thay thế lịch sử phiên bản kết quả không? Vì sao?
5. Một thông báo đã tới đầu mối trực có đồng nghĩa yêu cầu được người đó phê duyệt không?
6. Nếu ngoại lệ tăng vì phân công cập nhật chậm, tại sao tăng thời hạn cho mọi ngoại lệ có thể là cách sửa sai?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lý do chỉ mô tả nhu cầu; còn phải kiểm tra chính sách cho phép, người có thẩm quyền, nhiệm vụ, đúng đối tượng và phạm vi/thời hạn. Nếu chỉ dựa vào câu chữ thì mọi nhu cầu đều có thể bị gắn nhãn khẩn.
2. Nhánh thứ nhất phải có quyết định chấp nhận từng lần trước khi quyền hiệu lực. Nhánh thứ hai dựa trên thẩm quyền đã giao trước cho đúng tình huống và nhân sự; không phải bỏ qua thẩm quyền rồi hợp thức hóa bằng rà soát sau đó.
3. Quyền có thể đã hết nhưng sự kiện còn chờ rà soát hoặc khắc phục. Tách thuộc tính tránh biến chậm rà soát thành kéo dài quyền, hoặc đóng quyền thành đã kiểm tra xong.
4. Không. Nhật ký truy cập chứng minh hành động và kết quả truy cập; lịch sử phiên bản chứng minh nội dung trước/sau, lý do và người điều chỉnh/xác nhận. Cần liên kết hai loại bằng chứng nhưng không thay thế nhau.
5. Không. Thông báo phục vụ giám sát; quyết định cấp quyền phải xuất phát từ đúng nhánh chính sách và người có thẩm quyền. Việc nhận hoặc đọc thông báo không tạo quyết định còn thiếu.
6. Nguyên nhân nằm ở phân công và bàn giao; tăng thời hạn giữ quyền dư lâu hơn mà không sửa sự chậm đó. Cần đối chiếu bối cảnh rồi cải thiện luồng cập nhật quyền thông thường, đồng thời giữ con đường khẩn hợp lệ.

</details>

## 13. Checklist nghiệm thu

- [ ] Chỉ rõ phiên bản chính sách, loại sự kiện được phép và các nhu cầu bị loại; có đầu mối đối chiếu nghĩa vụ pháp lý áp dụng.
- [ ] Tách hai nhánh quyết định; không tạo quyền khi chỉ mới gửi yêu cầu hoặc khi người không được ủy quyền tự nhận là khẩn.
- [ ] Phạm vi có mã người bệnh, lượt, nhóm dữ liệu, trạng thái kết quả và thao tác; lịch hẹn không bị dùng thay lượt khám.
- [ ] Đối chiếu phân công, danh tính người sử dụng và định danh người bệnh; hồ sơ cùng tên không tự bị gộp.
- [ ] Ghi thời điểm bắt đầu, hết hạn, kết thúc sớm và căn cứ gia hạn; yêu cầu dựa trên ngoại lệ đã kết thúc bị từ chối.
- [ ] Trạng thái quyền và rà soát tách biệt; rà soát quá hạn có người chịu trách nhiệm, không làm quyền sống lại.
- [ ] Thông báo chỉ đến người có nhiệm vụ với nội dung tối thiểu; kiểm chứng cả trường hợp thông báo chưa tới.
- [ ] Có người rà soát độc lập hoặc tuyến thay thế, kết luận có bằng chứng và việc khắc phục có chủ sở hữu/hạn xử lý.
- [ ] Nhật ký bảo toàn lý do gốc, quyết định, đối tượng và kết quả từng hành động; phân biệt bị chặn với đã xem thành công.
- [ ] Kiểm chứng bằng dữ liệu giả lập các ranh giới đặt trùng lịch, hồ sơ nghi trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả giữ phiên bản.
- [ ] Phần viện phí từng bên chịu có trạng thái dự kiến/chấp nhận, tách khỏi tiền đã thu và quyền xem; chưa chốt khi thiếu quyết định.

## 14. Dấu hiệu vận hành cần theo dõi và kết luận

Một số tín hiệu giúp cải tiến quy trình, nhưng không tự chứng minh sai phạm:

- Nhiều ngoại lệ lặp lại vì phân công lượt khám cập nhật chậm.
- Cùng một lý do chung chung xuất hiện trên nhiều sự kiện không liên quan.
- Phạm vi xin xem thường xuyên lớn hơn phạm vi cuối cùng được sử dụng.
- Nhiều sự kiện hết hạn nhưng không ghi nhận rõ thời điểm kết thúc nhiệm vụ.
- Tỷ lệ rà soát quá hạn cao hoặc việc khắc phục không có người phụ trách.

Cần đọc các tín hiệu cùng bối cảnh đơn vị, loại sự kiện và khối lượng công việc. Nếu nguyên nhân là quy trình phân công, giải pháp có thể là cải thiện bàn giao và cập nhật quyền thông thường, không phải tăng thời hạn ngoại lệ cho mọi người. Báo cáo quản trị nên tổng hợp ở mức cần thiết, không đưa danh tính hoặc nội dung sức khỏe vào bảng chia sẻ rộng.

Một đặc tả tốt trả lời được cùng lúc bốn câu: **vì sao phải truy cập, ai cho phép, giới hạn đến đâu và ai kiểm tra sau đó**. Ngoại lệ chỉ có giá trị khi đáp ứng nhu cầu khẩn trong một ranh giới được phê duyệt, kết thúc đúng lúc và để lại bằng chứng có thể đối chiếu. Nó không thay thế quyền thông thường, không xóa trách nhiệm của người sử dụng và không mở đường cho các thay đổi hồ sơ, kết quả hay viện phí ngoài quy trình riêng.

## 15. Tài liệu tham khảo

Các nguồn sau đã được đối chiếu trực tiếp. Nguồn Hoa Kỳ dùng để tham khảo thiết kế kiểm soát; không dùng thay kết luận pháp lý tại Việt Nam. Các mốc 30 phút và ngày làm việc kế tiếp là giả định của tình huống, không được suy ra từ các nguồn này.

1. [GovInfo — 45 CFR Part 164, bản CFR 2025, §164.312](https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol2/xhtml/CFR-2025-title45-vol2-part164.html)  
   Tra cứu định danh người dùng, thủ tục truy cập khẩn, kiểm soát kiểm toán và bảo vệ tính toàn vẹn của thông tin sức khỏe điện tử trong khung HIPAA của Hoa Kỳ.
2. [HHS — Audit Protocol, Updated July 2018](https://www.hhs.gov/hipaa/for-professionals/compliance-enforcement/audit/protocol/index.html)  
   Tra mục §164.312(a)(2)(ii) và §164.312(b) để xây câu hỏi kiểm tra người được phép khởi tạo, trách nhiệm khi hết khẩn và bằng chứng ghi nhận/rà soát hoạt động.
3. [HL7 — FHIR R5 AuditEvent, phiên bản 5.0.0](https://hl7.org/fhir/R5/auditevent.html)  
   Tra mô hình sự kiện kiểm toán, tác nhân, đối tượng, thời điểm, kết quả hành động và sự khác nhau giữa AuditEvent với Provenance; không coi đây là quy định phê duyệt khẩn của cơ sở.
