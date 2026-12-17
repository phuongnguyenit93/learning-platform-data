# Từ chối bảo hiểm và lưu lý do có thể giải thích

> Một quyết định từ chối có thể giải thích phải chỉ ra yêu cầu nào không được chấp nhận, dựa trên dữ kiện và quy tắc nào, do ai phê duyệt và trong phạm vi nào. Không biến một mã từ chối thành kết luận về mọi sản phẩm, mọi hợp đồng hoặc phẩm chất của một khách hàng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt từ chối nhận bảo hiểm với thiếu hồ sơ, tạm hoãn, đóng hành chính, khách hàng rút yêu cầu và từ chối giải quyết quyền lợi.
- Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và từng đối tượng hoặc quyền lợi bị ảnh hưởng.
- Thiết kế chuỗi giải thích nối dữ kiện đã xác minh, quy tắc có phiên bản, đánh giá chuyên môn và quyết định đúng thẩm quyền.
- Đặc tả danh mục lý do, giải thích nội bộ và thông báo phù hợp với từng người nhận.
- Kiểm soát hồ sơ bổ sung, yêu cầu trùng, sửa quyết định và xử lý đồng thời mà không xóa lịch sử.
- Bàn giao trạng thái phát hành, thu phí, hoàn tiền và việc còn mở mà không ghi nhận kết quả chưa xảy ra.
- Ngăn quyết định từ chối mới làm thay đổi hợp đồng cũ hoặc tính sai hạn mức khi giải quyết quyền lợi.

## 1. Phạm vi: từ chối một yêu cầu nhận bảo hiểm

Bài này dành cho BA phân tích việc từ chối **nhận một yêu cầu bảo hiểm mới hoặc một phần yêu cầu thay đổi**. Trọng tâm không phải chấm điểm rủi ro, chẩn đoán y khoa hay xây dựng danh sách khách hàng “không nên bán”.

Từ “từ chối” xuất hiện ở nhiều công đoạn. Nếu tất cả cùng được lưu vào trường `rejected = true`, người vận hành không biết nên bổ sung giấy tờ, xin duyệt lại, hoàn trả khoản đã thu hay tiếp tục giải quyết quyền lợi theo hợp đồng đang có.

Các tài liệu giới thiệu của AIA và Prudential đều trình bày từ chối như một kết quả thẩm định bên cạnh chấp thuận, chấp thuận có điều kiện và tạm hoãn. Đây chỉ là tham chiếu về loại kết quả; không dùng bài giới thiệu để dựng danh mục bệnh, nghề hoặc thời gian chờ chung. [AIA: kết quả thẩm định](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html), [Prudential: kết quả sau thẩm định](https://www.prudential.com.vn/vi/blog-nhip-song-khoe/quy-trinh-tham-dinh-bao-hiem-nhan-tho-dien-ra-nhu-the-nao/).

Toàn bộ doanh nghiệp, mã, ngưỡng, tên sản phẩm, ngày và số tiền trong ví dụ là **giả lập để học thiết kế nghiệp vụ**, không phải tiêu chuẩn nhận bảo hiểm của doanh nghiệp thực tế. Các bảng trạng thái và cổng kiểm tra là đề xuất phân tích, cần được người có thẩm quyền xác nhận trước khi triển khai.

### 1.1 Ranh giới pháp lý cần giữ

- Điều 8 khoản 4 đặt giới hạn từ chối bán bảo hiểm bắt buộc khi người mua đủ điều kiện.
- Nghĩa vụ giải thích bằng văn bản tại Điều 20 khoản 2 điểm e nói về từ chối **bồi thường, trả tiền**, không phải mọi quyết định thẩm định.
- Điều 20 khoản 2 điểm i quy định bảo mật thông tin được cung cấp.

Không suy ra quyền từ chối tùy ý hoặc một thời hạn thông báo chung. [Luật Kinh doanh bảo hiểm, VBHN 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

BA phải xác định sản phẩm tự nguyện hay bắt buộc, giao dịch mới hay hợp đồng đã có, thị trường và bộ tài liệu áp dụng. Không lấy nhánh “ngoài phạm vi nhận” của sản phẩm tự nguyện giả lập trong bài làm nút từ chối cho mọi trường hợp.

## 2. Phân loại đúng trước khi ghi lý do

### 2.1 Những kết quả dễ bị gộp nhầm

| Tình huống | Cách biểu diễn minh họa | Điều không được suy ra |
|---|---|---|
| Còn thiếu đầu vào cần thiết | `WAITING_INFORMATION` | Khách hàng đã bị từ chối |
| Có quyết định tạm hoãn kèm điều kiện xem xét lại | `POSTPONED` | Đến ngày đó tự động được chấp thuận |
| Người có quyền không chấp nhận yêu cầu cụ thể | `DECLINED` | Người này không thể mua mọi bảo hiểm |
| Quá hạn xử lý và đóng theo quy trình hành chính | `CLOSED_ADMINISTRATIVELY` | Rủi ro đã được kết luận không thể nhận |
| Bên mua chủ động rút yêu cầu | `WITHDRAWN_BY_APPLICANT` | Doanh nghiệp từ chối nhận |
| Một lần gửi là bản lặp của hồ sơ đã có | Liên kết `DUPLICATE_SUBMISSION` | Ý định mua bị bác bỏ |
| Không chấp thuận một yêu cầu chi trả | Kết quả của quy trình quyền lợi riêng | Một quyết định nhận bảo hiểm mới |

Các nhãn chỉ là ví dụ. Giá trị nằm ở nghĩa và điều kiện chuyển, không ở việc hệ thống phải dùng tên tiếng Anh.

“Chưa nhận được bảng kê tài sản” là trạng thái thiếu dữ kiện, chưa chứng minh tài sản vượt phạm vi nhận. Ngược lại, “khảo sát đúng đối tượng đã được xác minh; kết luận chuyên môn thuộc nhóm không được sản phẩm tự nguyện X nhận theo X/v4; người U3 có quyền đã duyệt” mới là chuỗi có thể dẫn tới quyết định từ chối trong quy trình được phê duyệt.

### 2.2 Từ chối toàn bộ khác từ chối một phần

Một hồ sơ có thể chứa nhiều người, địa điểm hoặc quyền lợi. Cần ghi:

1. **Đơn vị quyết định:** hồ sơ, người, địa điểm, quyền lợi hay phần tăng số tiền.
2. **Phạm vi kết luận:** phần bị từ chối, phần còn xét và phần có kết quả khác.
3. **Quy tắc kết hợp:** phần còn lại có được đề nghị phát hành độc lập không.
4. **Việc khách hàng cần xác nhận lại:** phương án, quyền lợi và phí nào thay đổi.

Ví dụ một hồ sơ có địa điểm A và B. B bị từ chối, A có kết quả chuyên môn tiêu chuẩn. Nếu chưa có phương án chỉ gồm A được bên mua xác nhận, không tự cấp hợp đồng chỉ cho A rồi coi như đã hoàn thành yêu cầu ban đầu.

Với yêu cầu tăng quyền lợi, từ chối phần tăng không tự làm giảm quyền lợi gốc. Kết quả cần gắn với dòng yêu cầu thay đổi và phiên bản của nó, không chỉ với mã khách hàng.

## 3. Đúng chủ thể, đúng tư cách, đúng đối tượng

“Khách hàng bị từ chối” thường là câu quá rộng.

| Chủ thể hoặc đối tượng | Cần làm rõ | Rủi ro khi gắn sai |
|---|---|---|
| Bên mua bảo hiểm | Ai gửi yêu cầu, giao dịch và nhận thông báo theo vai trò | Gửi dữ kiện của người khác cho người chỉ trả phí |
| Người được bảo hiểm | Rủi ro của ai hoặc quyền lợi kinh tế của ai đang xét | Dùng kết quả của người thân để từ chối nhầm |
| Người thụ hưởng | Được chỉ định cho quyền lợi nào, được tiếp cận nội dung nào | Coi chỉ định là quyền đọc toàn bộ hồ sơ |
| Đại diện/người nộp hộ | Phạm vi đại diện và thời hạn đã xác minh | Người chỉ tải tệp được quyền xem hoặc rút hồ sơ |
| Địa điểm/tài sản | Mã ổn định, quyền lợi tài sản và thời kỳ yêu cầu | Một kho bị từ chối làm lan sang cả doanh nghiệp |
| Quyền lợi bổ sung | Người, sản phẩm, số tiền và quy tắc kết hợp | Từ chối quyền lợi phụ kéo theo hủy quyền lợi chính |

Hai người trùng tên không phải một người. Hai hồ sơ cùng tài khoản thanh toán cũng chưa chắc cùng người được bảo hiểm. Hai địa điểm chung địa chỉ có thể là đơn vị rủi ro khác nhau; một tài sản có hai cách gọi lại có thể là cùng đối tượng.

Khi nhận diện chưa phân giải, đầu ra phù hợp là công việc làm rõ có căn cứ, không phải tự chọn hồ sơ đã bị từ chối trước đây. Kết quả lịch sử có thể là đầu vào tham khảo đúng quyền, nhưng không thay được việc xác định đúng yêu cầu hiện tại.

Với dữ kiện sức khỏe, BA thiết kế quan hệ, quyền và dấu vết; đánh giá chuyên môn thuộc người được giao quyền. Không chuyển một giá trị trích xuất thành chẩn đoán, cũng không gắn nhãn gian dối chỉ vì lời khai và tài liệu chưa khớp.

## 4. Chuỗi lý do có thể kiểm chứng

### 4.1 Sáu lớp phải nối được với nhau

| Lớp | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Yêu cầu | Đang xét phần nào, phiên bản nào? | APP-106/v3, địa điểm B, TS-X |
| Dữ kiện | Điều gì đã xác minh? | SUR-B/v2 đúng LOC-B |
| Đánh giá chuyên môn | Ai diễn giải dữ kiện và trong phạm vi gì? | TECH-B/02 xác định nhóm K9 |
| Quy tắc | Quy định có phiên bản nào được áp dụng? | UW-TSX/v4/R14 không nhận K9 trong TS-X |
| Quyết định | Ai có quyền chốt? | UW-03 theo AUTH-TS/v2 |
| Giải thích/chuyển giao | Người nhận cần biết gì, việc gì tiếp? | B bị từ chối; phương án A cần xác nhận; đối soát tiền còn mở |

**Dữ kiện không phải quy tắc. Quy tắc không phải quyết định. Gợi ý không phải phê duyệt.**

Nếu hệ thống đưa ra đề xuất “decline”, phải biết đó là gợi ý hay quyết định tự động được giao quyền. Điểm số hoặc tên mô hình không thay được lý do có thể kiểm tra. Người duyệt cần biết đầu vào và quy tắc đã dùng, không chỉ bấm xác nhận một nhãn.

### 4.2 Bằng chứng trái chiều và dữ kiện chưa đủ

Một bộ hồ sơ có thể chứa:

- Bằng chứng ủng hộ lý do dự kiến.
- Thông tin mâu thuẫn chưa được phân giải.
- Tài liệu đúng người nhưng sai địa điểm, thời kỳ hoặc quyền lợi.
- Bản sửa chính thức thay bản trước.
- Tệp gửi lặp, không phải nguồn độc lập thứ hai.
- Dữ kiện đã hết giá trị sử dụng cho lần xét hiện tại.

Không ghi “đã xét hồ sơ” khi còn tài liệu trọng yếu chưa được kiểm tra mà quy trình coi là cổng chặn.

Ví dụ SUR-B/v1 gán K9, nhưng SUR-B/v2 đính chính rằng báo cáo trước nhận diện sai địa điểm. Cần đánh giá tác động bản sửa, không giữ K9 chỉ để bảo toàn dự thảo. Ngược lại, email phản đối không có căn cứ mới không tự xóa quyết định đã duyệt: nó mở việc giải thích hoặc xem xét lại có người nhận.

### 4.3 Lý do chính, lý do phụ và lý do không dùng

- **Chính:** căn cứ đủ và đã duyệt cho kết quả.
- **Phụ đã xác nhận:** hỗ trợ giải thích, không mở rộng phạm vi kết luận.
- **Điểm chưa phân giải:** không viết như sự thật đã chứng minh.
- **Lý do bị loại:** từng được cân nhắc nhưng không dùng, có lịch sử trong phạm vi truy cập phù hợp.

Nếu điều kiện sản phẩm đã đủ để từ chối một đề nghị, điều đó không cho phép thêm câu “khả năng gian lận cao” từ chỉ báo chưa xác minh. Lý do phụ sai vẫn gây hậu quả dù lý do chính đúng.

## 5. Danh mục lý do có phiên bản

### 5.1 Không dùng một ô văn bản cho mọi thứ

| Thành phần gợi ý | Mục đích |
|---|---|
| `reasonCode` | Mã căn cứ nghiệp vụ |
| `reasonCatalogVersion` | Nghĩa của mã khi dùng |
| `decisionScope` | Người/địa điểm/quyền lợi/phần tăng bị ảnh hưởng |
| `ruleRef` và phiên bản | Dòng quy tắc áp dụng |
| `verifiedFactRefs` | Khẳng định và bằng chứng đã kiểm tra |
| `assessmentRef` | Đánh giá chuyên môn làm cầu nối |
| `internalNarrative` | Lập luận nội bộ đủ căn cứ, không suy đoán |
| `customerExplanationVersion` | Nội dung được duyệt cho đúng người nhận |
| `reviewRoute` | Điểm tiếp nhận thắc mắc hoặc dữ kiện mới nếu áp dụng |
| `notApplicableTo` | Phần không chịu tác động cần làm rõ |

Danh mục có thể chia nhóm theo phạm vi sản phẩm, điều kiện tham gia, kết quả chuyên môn hoặc căn cứ khác đã được chấp thuận. Đây là cách tổ chức, không phải mặc định mọi nhóm đều được dùng để từ chối.

“Thiếu thông tin”, “gửi trùng”, “lỗi hệ thống”, “vượt quyền” có thể là mã chặn bước hay xử lý công việc. Không trộn chúng với kết luận từ chối rủi ro.

### 5.2 Ba loại thay đổi

1. **Sửa diễn đạt:** giữ nghĩa; thông báo cũ vẫn tái hiện được.
2. **Sửa nghĩa mã:** tạo phiên bản mới; báo cáo cũ không tự đổi nghĩa.
3. **Sửa quyết định của hồ sơ:** có hành động đính chính/thay thế đúng quyền, không sửa thầm ghi chú.

Mã D-SCOPE từng nghĩa là “đối tượng ngoài phạm vi sản phẩm” không thể đổi thành “khách hàng không trung thực”. Hai ý nghĩa không được cộng chung trong thống kê chỉ vì cùng chuỗi mã.

### 5.3 Văn bản tự do có khung

Lập luận bổ sung cần thể hiện:

- Kết luận về đúng yêu cầu, đối tượng.
- Dữ kiện đã xác minh, không sao chép cả hồ sơ nhạy cảm.
- Quy tắc và đánh giá được dùng.
- Phần chưa quyết định hoặc không chịu tác động.
- Hành động tiếp theo có thật.

Một ô bắt buộc đủ 200 ký tự vẫn có thể chỉ lặp “theo quy định công ty”. Nghiệm thu phải kiểm tra nội dung cần có, không chỉ chiều dài.

## 6. Trạng thái và cổng chốt

### 6.1 Tách bốn trục

| Trục | Trạng thái minh họa |
|---|---|
| Quyết định | Dự thảo, cần bổ sung, chờ duyệt, đã từ chối, được thay thế |
| Thông báo | Chưa soạn, chờ duyệt, được phép gửi, đã gửi, giao theo kênh, lỗi, chưa rõ |
| Khoản tiền | Cần đối soát, xác định số hoàn, chờ duyệt, đã gửi lệnh, đã xác nhận hoàn |
| Xem xét lại | Chưa có, đã tiếp nhận, cần thông tin, đang xét, đã có kết quả |

“Đã đóng hồ sơ” không chứng minh cả bốn trục hoàn tất. Quyết định có thể đã duyệt nhưng chưa gửi; thông báo đã giao nhưng tiền còn chờ; yêu cầu xem lại đang mở mà lịch sử quyết định trước vẫn phải giữ.

### 6.2 Điều kiện trước chốt trong mô hình

1. Đúng hồ sơ, phiên bản và đơn vị quyết định.
2. Đầu vào trọng yếu đã kiểm tra.
3. Mâu thuẫn chặn quyết định đã được xử lý có kết luận.
4. Mã lý do được phép dùng cho sản phẩm, thị trường, loại giao dịch.
5. Quy tắc, chuyên môn và kết quả liên kết được.
6. Người duyệt có quyền đối với phạm vi đang xét.
7. Không có bản sửa đến trước chốt mà chưa đánh giá.
8. Cổng phát hành phù hợp với kết quả, đúng phần ảnh hưởng.
9. Công việc còn mở có chủ sở hữu.
10. Ghi nhận quyết định thành công được xác minh trước khi công bố.

Một quy trình có thể cho phép xử lý vài việc phụ sau quyết định, nhưng phải chỉ rõ việc đó không phải cổng chặn. Không dùng câu “bổ sung sau” để vượt mọi kiểm tra.

### 6.3 Luồng nghiệp vụ

```mermaid
flowchart TD
    A["Khóa phạm vi và phiên bản yêu cầu"] --> B["Kiểm tra chủ thể và căn cứ"]
    B --> C{"Dữ kiện đủ và hợp lệ?"}
    C -- "Chưa" --> D["Làm rõ hoặc bổ sung đúng mục"]
    D --> B
    C -- "Có" --> E["Lập đề xuất và chuỗi lý do"]
    E --> F{"Đúng quyền và quy tắc?"}
    F -- "Chưa" --> G["Chuyển đúng quyền hoặc dừng chốt"]
    G --> E
    F -- "Có" --> H["Kiểm tra nền dữ liệu tại lúc ghi"]
    H --> I{"Nền vẫn đúng?"}
    I -- "Không" --> B
    I -- "Có" --> J["Ghi quyết định và chặn đúng phạm vi phát hành"]
    J --> K["Thông báo đã duyệt và bàn giao việc còn mở"]
    K --> L["Theo dõi giao nhận, tiền và xem xét lại"]
```

Bổ sung không có nghĩa cung cấp thêm là được nhận. Chuyển cấp không phải từ chối. Sơ đồ mô tả điều kiện nghiệp vụ, không bắt dự án dùng một công nghệ khóa cụ thể.

## 7. Thông báo: rõ nội dung, đúng người nhận

### 7.1 Hai lớp giải thích

Nội bộ cần đủ chuỗi kiểm chứng: dữ kiện, quy tắc, đánh giá, phạm vi và người chốt. Thông báo không chỉ có mã D14, nhưng cũng không tự đính kèm toàn bộ dữ liệu của các chủ thể khác.

Thông báo trong mô hình cần:

- Mã và phiên bản yêu cầu được trả lời.
- Kết quả, phần bị từ chối.
- Lý do rõ ở mức người nhận được phép biết.
- Điều không được suy ra khi có nguy cơ nhầm cụ thể.
- Kênh giải thích/nộp đính chính theo quy trình áp dụng.
- Trạng thái đúng của tiền và việc còn chờ.
- Mã, ngày, đơn vị chịu trách nhiệm.

Không viết “từ chối vĩnh viễn” khi chỉ xét sản phẩm/phương án hiện tại. Không viết “không còn được bảo hiểm” khi không có căn cứ thay đổi hợp đồng. Không hứa “nộp lại sau ba tháng sẽ được nhận” khi không có quyết định tương ứng.

### 7.2 Email trên hồ sơ chưa đủ để gửi

Trước gửi cần biết vai trò, điểm liên hệ đã xác minh, phạm vi đại diện, dữ kiện của người khác và quyền của người vận hành kênh.

Bên mua là doanh nghiệp, người được bảo hiểm là nhân viên: quyền nhận thông báo giao dịch không tự trả lời quyền xem kết quả y khoa chi tiết. Ma trận cần theo **loại nội dung**, không chỉ tên vai trò.

Trong bài, ma trận người nhận là cấu hình cần được chủ quy trình và bộ phận phụ trách dữ liệu phê duyệt. Không suy ra quyền chỉ từ quan hệ gia đình, lao động hoặc việc trả phí.

### 7.3 Gửi, giao và phản hồi khác nhau

Lưu riêng nội dung đã duyệt, người cho phép, người nhận, kênh, mã gửi, phản hồi kênh, bằng chứng giao và phản hồi khách hàng.

Mã tác vụ không chứng minh đã giao. Mở thông báo không phải đồng ý với lý do. Không cần khách hàng “đồng ý bị từ chối” mới lưu kết quả đã duyệt; phản đối phải được tiếp nhận riêng.

Gửi lỗi hoặc mất phản hồi cần đối soát mã gửi trước thử lại. Không tạo quyết định mới chỉ để gửi lại thông báo. Nếu nội dung thay đổi, phân biệt gửi lại với đính chính.

## 8. Ví dụ hoàn chỉnh: từ chối một địa điểm, không từ chối mọi quan hệ bảo hiểm

### 8.1 Dữ kiện và quy tắc giả lập

Doanh nghiệp Minh Hải nộp APP-106/v3 ngày 05/05/2027 cho sản phẩm **tài sản tự nguyện TS-X**, kỳ đề nghị 01/06/2027–31/05/2028.

| Thành phần | Dữ kiện đã cho |
|---|---|
| Bên mua | Công ty Minh Hải, ORG-MH |
| Người được bảo hiểm | Công ty An Lộc, ORG-AL, có quyền lợi tài sản đã khai và xác minh |
| Người thụ hưởng đề nghị | Ngân hàng B theo chỉ định; không được cấp quyền xem khảo sát từ chỉ định này |
| Địa điểm A | LOC-A, đề nghị 18 tỷ đồng |
| Địa điểm B | LOC-B, đề nghị 12 tỷ đồng |
| Phương án | Hai địa điểm, tổng đề nghị 30 tỷ; báo giá Q106/v3 phí 60 triệu |
| Khoản đã thu | RC106-01, 60 triệu, chờ phân bổ cuối; không tự giả định có bảo hiểm tạm thời |
| Khảo sát B | SUR-B/v2 ngày 06/05, đúng LOC-B; thay v1, đã được xác minh |
| Chuyên môn B | TECH-B/02 xác định nhóm K9 trong danh mục TS-X giả lập; không còn mâu thuẫn chặn |
| Quy tắc | UW-TSX/v4/R14: không nhận nhóm K9 trong TS-X; UW-03 phải duyệt kết quả cho B |
| Kết quả A | TECH-A/01 đủ căn cứ tiêu chuẩn về chuyên môn, còn chờ phương án/cổng phát hành |
| Quy tắc tách | PKG-TSX/v2 cho phép đề nghị riêng A, phải lập và xác nhận lại, không tự phát hành |
| Hợp đồng cũ | POL-OLD/01 của ORG-AL có lịch sử riêng; giao dịch này không giao quyền sửa/hủy |
| Quyền xử lý | AUTH-TS/v2: UW-03 duyệt từ chối B; CS-02 gửi nội dung đã duyệt; FIN-01 đối soát |

K9 chỉ là nhãn giả lập, không phải danh sách ngành nghề ngoài đời. Không suy rằng doanh nghiệp có hoạt động tương tự đều bị từ chối.

Ngày 07/05, UW-03 đã kiểm tra APP-106/v3, SUR-B/v2, TECH-B/02, UW-TSX/v4, quyền còn hiệu lực và tập tài liệu MAN106/r5. Không có tài liệu trọng yếu mới chưa xử lý tại lúc chốt.

### 8.2 Chuỗi lý do đã điền

| Mắt xích | Kết quả cụ thể |
|---|---|
| Yêu cầu xét | LOC-B, 12 tỷ, trong APP-106/v3 của TS-X |
| Dữ kiện | SUR-B/v2 đúng đối tượng, thay v1; không dùng v1 làm căn cứ hiện hành |
| Chuyên môn | TECH-B/02 xác định K9, có người kết luận/phạm vi |
| Quy tắc | UW-TSX/v4/R14 không nhận K9 trong TS-X |
| Lý do chính | D-PRODUCT-SCOPE/v2: đối tượng đề nghị ngoài phạm vi nhận của sản phẩm |
| Quyết định | DEC106/01, UW-03 duyệt từ chối LOC-B ngày 07/05 |
| Không kết luận | Không nói về mọi sản phẩm, không gắn gian lận, không thay hợp đồng cũ |
| Phần A | Có kết quả chuyên môn; chưa có xác nhận phương án riêng, chưa phát hành |
| Thông báo | NOTICE106/01, mẫu NT-TS/v3, đúng bên mua và kênh đã xác minh |
| Tiền | FIN-01 đối soát 60 triệu; chưa có lệnh hoặc xác nhận hoàn lúc chốt |

Số tiền đề nghị lịch sử vẫn là **18 + 12 = 30 tỷ đồng**.

Sau từ chối B, không sửa APP-106/v3 thành 18 tỷ như thể khách hàng chỉ từng đề nghị A. Phương án mới có thể là 18 tỷ nhưng phải có phiên bản và xác nhận riêng.

Không lấy `60 × 12/30 = 24 triệu` làm số hoàn chắc chắn. Đề không cho công thức phân bổ phí theo số tiền bảo hiểm; địa điểm, điều kiện và phương án có thể ảnh hưởng phí. Đúng là giao đối soát có căn cứ, không tự tính từ tỷ lệ tiện dùng.

### 8.3 Bản bàn giao hoàn chỉnh

Bản ghi giả lập **HANDOFF-106/01** được chốt ngày 07/05:

| Nội dung | Giá trị đã xác định |
|---|---|
| Gói quyết định | DEC106/01 cho LOC-B, MAN106/r5 và bộ căn cứ mục 8.2 |
| Người chốt | UW-03; AUTH-TS/v2 kiểm tra tại lúc ghi |
| Phát hành | Chặn LOC-B; không cấp phương án 30 tỷ; chưa cấp riêng A |
| Tư vấn | AD-01 nhận TASK-A106 để hỏi bên mua về phương án riêng A; đã có ACK-A106 |
| Thông báo | CS-02 nhận NOTICE106/01; SEND106/01 đã có xác nhận giao của kênh cho liên hệ bên mua được duyệt |
| Tài chính | FIN-01 nhận REC106/01, có ACK-F106; đối soát đang mở |
| Tiền | Đã thu 60 triệu; chưa xác định số hoàn, chưa lệnh hoàn, chưa được ghi đã hoàn |
| Hợp đồng cũ | Không thay POL-OLD/01 từ giao dịch này |
| Việc còn mở | TASK-A106 và REC106/01 có người nhận; chuyển trách nhiệm không phải hoàn tất việc |
| Xem lại | Chưa có yêu cầu mới tại lúc bàn giao; nếu có phải liên kết DEC106/01 |

Các ACK và xác nhận giao là **dữ kiện case**, không suy từ nút bấm. Ảnh chụp kiểm tra giả lập `SNAP-106/r5` liên kết APP-106/v3, MAN106/r5, SUR-B/v2, TECH-B/02, UW-TSX/v4/R14, D-PRODUCT-SCOPE/v2 và AUTH-TS/v2; kiểm tra gửi NOTICE106/01 còn đối chiếu NT-TS/v3, người nhận và phạm vi nội dung đã duyệt. Ngay lúc ghi, bộ căn cứ và quyền duyệt của UW-03 vẫn phù hợp; quyết định và cổng phát hành đã được ghi thành công, không chỉ đánh dấu nhiệm vụ đã chạy. Quyền gửi của CS-02 được kiểm tra riêng khi gửi; việc ghi quyết định không tự cấp quyền truyền dữ liệu. Nếu nền hoặc quyền thay đổi trước hành động tương ứng, bảng trên không tự trở thành kết quả hợp lệ.

### 8.4 Thông báo minh họa

> Kết quả cho APP-106/v3: doanh nghiệp không chấp nhận địa điểm B theo phương án TS-X đang đề nghị. Kết quả dựa trên thông tin khảo sát đã xác minh của B và phạm vi nhận áp dụng cho sản phẩm.
>
> Quyết định này không phải kết luận về POL-OLD/01, cũng không tạo bảo hiểm riêng cho A. Nếu muốn tiếp tục chỉ với A, cần nhận và xác nhận phương án mới. Khoản 60 triệu đang được tài chính đối soát; chưa có số hoặc kết quả hoàn được xác nhận.
>
> Để được giải thích thêm hoặc cung cấp dữ kiện đính chính, dùng kênh đã nêu trong NOTICE106/01 và dẫn mã APP-106/v3.

Đây là mẫu học tập, không phải văn bản pháp lý dùng ngay. Nội bộ vẫn giữ SUR-B/v2 → TECH-B/02 → R14 → DEC106/01. Nếu có yêu cầu giải thích bổ sung hợp lệ, bộ phận được giao cần xử lý phù hợp; “bảo mật” không thay cho mọi câu trả lời.

### 8.5 Ba quyết định thiết kế

**Gắn từ chối vào B và phiên bản yêu cầu, không gắn vào ORG-AL.** Tránh lan sang A, hợp đồng cũ hoặc sản phẩm khác. Đổi lại giao diện phải biểu diễn nhiều kết quả; trạng thái tổng có thể yêu cầu sửa phương án nhưng không che kết luận từng phần.

**Tách giải thích nội bộ và thông báo đã duyệt.** Đủ căn cứ kiểm tra mà không công bố mọi dữ kiện cho mọi người. Đổi lại phải quản lý phiên bản hai lớp và kiểm tra không mâu thuẫn; không đổi nghĩa “ngoài phạm vi TS-X” thành “không trung thực”.

**Tách quyết định khỏi hoàn tiền và phương án mới.** Tránh ghi tiền hoặc sự đồng ý chưa xảy ra. Đổi lại một tác vụ hoàn thành không đóng được cả hồ sơ; phải theo dõi chủ sở hữu phần còn mở.

### 8.6 Ngoại lệ độc lập

| Biến thể | Xử lý |
|---|---|
| SUR-B/v3 đính chính đến trước ghi, chưa xét | Chặn chốt từ r5, đánh giá tác động; không khẳng định K9 vẫn đúng |
| Chỉ có dự thảo khảo sát, TECH-B chưa được xác nhận | Chờ đánh giá, chưa có từ chối chính thức |
| Địa chỉ nhận thuộc người thụ hưởng không được duyệt | Không gửi gói khảo sát/thông báo vượt quyền; xác định lại |
| Timeout gửi, chưa rõ đã giao | Đối soát SEND106/01, không tạo DEC106/02 chỉ để gửi lại |
| Ghi quyết định đã được xác minh thất bại trước khi có bản ghi chính thức | Không công bố từ chối đã duyệt hoặc gửi NOTICE106/01 dựa trên dự thảo; sửa lỗi, kiểm tra lại nền/quyền rồi ghi lại. Nếu chỉ mất phản hồi, đối soát mã thao tác trước, không mặc định là thất bại |
| Tư vấn muốn đóng khi FIN chưa đối soát | REC106/01 vẫn mở; không tự hoàn 24 triệu |
| Khách hàng nộp bằng chứng mới đúng B sau quyết định | Mở xem xét lại liên kết, không xóa DEC106/01 hoặc tự chấp thuận |
| Sau đó phương án riêng A được xác nhận | Xét phiên bản mới và căn cứ còn phù hợp, không viết lại APP-106/v3 |

Không cộng các biến thể vào case gốc. SUR-B/v3 ở biến thể chưa phải tài liệu đã có trong bàn giao r5.

### 8.7 Tiêu chí Given–When–Then

| Mã | Given | When | Then |
|---|---|---|---|
| AC01 | APP-106/v3 có A/B, DEC106/01 chỉ cho B | Xem kết quả | A không mang nhãn từ chối; B nêu quyết định/lý do |
| AC02 | v2 thay v1 và đã xác minh | Mở chuỗi lý do | Dẫn v2 và TECH-B/02, không dùng v1 là hiện hành |
| AC03 | Quyền UW-03 hết trước chốt | Ghi quyết định | Không ghi chính thức; chuyển đúng quyền, giữ lý do chặn |
| AC04 | v3 đến trước chốt, chưa xét | Ghi từ r5 | Chặn và đánh giá nền mới, không công bố đã xét v3 |
| AC05 | B từ chối, A mới có kết quả chuyên môn | Cấp riêng A | Chặn tới khi đủ phương án, xác nhận và cổng phát hành |
| AC06 | 60 triệu chưa đối soát | Xem tiền | Chờ đối soát, không hiển thị hoàn 24 triệu/đã hoàn |
| AC07 | Mất phản hồi gửi thông báo | Thử lại | Đối soát cùng giao dịch, không nhân quyết định hoặc tự xác nhận giao |
| AC08 | POL-OLD/01 ngoài giao dịch | Lưu DEC106/01 | Không đổi phiên bản/quyền lợi/trạng thái/sổ hạn mức cũ |
| AC09 | Có yêu cầu xem lại liên kết | Nhận dữ kiện mới | Giữ DEC106/01, mở công việc và phạm vi xem lại |
| AC10 | Ghi quyết định từ SNAP-106/r5 được xác minh chưa thành công; chưa có quyết định chính thức | Chuẩn bị công bố/gửi kết quả | Chặn công bố từ dự thảo, không tạo bằng chứng đã từ chối hoặc đã giao; khi ghi lại kiểm tra nền và quyền hiện hành |


## 9. Bổ sung, gửi trùng và thay quyết định

### 9.1 Không coi mỗi tệp mới là một hồ sơ mới

Liên kết ít nhất bốn mã:

- Hồ sơ nghiệp vụ và phiên bản đề nghị.
- Yêu cầu bổ sung hoặc vấn đề đang được làm rõ.
- Tài liệu và phiên bản tài liệu.
- Lần tiếp nhận để theo dõi gửi lại/lỗi kênh.

Cùng PDF gửi qua ứng dụng và email không tạo hai ý kiến chuyên môn. Một báo cáo đính chính chính thức có thể là bản mới có tác động dù tên tệp không đổi.

Giữ riêng các trạng thái “đã nhận”, “đã đối chiếu đúng yêu cầu”, “đã xác minh phù hợp” và “đã được người có quyền đánh giá tác động”. Không nhảy từ nhận tệp sang hủy quyết định từ chối.

### 9.2 Ba câu hỏi với thông tin đến muộn

1. Nội dung nói về thời điểm và đối tượng nào?
2. Là dữ kiện mới phát sinh, sửa sai dữ kiện cũ hay bản gửi lặp?
3. Quyết định nào cần xem lại, ai được kết luận?

Nếu bằng chứng sửa sai dữ kiện từng dùng, cần truy vết lý do, thông báo và công việc bị tác động. Không chỉ sửa trường nguồn rồi để lại thông báo cũ không còn phù hợp.

Nếu nội dung phản ánh thay đổi sau quyết định, không viết như thể hiện trạng đó đã có lúc xét trước. Lưu riêng ngày sự việc, ngày phát hành tài liệu, ngày nhận và ngày đánh giá.

### 9.3 Đính chính, thu hồi và thay thế

Trong mô hình bài học:

| Hành động | Ý nghĩa |
|---|---|
| Đính chính hành chính | Sửa trình bày không đổi kết quả/đối tượng, có dấu vết |
| Thu hồi quyết định dùng sai căn cứ | Hành động đúng quyền, chỉ rõ quyết định và hậu quả cần khắc phục |
| Quyết định mới sau xem lại | Bộ căn cứ, ngày và liên kết thay thế riêng |
| Gửi lại thông báo | Có thể không thay quyết định |
| Sửa phương án theo yêu cầu khách hàng | Phạm vi xét mới, không mặc định kết quả cũ còn phù hợp |

Dự án có thể dùng thuật ngữ khác. Nhưng nếu “hủy” vừa là xóa dự thảo vừa là thu hồi kết luận đã gửi, kiểm thử khó bảo vệ lịch sử.

Một quyết định mới cần chỉ ra nó thay thế toàn bộ hay một phần kết quả cũ. Khi chỉ đổi kết quả một địa điểm, không làm mất các đánh giá độc lập còn giá trị cho địa điểm khác. Nếu thông báo trước cần đính chính, phải có công việc cụ thể, không chỉ đổi trạng thái nội bộ.

## 10. Từ chối mới không viết lại quyền lợi đã có

### 10.1 Ngày quyết định khác ngày sự kiện

Một yêu cầu bổ sung quyền lợi bị từ chối ngày 15/08 không tự phủ định quyền lợi gốc cho sự kiện ngày 10/08. Khi xử lý quyền lợi, xác định:

- Hợp đồng và đối tượng đúng.
- Phiên bản có hiệu lực tại ngày sự kiện theo điều kiện áp dụng.
- Quyền lợi, loại trừ, khấu trừ, giới hạn và các khoản đã dùng đúng phạm vi.
- Quyết định mới chỉ từ chối phần nào; có văn bản thay đổi hợp đồng hay không.

Đừng dùng “khách hàng có cờ từ chối” làm điều kiện trả 0 đồng. Nếu có vấn đề với hợp đồng đã giao kết, đó là luồng đánh giá riêng có căn cứ/thẩm quyền, không phải tác dụng ngầm của nút từ chối bán mới.

### 10.2 Ví dụ độc lập về hạn mức dùng chung

Sản phẩm giả lập HM-X có các quy tắc và dữ kiện:

- Hạn mức năm quyền lợi R là 200 triệu đồng.
- Khấu trừ mỗi sự kiện 2 triệu; trừ khỏi chi phí hợp lệ trước khi so với phần còn.
- Đã trả 80 triệu cho các sự kiện khác trong cùng kỳ/hạn mức.
- C1 có chi phí hợp lệ 50 triệu.
- C1-BS bổ sung cho chính C1, không phải sự kiện mới, không thay chi phí.
- C2 là sự kiện khác, chi phí hợp lệ 100 triệu.
- Yêu cầu tăng hạn mức lên 300 triệu nộp sau cả hai sự kiện và bị từ chối; không có văn bản thay đổi quyền lợi có hiệu lực cho chúng.
- Quy tắc giả lập xét phân bổ C1 rồi C2; khoản giữ và trả cho cùng hồ sơ không trừ hai lần.

Phần còn đầu lúc xét: `200 − 80 = 120 triệu`.

| Bước | Phép tính | Kết quả nếu các kiểm tra khác đạt |
|---|---|---|
| C1 sau khấu trừ | 50 − 2 | 48 triệu |
| Sau phân bổ C1 | 120 − 48 | Còn 72 triệu |
| C2 sau khấu trừ | 100 − 2 | 98 triệu trước giới hạn |
| Phân bổ C2 | min(98, 72) | 72 triệu |
| Tổng đã dùng sau hai hồ sơ | 80 + 48 + 72 | 200 triệu |

C1-BS không cộng thêm 48 triệu chỉ vì là lần tiếp nhận mới. Từ chối tăng lên 300 không làm hạn mức gốc thành 0, cũng không làm nó thành 300.

Nếu C1 đang **giữ** 48 thay vì đã trả, sổ cần phân biệt giữ 48 và đã trả 80. Khi trả C1, chuyển đúng khoản phân bổ sang trạng thái đã trả; không giữ nguyên 48 rồi cộng thêm 48 vào đã trả để trừ hai lần.

Đây không phải thứ tự ưu tiên hay công thức chung cho mọi sản phẩm. Phải xác nhận kỳ, sự kiện, cộng gộp, giữ chỗ, khấu trừ và thứ tự xử lý thực tế. Nếu hai người cùng xét C1 và C2, việc chốt phải đọc và kiểm tra cùng nền hạn mức; không để cả hai dùng số dư 120 như thể không có phân bổ của bên kia.

### 10.3 Đừng nhầm tổng mức thẩm định với số còn chi trả

Một phép cộng trách nhiệm để xét thẩm quyền có thể lấy số tiền đề nghị trên nhiều hợp đồng. Sổ hạn mức chi trả lại cần đúng quyền lợi, kỳ, sự kiện và phân bổ đã dùng.

Vì vậy, “bị từ chối vì tổng mức đề nghị vượt phạm vi” không tự làm số còn chi trả của mọi hợp đồng giảm tương ứng. BA phải giữ riêng loại số, nguồn, đơn vị và mục đích tính. Không dùng chung một trường “remaining limit” cho năng lực nhận rủi ro và hạn mức quyền lợi đã cam kết.

## 11. Báo cáo và giám sát không quy chụp

### 11.1 Đếm đúng đơn vị

| Câu hỏi | Hai cách đếm khác nhau |
|---|---|
| Hồ sơ hay quyền lợi? | Một hồ sơ ba quyền lợi có thể chỉ một phần bị từ chối |
| Lần nhận hay ý định yêu cầu? | Gửi lại ba lần không phải ba quyết định |
| Ngày duyệt hay ngày gửi? | Cuối tháng duyệt, đầu tháng sau thông báo |
| Có tính đóng vì thiếu thông tin không? | Trộn vào làm sai nghĩa chất lượng thẩm định |
| Quyết định thay thế tính thế nào? | Dòng sự kiện và kết quả hiện hành cần quy tắc riêng |
| Nghĩa mã ở phiên bản nào? | Chuỗi mã giống nhau chưa chắc cùng ý nghĩa |

Báo cáo cần định nghĩa tử số, mẫu số, mốc chốt và khả năng tái hiện từ cùng tập dữ liệu.

Ví dụ hệ thống nhận 12 lần gửi của 8 ý định hồ sơ, có 2 hồ sơ từ chối toàn bộ và 1 hồ sơ chỉ một quyền lợi từ chối. Không thể lấy 3/12 rồi gọi đó là “tỷ lệ khách hàng bị từ chối” mà không giải thích đơn vị. Số liệu không đủ để biết có bao nhiêu khách hàng duy nhất hoặc bao nhiêu quyền lợi được đề nghị.

### 11.2 Chỉ báo kiểm soát

Có thể theo dõi thời gian từ đề xuất tới duyệt, quyết định thiếu liên kết căn cứ, thông báo lỗi chưa xử lý, khoản tiền chờ đối soát hoặc quyết định thay do dùng sai đối tượng. Đây là kiểm soát quy trình, không phải bảng xếp hạng khách hàng “nguy hiểm”.

So sánh tỷ lệ theo sản phẩm/kênh cần xét tập hồ sơ, phạm vi nhận và độ đầy đủ đầu vào. Không kết luận một nhóm người không đáng tin chỉ vì tỷ lệ khác nhau.

Kết quả lịch sử cần được dùng đúng quyền và mục đích. Một quyết định cũ không mặc định đủ làm căn cứ cho lần yêu cầu mới; sản phẩm, thời điểm, dữ kiện và quy tắc có thể khác.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa có thể kiểm thử |
|---|---|---|
| Cờ từ chối trên toàn khách hàng | Lan sang người/sản phẩm/hợp đồng khác | Gắn kết quả đúng phạm vi/phiên bản yêu cầu |
| Thiếu tài liệu chọn mã rủi ro cao | Sai bản chất quyết định | Tách chờ thông tin, tạm hoãn, từ chối |
| Chỉ ghi “theo quy định công ty” | Không tái hiện căn cứ | Nối dữ kiện, quy tắc, chuyên môn, người duyệt |
| Luôn lấy bản mới nhất bất kể lúc xét | Không tái hiện quyết định cũ | Lưu ảnh chụp và quan hệ thay thế |
| Gửi dữ kiện y khoa cho người trả phí | Lộ nội dung ngoài quyền | Kiểm tra người nhận theo loại nội dung |
| Gắn gian lận từ khác biệt chưa giải | Quy chụp, sai quyết định sau | Giữ vấn đề cần làm rõ; kết luận phải đúng quyền |
| Từ chối quyền lợi phụ hủy cả hồ sơ | Sai quy tắc kết hợp | Lưu kết quả từng phần và phương án cần xác nhận |
| Duyệt sau khi nền đã đổi | Quyết định không còn căn cứ | Kiểm tra phiên bản/tập nguồn/quyền tại chốt |
| Gửi lại tạo quyết định mới | Trùng công việc, sai thống kê | Tách quyết định, nội dung và lần gửi |
| Ghi đã hoàn khi mới chuyển tài chính | Thông tin tiền không đúng | Tách đối soát, duyệt, lệnh, xác nhận |
| Áp từ chối mới cho sự kiện cũ | Tính quyền lợi sai | Dùng hợp đồng hiệu lực tại ngày sự kiện |
| Cộng hồ sơ bổ sung như hồ sơ mới | Giữ/dùng hạn mức trùng | Phân giải sự kiện, hồ sơ gốc, lần nhận |
| Đổi nghĩa mã không có phiên bản | Viết lại lịch sử/báo cáo | Quản lý nghĩa và phiên bản đã dùng |
| Có ACK điều phối thì đóng mọi việc | Bỏ sót tài chính/thông báo | Phân biệt nhận trách nhiệm và hoàn tất công việc |

## 13. Bài thực hành

Năm bài sau **độc lập**, không cộng dữ kiện giữa chúng hoặc với APP-106. Mọi quy tắc, số tiền và vai trò đều giả lập.

### Bài 1. Phân loại sáu hồ sơ

- H1 thiếu chứng từ cần thiết, chưa có đánh giá cuối.
- H2 có quyết định đúng quyền tạm hoãn và nêu điều kiện đề nghị xem lại.
- H3 là lần gửi lặp đúng nội dung/mã giao dịch của H1.
- H4 có phê duyệt không nhận B theo sản phẩm tài sản tự nguyện T, đủ căn cứ và đúng quyền.
- H5 có yêu cầu rút hồ sơ từ bên mua đã xác minh tư cách.
- H6 là đề nghị trả tiền cho sự kiện thuộc hợp đồng đã có, bộ phận quyền lợi đang xét.

**Đầu ra:** gán loại xử lý cho từng hồ sơ; chỉ ra đâu có quyết định từ chối nhận; viết một điều không được suy ra từ H2 và H4.

### Bài 2. Khôi phục chuỗi giải thích

P2/v2 đề nghị quyền lợi M cho INS-2; chưa phát hành hợp đồng, sản phẩm tự nguyện.

- UW-M/v3/R7 chỉ cho dùng kết luận đã được chuyên viên có quyền xác nhận để đề xuất kết quả.
- EV-A/v1 thuộc INS-20, đã xác minh khác người.
- EV-B/v2 thuộc INS-2, đúng bản nhưng đang chờ chuyên viên đánh giá.
- Hệ thống gợi ý từ chối D-M/v1 dựa trên EV-A/v1.
- Nhân viên nhập liệu không có quyền phê duyệt.
- Không có căn cứ đã xác nhận nào khác.

**Đầu ra:** có thể chốt không; lập bảng chuỗi hiện có và phần còn thiếu; viết hai Given–When–Then ngăn chốt sai. Không tự chẩn đoán hoặc đoán kết quả EV-B/v2.

### Bài 3. Từ chối một phần và tiền còn mở

P3/v1 của BUY-3, người được bảo hiểm INS-3, gồm M và R. BEN-3 là người thụ hưởng đề nghị, không được phân quyền xem dữ kiện thẩm định.

- M có kết quả chuyên môn tiêu chuẩn.
- R có quyết định từ chối DR-3/01 đã duyệt.
- Có thể đề nghị riêng M nhưng phải báo phí/xác nhận mới.
- Báo giá ban đầu 20 triệu; 20 triệu đã thu, chưa có công thức hoặc kết quả phân bổ hoàn.
- Liên hệ BUY-3 đã xác minh cho thông báo; tư vấn viên muốn gửi toàn bộ hồ sơ tới BEN-3 cho tiện.
- Chưa có phương án riêng M, chưa có xác nhận bên mua.

**Đầu ra:** kết quả từng phần, điều kiện phát hành, nội dung cho BUY-3, xử lý đề nghị gửi BEN-3 và bàn giao ít nhất ba việc có vai trò chịu trách nhiệm. Không tự tính tiền hoàn hoặc tạo biên nhận.

### Bài 4. Giữ hạn mức khi phần tăng bị từ chối

Hợp đồng của INS-4 có R, hạn mức năm 180 triệu, khấu trừ mỗi sự kiện 5 triệu; trừ khấu trừ khỏi chi phí hợp lệ trước giới hạn.

- Đã trả 40 triệu cho các sự kiện khác.
- C41 có chi phí hợp lệ 65 triệu, đang giữ 60 triệu, chưa trả.
- C41-BS bổ sung cùng sự kiện, không thay chi phí.
- C42 là sự kiện khác, chi phí hợp lệ 100 triệu, xét sau C41 theo quy tắc sản phẩm.
- Tăng hạn mức lên 250 triệu bị từ chối sau cả hai sự kiện; không có thay đổi hợp đồng hiệu lực cho chúng.
- Không có khoản giữ khác.

**Đầu ra:** tính phần còn và mức tối đa cho C42 nếu điều kiện khác đạt; trình bày sổ khi C41 chuyển giữ sang đã trả; chỉ ra hai cách tính sai do bổ sung hoặc từ chối phần tăng.

### Bài 5. Thiết kế cổng chốt và mất phản hồi

P5/v4 của BUY-5, người được bảo hiểm INS-5, có X và Y. Y là đơn vị dự kiến từ chối; X chưa có quyết định phát hành.

- MAN5/r8 chứa khảo sát Y/v2 và KY/02 đã xác minh, đúng Y.
- UW5/v6/R9 không nhận nhóm Y trong sản phẩm đang đề nghị, không kết luận về sản phẩm khác.
- U5 có AUTH5/v2 còn hiệu lực lúc kiểm tra.
- Dự thảo D5/draft1, lý do D-SCOPE/v3, dẫn đúng bộ căn cứ.
- NT5/v2 chỉ được gửi tới liên hệ BUY-5 đã xác minh, không đính báo cáo chuyên môn.
- Muốn phát hành riêng X cần phương án/xác nhận mới.
- Không có khoản tiền cần xử lý; chưa có bằng chứng gửi/nhận thông báo.

Bốn nhánh độc lập:

1. Nền/quyền không đổi; ghi quyết định thành công, chưa gửi thông báo.
2. Khảo sát Y/v3 đến trước chốt, chưa đánh giá tác động.
3. Nền vẫn đúng; thao tác ghi mất phản hồi, chưa biết thành công hay chưa, chỉ có OP5-1 chưa được đối soát.
4. Chưa thực hiện thao tác ghi; AUTH5/v2 của U5 bị thu hồi sau lần kiểm tra nhưng trước chốt, không có người thay thế được giao quyền. Các dữ kiện nghiệp vụ không đổi.

**Đầu ra:** bảng bốn dòng; bàn giao nhánh 1 chỉ từ dữ kiện, tách việc xong/còn chờ; bốn GWT về nền đổi, gửi sai người, thử lại và quyền bị thu hồi. Không đoán kết luận v3, không tự tạo ACK hoặc khoản hoàn.

## 14. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Bài 1: phân loại và giới hạn suy luận</summary>

| Hồ sơ | Đường xử lý |
|---|---|
| H1 | Chờ thông tin, chưa kết luận từ chối |
| H2 | Tạm hoãn, điều kiện xem lại không cam kết nhận |
| H3 | Lần gửi trùng liên kết H1, không tạo ý định/quyết định mới |
| H4 | Từ chối nhận B trong sản phẩm T đã xét |
| H5 | Bên mua rút yêu cầu, không phải doanh nghiệp từ chối |
| H6 | Quy trình quyền lợi riêng |

Chỉ H4 có quyết định từ chối nhận. H2 không có nghĩa hết thời gian là được nhận. H4 không có nghĩa mọi địa điểm, hợp đồng hoặc sản phẩm của khách hàng bị từ chối.

</details>

<details>
<summary>Bài 2: chưa đủ điều kiện chốt</summary>

Không chốt: EV-A/v1 khác người; EV-B/v2 chưa có kết luận; gợi ý không thay chuyên môn, nhân viên hiện tại không có quyền duyệt.

| Mắt xích | Hiện trạng |
|---|---|
| Phạm vi | P2/v2, M, INS-2 đã rõ |
| Nguồn A | Không phù hợp chủ thể, không dùng làm dữ kiện INS-2 |
| Nguồn B | Đúng chủ thể, chờ đánh giá |
| Chuyên môn | Chưa có |
| Quy tắc | R7 chưa được đáp ứng |
| Người chốt | Cần chuyển đúng quyền sau khi đủ căn cứ |

Hai GWT:

1. Given EV-A/v1 thuộc INS-20, When lập lý do cho INS-2, Then chặn dùng A làm dữ kiện của INS-2, nêu lỗi chủ thể, không gắn từ chối.
2. Given EV-B/v2 chưa đánh giá và người thao tác không có quyền, When chốt DECLINED, Then không tạo quyết định chính thức, giữ việc chuyên môn và chuyển quyền phù hợp.

Không thay bằng dự đoán B sẽ được nhận hay từ chối.

</details>

<details>
<summary>Bài 3: tách kết quả, người nhận và tiền</summary>

- M mới có kết quả chuyên môn, chưa phát hành.
- R bị từ chối theo DR-3/01, không lan sang M.
- Cần phương án riêng M, báo phí, xác nhận và cổng phát hành.
- BUY-3 nhận kết quả R, tình trạng M, tiền đang đối soát; không nói đã có hợp đồng M hoặc hứa số hoàn.
- Không gửi hồ sơ cho BEN-3 từ chỉ định thụ hưởng. Chặn ngoài quyền, xác minh căn cứ nếu có yêu cầu hợp lệ.

| Việc | Vai trò cần chịu trách nhiệm | Hiện trạng đúng |
|---|---|---|
| Thông báo đã duyệt tới BUY-3 | Bộ phận truyền thông được giao | Chờ thực hiện, chưa có bằng chứng gửi |
| Lập phương án riêng M nếu bên mua muốn | Tư vấn/khai thác có quyền | Chưa lập, chưa xác nhận |
| Đối soát 20 triệu | Tài chính | Chưa xác định phân bổ/hoàn |
| Lưu DR-3/01 và chặn R | Quyết định/vận hành theo phân công | Chỉ ghi việc thực sự đã xác minh |

Đề chưa cho mã nhân viên hoặc ACK. Ghi vai trò cần được phân công và chờ tiếp nhận, không tự đặt người rồi tuyên bố đã bàn giao thành công.

</details>

<details>
<summary>Bài 4: giữ và trả không trừ hai lần</summary>

Hạn mức vẫn 180 triệu.

- C41: 65 − 5 = 60 triệu, đúng khoản giữ.
- Còn cho C42 tại ảnh chụp: 180 − 40 − 60 = **80 triệu**.
- C42 sau khấu trừ: 100 − 5 = 95 triệu.
- Tối đa C42: min(95, 80) = **80 triệu**, nếu kiểm tra khác đạt.

Trước trả C41: đã trả 40, giữ C41 60, phần chưa phân bổ 80.

Khi trả C41 thành công và giải phóng khoản giữ tương ứng: đã trả tổng 100, giữ C41 0, phần chưa phân bổ vẫn 80, nếu không có biến động khác. Không giữ 60 đồng thời cộng nó vào đã trả để trừ lần hai.

C41-BS không tạo khoản giữ 60 thứ hai. Từ chối tăng không xóa 180 gốc hoặc nâng lên 250. Nếu coi hai lần tiếp nhận C41 là hai hồ sơ độc lập, hệ thống sẽ giữ/dùng trùng.

</details>

<details>
<summary>Bài 5: bảng quyết định, bàn giao và GWT</summary>

| Nhánh | Chốt | Thông báo và việc tiếp |
|---|---|---|
| 1 | Có thể ghi từ chối Y theo đúng căn cứ/quyền đã cho | Chưa gửi; X chưa phát hành; tạo việc gửi và lựa chọn phương án mới |
| 2 | Chặn từ r8, đánh giá v3 | Không công bố đã xét v3 bằng dữ kiện cũ |
| 3 | Ghi chưa rõ, đối soát OP5-1 trước | Không gửi từ giả định hoặc nhân quyết định |
| 4 | Không để U5 ghi chính thức khi quyền không còn hiệu lực | Chuyển đúng thẩm quyền; không tự đổi thành chấp thuận hoặc từ chối chính thức, không tự thu hồi một quyết định khác đã có |

Bàn giao nhánh 1:

- Y của P5/v4 bị từ chối theo kết quả ghi thành công. Liên kết D5/draft1 với mã quyết định chính thức thực sự trả về; đề không cho mã nên không bịa mã đã tồn tại.
- Bộ căn cứ MAN5/r8, khảo sát Y/v2, KY/02, UW5/v6/R9, D-SCOPE/v3 và U5/AUTH5/v2.
- Không áp sản phẩm khác; X chưa có phương án/xác nhận nên không phát hành riêng.
- NT5/v2 dành cho BUY-5 đã xác minh; chưa gửi, chưa giao.
- Việc gửi thuộc vai trò được phân công gửi; việc hỏi phương án X thuộc tư vấn. Chưa có dữ kiện nhận trách nhiệm thì ghi chờ phân công/tiếp nhận, không tạo ACK.
- Đề không có tiền cần xử lý, không tạo hoàn tiền.

GWT mẫu:

1. Given Y/v3 đến trước chốt chưa xét, When U5 ghi từ r8, Then chặn và đánh giá tác động, không coi kết quả cũ đã xét v3.
2. Given NT5/v2 chỉ cho BUY-5, không đính báo cáo, When chọn người khác hoặc thêm báo cáo, Then chặn thao tác vượt phạm vi tới khi có căn cứ/phê duyệt phù hợp.
3. Given OP5-1 mất phản hồi, When thử lại, Then đối soát thao tác cũ: đã ghi thì dùng kết quả đó, xác minh chưa ghi thì làm lại theo điều kiện hiện hành, còn chưa rõ thì tiếp tục đối soát; không nhân quyết định hoặc tự nhận thành công.
4. Given AUTH5/v2 bị thu hồi sau kiểm tra và chưa ghi quyết định, When U5 chốt từ chối Y, Then chặn ghi chính thức, lưu lý do thiếu quyền và chuyển công việc tới thẩm quyền cần được phân công; dữ kiện không đổi không làm quyền cũ sống lại.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao không nhận tài liệu chưa phải lý do đầy đủ để ghi từ chối rủi ro?
2. Chuỗi giải thích khác mã lý do ở đâu?
3. Từ chối B có cho sửa số tiền lịch sử từ 30 xuống 18 tỷ không?
4. Vì sao không gửi cả hồ sơ cho người thụ hưởng đề nghị?
5. Phản đối có tự xóa quyết định đã duyệt không?
6. Gửi lệnh hoàn có nghĩa đã hoàn không?
7. Từ chối tăng hạn mức tác động thế nào tới quyền lợi gốc cho sự kiện trước đó?
8. Mất phản hồi ghi khác ghi thất bại đã xác minh thế nào?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Đó là trạng thái thiếu đầu vào; cần phân biệt chờ thông tin, đóng hành chính và kết luận chuyên môn đúng quyền.
2. Chuỗi nối yêu cầu/đối tượng/phiên bản với dữ kiện, đánh giá, quy tắc, người chốt và phạm vi. Mã riêng không chứng minh các mắt xích.
3. Không. Phiên bản cũ giữ đúng điều từng được đề nghị; phương án riêng A cần phiên bản/xác nhận mới.
4. Chỉ định không tự chứng minh quyền xem toàn bộ dữ liệu; kiểm tra người nhận và loại nội dung.
5. Không. Tạo việc giải thích/xem lại liên kết; kết luận thay thế cần quyền và lịch sử.
6. Không. Tách đối soát, duyệt, lệnh và xác nhận, kể cả lỗi hoặc lệnh bị trả lại.
7. Không tự xóa/thay quyền lợi gốc; dùng hợp đồng hiệu lực tại ngày sự kiện và đúng sổ hạn mức.
8. Mất phản hồi còn khả năng đã ghi, nên đối soát mã cũ trước thử lại. Thất bại đã xác minh cũng cần kiểm tra điều kiện hiện hành khi làm lại; im lặng không chứng minh thất bại.

</details>

## 16. Checklist nghiệm thu đặc tả

- [ ] Tách từ chối nhận, tạm hoãn, chờ bổ sung, đóng hành chính, rút và quyền lợi.
- [ ] Biết sản phẩm tự nguyện/bắt buộc và loại giao dịch trước chọn nhánh.
- [ ] Kết quả đúng bên, người, đối tượng, quyền lợi, phiên bản.
- [ ] Có kết quả từng phần và quy tắc kết hợp, không lan mọi hợp đồng.
- [ ] Dữ kiện, chuyên môn, quy tắc và quyết định tách riêng nhưng truy vết được.
- [ ] Mâu thuẫn, bản sửa, dữ kiện chưa xác minh có đường xử lý.
- [ ] Mã lý do, nghĩa và mẫu diễn đạt có phiên bản.
- [ ] Lý do chính/phụ và điểm chưa kết luận không bị trộn.
- [ ] Kiểm tra quyền người duyệt đúng phạm vi tại lúc ghi.
- [ ] Kiểm tra nền, bản sửa mới và kết quả ghi trước công bố.
- [ ] Người nhận/nội dung theo căn cứ tiếp cận.
- [ ] Phân biệt tạo, gửi, giao, phản hồi.
- [ ] Lỗi/mất phản hồi/thử lại không nhân quyết định hoặc thông báo sai.
- [ ] Khoản thu, phân bổ, hoàn và xác nhận hoàn có trạng thái riêng.
- [ ] Việc còn mở có chủ sở hữu, tiếp nhận ghi đúng thực tế.
- [ ] Xem lại/thay thế không xóa lịch sử.
- [ ] Không thay ngầm hợp đồng cũ; dùng bản hiệu lực tại ngày sự kiện.
- [ ] Bổ sung, gửi trùng, giữ/trả không dùng hạn mức hai lần.
- [ ] Báo cáo nêu đơn vị đếm, mốc chốt, cách xử lý bản thay thế.

Một hồ sơ từ chối tốt vẫn để người khác hiểu: đã quyết định gì, chưa quyết định gì và ai chịu trách nhiệm cho phần tiếp theo.

## 17. Tài liệu tham khảo và cách sử dụng

1. **Văn phòng Quốc hội, VBHN 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm.** Đối chiếu Điều 8 khoản 4 và Điều 20. [Hồ sơ Chính phủ](https://vanban.chinhphu.vn/?classid=0&docid=217203&pageid=27160), [PDF chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).
2. **AIA Việt Nam, “Thẩm định bảo hiểm (Underwriting) là gì? Quy trình thẩm định bảo hiểm như thế nào?”** Tham khảo nhóm kết quả, không biến mô tả tổng quát thành quy tắc tự động. [Bài trên AIA](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html).
3. **Prudential Việt Nam, “Thẩm định bảo hiểm (Underwriting) là gì? 6 điều bạn nên biết”.** Tham khảo mục kết quả sau thẩm định. [Bài trên Prudential](https://www.prudential.com.vn/vi/blog-nhip-song-khoe/quy-trinh-tham-dinh-bao-hiem-nhan-tho-dien-ra-nhu-the-nao/).

Nguồn được mở đối chiếu khi soạn. Trạng thái, danh mục lý do, chuỗi bằng chứng và mọi tình huống minh họa là thiết kế giả lập, không phải quy định của các nguồn trên. Trước áp dụng, kiểm tra văn bản hiện hành, sản phẩm, thị trường và quy trình được phê duyệt.

