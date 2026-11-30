# Thu thập từ bên thứ ba

Một trường đối tác gửi cho nền tảng học trực tuyến tệp CSV chứa danh sách học viên: họ tên, email, số điện thoại, ngày sinh, điểm kỳ trước và ghi chú tư vấn. Trường chỉ muốn đăng ký học viên vào khóa bồi dưỡng, nhưng đội sản phẩm đề xuất nhập toàn bộ tệp vào CRM để gửi quảng cáo khóa mới. Nhóm kỹ thuật cho rằng “đối tác đã chuyển dữ liệu nên có thể sử dụng”. **Đây là một suy luận nguy hiểm:** quyền được *nhận* một tập dữ liệu, quyền được *lưu* nó và quyền được *sử dụng* cho từng mục đích không tự phát sinh chỉ vì một bên khác có sẵn bản sao.

Bài thuộc chương **Thu thập dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là **thu thập dữ liệu cá nhân từ bên thứ ba** (*third-party data collection / indirect collection*): xác định nguồn, phân biệt vai trò, kiểm tra điều kiện pháp lý, mục đích, sự đồng ý khi áp dụng, thông báo minh bạch, chất lượng dữ liệu, kiểm soát kỹ thuật, nhà cung cấp, quyền của chủ thể và vòng đời lưu giữ–xóa. Những nguyên tắc này kết nối với *Privacy by Design*, giảm thu thập, quản trị chia sẻ, lawful basis, xử lý yêu cầu quyền và đánh giá tác động quyền riêng tư.

> **Nguyên tắc:** “Bên cung cấp nói rằng dữ liệu hợp lệ” **không đủ để kết luận bên nhận được phép xử lý**. Hãy trả lời và lưu bằng chứng cho năm câu hỏi: **Dữ liệu của ai? Từ nguồn nào và qua chuỗi nào? Bên nào có trách nhiệm? Dùng cho mục đích cụ thể nào theo điều kiện pháp lý nào? Chủ thể có thể được thông tin và thực hiện quyền ra sao?**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt thu thập trực tiếp từ chủ thể, thu thập từ bên thứ ba, chuyển dữ liệu giữa các bên kiểm soát và thuê bên xử lý thu thập theo chỉ dẫn.
2. Nhận diện các nguồn dữ liệu gián tiếp: trường học, đối tác tuyển sinh, nhà cung cấp dịch vụ, API tích hợp, dữ liệu công khai, dữ liệu mua từ broker, dữ liệu suy luận và hồ sơ chuyển giao.
3. Xác định **nguồn gốc (*provenance*)**, chuỗi chuyển giao, vai trò từng bên, mục đích ban đầu và mục đích tiếp nhận.
4. Phân tích điều kiện thu thập theo Luật Bảo vệ dữ liệu cá nhân Việt Nam và đối chiếu GDPR, đặc biệt nghĩa vụ thông tin khi không thu trực tiếp.
5. Kiểm tra một tuyên bố “đã có consent”: phạm vi, mục đích, bên nhận, thời điểm, tính xác minh, thay đổi/rút đồng ý và giới hạn.
6. Thiết kế **data intake gate** kiểm tra pháp lý–nghiệp vụ–kỹ thuật trước khi cho dữ liệu đi vào hệ thống chính.
7. Thực hiện giảm thu thập, phân loại dữ liệu, xác minh độ chính xác, xử lý bản ghi trùng và ngăn ghép nhầm người.
8. Xây hợp đồng chia sẻ/tiếp nhận, tiêu chí vendor due diligence, dữ liệu kiểm toán và lịch xử lý ngoại lệ.
9. Thiết kế API, schema, staging/quarantine có giới hạn, idempotency, lineage, retention, kiểm soát quyền và đồng bộ trạng thái consent.
10. Kiểm thử trường hợp file hợp lệ về cú pháp nhưng sai mục đích, sai chủ thể, thiếu chứng cứ, nhà cung cấp không đáng tin hoặc nguồn công khai bị hiểu nhầm.

## 2. Thu thập từ bên thứ ba là gì?

**Thu thập trực tiếp**: tổ chức nhận dữ liệu do chính chủ thể cung cấp qua form, cuộc gọi, bài nộp hoặc tương tác trong sản phẩm. **Thu thập từ bên thứ ba**: tổ chức nhận dữ liệu liên quan một cá nhân từ một chủ thể khác, chẳng hạn trường đối tác, đơn vị tổ chức thi, nhà tuyển dụng, đối tác thanh toán, nhà cung cấp dữ liệu hoặc một hệ thống khác đã xử lý dữ liệu trước đó.

Ví dụ điển hình:

- Trường A gửi danh sách học viên để nền tảng B tạo tài khoản khóa học.
- Đơn vị khảo thí gửi kết quả đã xác minh để B xét điều kiện cấp chứng chỉ.
- Doanh nghiệp tài trợ gửi thông tin người được hỗ trợ học phí.
- Đối tác tuyển dụng gửi dữ liệu ứng viên để mời tham gia chương trình.
- Nhà cung cấp CRM chuyển lịch sử liên hệ sau khi tổ chức di chuyển hệ thống.
- B nhập thông tin từ trang hồ sơ công khai của một giảng viên.
- Một AI service trả về nhãn dự đoán gắn với ID học viên từ dữ liệu đã nhận.

**Thu thập không chỉ là “tải một tệp xuống”.** Gọi API, nhận webhook, subscribe topic, đồng bộ danh bạ, sao chép từ SaaS hoặc nhập dữ liệu vào warehouse đều có thể là hoạt động xử lý. Cùng một file có thể chứa thông tin do nhiều chủ thể khác nhau tạo ra.

### 2.1. Phân biệt chiều dữ liệu

| Chiều xử lý | Ví dụ | Câu hỏi trọng tâm |
| --- | --- | --- |
| Người học → Nền tảng | Người học điền email | Minh bạch và điều kiện thu trực tiếp |
| Trường đối tác → Nền tảng | Trường gửi danh sách học viên | Hai bên có quyền chia sẻ/nhận và dùng cho mục đích nào? |
| Nền tảng → Email processor | Nền tảng gửi danh sách nhận email dịch vụ | Chỉ dẫn xử lý, phạm vi, bảo mật, lưu giữ |
| Processor → Nền tảng | Processor gửi dữ liệu theo hợp đồng | Có thực hiện đúng chỉ dẫn và phạm vi không? |
| Nền tảng → Controller khác | Nền tảng chia sẻ điểm cho đơn vị tuyển dụng | Bên nhận có trách nhiệm độc lập gì? |
| Bên thứ ba → AI/warehouse của nền tảng | Kết quả khảo thí được dùng suy luận | Phát sinh mục đích, dữ liệu dẫn xuất và rủi ro nào? |

Bài này tập trung vào **chiều nhận dữ liệu**, nhưng phải kiểm tra cả **quyền chuyển của bên gửi** và **quyền xử lý tiếp theo của bên nhận**.

## 3. Tại sao dữ liệu từ nguồn khác dễ tạo rủi ro?

Khi chủ thể tự cung cấp dữ liệu trên một form minh bạch, nền tảng có cơ hội giải thích trước khi thu. Với dữ liệu gián tiếp, bên nhận có thể:

- Không biết dữ liệu được thu ban đầu bằng cách nào;
- Không rõ cá nhân đã được thông báo về những bên nhận nào;
- Không biết sự đồng ý hoặc điều kiện xử lý hiện còn hiệu lực không;
- Được cấp nhiều trường hơn nhu cầu của mục đích;
- Gặp bản ghi sai, cũ, trùng hoặc gắn nhầm người;
- Nhận dữ liệu của trẻ em, dữ liệu nhạy cảm hoặc người không thuộc chương trình;
- Không có kênh để người dùng truy cập, sửa, hạn chế hoặc yêu cầu xóa;
- Tự ý mở rộng mục đích từ tuyển sinh sang quảng cáo/phân loại;
- Dễ sao chép dữ liệu qua file, log, backup, nhiều consumer trước khi phê duyệt.

**Nguồn bên thứ ba làm tăng khoảng cách giữa người có dữ liệu và người dùng dữ liệu.** Để giảm khoảng cách đó, phải thiết kế **provenance, trách nhiệm giải trình và thông tin đến chủ thể** ngay từ đầu.

## 4. Phân loại nguồn thu thập trước khi thiết kế tích hợp

| Nguồn | Ví dụ ở nền tảng học tập | Rủi ro cần phân tích |
| --- | --- | --- |
| Tổ chức giáo dục | Danh sách lớp, kết quả thi | Phạm vi nhiệm vụ, độ chính xác, dữ liệu trẻ |
| Nhà tuyển dụng/đơn vị tài trợ | Danh sách nhân viên được cấp học bổng | Mục đích, quan hệ quyền lực, phạm vi chia sẻ |
| Đối tác tuyển sinh | Danh sách người quan tâm khóa | Chứng cứ về cách thu và mục đích tiếp thị |
| Nhà cung cấp dịch vụ | Contact/ticket export từ CRM cũ | Vai trò processor, hợp đồng và quyền của chủ thể |
| Đơn vị khảo thí/chứng chỉ | Kết quả, mã chứng thực | Nguồn có thẩm quyền, lịch sử và sửa kết quả |
| Data broker | Bộ hồ sơ thương mại | Khó xác minh lawful provenance/consent, nguy cơ phóng đại phạm vi |
| Nguồn công khai | Website trường, hồ sơ giảng viên | Công khai không đồng nghĩa được dùng mọi mục đích |
| Dữ liệu hệ sinh thái | API đối tác, webhook, event | ID, mục đích, người nhận và bản sao |
| Dữ liệu dẫn xuất | Điểm dự đoán do bên ngoài tính | Có thể có sai lệch, thiếu giải thích, tác động đáng kể |
| Chính cá nhân qua trung gian | Form đăng ký được bên trung gian vận hành | Vai trò, notice và cách chứng minh điều kiện thu |

Một nguồn có độ tin cậy cao về **chất lượng** (ví dụ điểm thi do đơn vị khảo thí chính thức cấp) chưa chắc chứng minh **quyền sử dụng** cho mọi mục đích.

## 5. Chủ thể, bên kiểm soát, bên xử lý và bên thứ ba

Trước khi nhận dữ liệu, phải mô tả **vai trò thực** của các bên; tên gọi trong hợp đồng không đủ nếu hoạt động thực tế khác.

| Vai trò trong bối cảnh | Ví dụ | Trách nhiệm cần làm rõ |
| --- | --- | --- |
| Chủ thể dữ liệu | Học viên hoặc giảng viên | Được biết/quyền phù hợp theo luật áp dụng |
| Bên kiểm soát dữ liệu | Trường quyết định mục đích quản lý lớp | Quyết định cơ sở, mục đích, phạm vi cung cấp |
| Bên kiểm soát và xử lý | Nền tảng vừa quyết định mục đích, vừa trực tiếp xử lý | Kiểm soát điều kiện, hoạt động, quyền và rủi ro |
| Bên xử lý theo chỉ dẫn | SaaS nhập danh sách thay trường | Phạm vi chỉ dẫn, hỗ trợ quyền và bảo mật |
| Bên kiểm soát độc lập | Đối tác dùng dữ liệu cho mục đích riêng | Cần căn cứ/điều kiện và trách nhiệm độc lập |
| Nhiều bên cùng quyết định | Hai đơn vị cùng xác định mục đích/chương trình | Xác định quan hệ phối hợp, thông tin và trách nhiệm theo luật |

### 5.1. Hai tình huống có giao diện giống nhau nhưng nghĩa vụ khác nhau

**Tình huống A — nền tảng là processor:** Trường chọn học viên, khóa, mục đích; nền tảng chỉ xử lý theo chỉ dẫn đã thỏa thuận. Nếu nền tảng tự dùng danh sách để quảng cáo khóa riêng, nó có thể vượt khỏi vai trò đó.

**Tình huống B — nền tảng là controller cho mục đích riêng:** Nền tảng chủ động chọn cách dùng danh sách để phát triển sản phẩm; cần đánh giá điều kiện và nghĩa vụ đối với mục đích ấy độc lập. Không thể dựa đơn thuần vào hợp đồng “cung cấp dịch vụ cho trường” để hợp thức hóa mục đích mới.

**Không tự gán nhãn tất cả bên ngoài là processor.** Cần xem ai quyết định mục đích và phương tiện thiết yếu, ai được phép xử lý tiếp và ai trả lời chủ thể.

## 6. Dòng dữ liệu: từ nguồn đến nơi sử dụng

```mermaid
flowchart LR
    S["Trường / Đối tác / Vendor"] --> G["Intake Gateway"]
    G --> E{"Provenance + Legal + Purpose Gate"}
    E -->|"Không đạt"| R["Từ chối / xử lý theo quy trình phù hợp"]
    E -->|"Cần kiểm chứng thêm"| Q["Vùng cách ly được phép, TTL và quyền hạn hẹp"]
    E -->|"Đạt"| V["Schema + Quality + Identity Review"]
    Q --> E
    V --> C[("Canonical Record / Source Registry")]
    C --> L["Learning Operations"]
    C --> W["Warehouse theo mục đích đã duyệt"]
    C --> N["Notification Processor nếu cần"]
    C --> D["Rights / Retention Orchestrator"]
    D --> L
    D --> W
    D --> N
```

**Cổng kiểm tra phải xuất hiện trước khi dữ liệu được phát tán.** Chỉ đưa tệp vào “quarantine” cũng là xử lý và lưu trữ dữ liệu; vùng đó **không tự tạo quyền pháp lý** để nhận một tệp không có cơ sở. Nếu không được phép nhận, cần từ chối ở điểm trước tiếp nhận hoặc xử lý hoàn trả/xóa phù hợp theo quy trình.

### 6.1. Những điểm cần ghi trong sơ đồ

- Nguồn gốc và chủ sở hữu ban đầu;
- Tổ chức chuyển dữ liệu và phương thức xác thực;
- Mục đích ban đầu, mục đích tiếp nhận;
- Bản ghi chứa trường gì, dữ liệu nhạy cảm hoặc trẻ em không;
- Các lần biến đổi, ghép, gán ID, tạo dữ liệu dẫn xuất;
- Kho dữ liệu, region, bản sao, retention và backup;
- Processor, subprocessor và controller độc lập có liên quan;
- Những hành động quyền có thể thực hiện ở từng đích.

## 7. Việt Nam: quy định trọng tâm khi thu thập gián tiếp

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, có hiệu lực từ **01/01/2026**, là một căn cứ quan trọng để rà soát hoạt động nhận dữ liệu từ đối tác tại Việt Nam.

- **Điều 9** quy định về sự đồng ý của chủ thể: phải tự nguyện, biết rõ thông tin theo luật, được thể hiện rõ ràng, cụ thể, kiểm chứng được và **theo từng mục đích**; im lặng hoặc không phản hồi **không được coi là đồng ý**.
- **Khoản 1 Điều 11** quy định dữ liệu cá nhân được thu thập phải có sự đồng ý của chủ thể **trước khi thu thập, trừ trường hợp pháp luật có quy định khác**.
- **Khoản 3 Điều 11** liên quan việc cơ quan/tổ chức/cá nhân không thuộc nhóm cơ quan có thẩm quyền ở khoản 2 được phân tích, tổng hợp dữ liệu cá nhân từ nguồn dữ liệu **được phép xử lý theo pháp luật**.
- **Điều 15** quy định các trường hợp cung cấp dữ liệu cá nhân, trong đó việc bên kiểm soát hoặc bên kiểm soát và xử lý cung cấp cho tổ chức/cá nhân khác có điều kiện về sự đồng ý của chủ thể, **trừ trường hợp pháp luật quy định khác**.
- **Điều 19** quy định những trường hợp xử lý dữ liệu cá nhân không cần sự đồng ý theo điều kiện pháp luật; không được tự mở rộng ngoại lệ chỉ vì có hợp đồng với bên cung cấp.
- Các quyền của chủ thể, nghĩa vụ bảo vệ và trường hợp chuyên biệt cần đối chiếu thêm khi hoạt động thực tế phát sinh.

**Nghị định 356/2025/NĐ-CP**, có hiệu lực cùng ngày, hướng dẫn một số điều và biện pháp thi hành Luật. Việc thu thập từ bên thứ ba cũng có thể liên quan quy định về consent, hồ sơ đánh giá tác động, xử lý/chia sẻ/chuyển dữ liệu, quyền chủ thể và bảo vệ dữ liệu nhạy cảm tùy tình huống.

### 7.1. Điều gì không được suy từ luật?

- **Không** có quy tắc “mọi tập dữ liệu từ đối tác đều hợp lệ khi hai bên ký hợp đồng”.
- **Không** dùng một checkbox đồng ý mơ hồ từ nguồn để suy ra đồng ý mọi mục đích ở bên nhận.
- **Không** mặc định mọi hoạt động luôn cần consent nếu pháp luật có ngoại lệ áp dụng; ngoại lệ phải được xác định và chứng minh đúng điều kiện.
- **Không** đồng nhất cơ chế pháp lý của Việt Nam với sáu căn cứ tại GDPR.
- **Không** biến việc đã được nhận danh sách thành căn cứ để bán, quảng cáo hoặc chuyển tiếp tùy ý.

Khi nguồn nói “đã được pháp chế duyệt”, bên nhận cần **bằng chứng kiểm tra được theo scope và hoạt động**, không chỉ một email khẳng định chung.

## 8. GDPR: khi dữ liệu không được thu trực tiếp từ chủ thể

Trong **GDPR** của Liên minh châu Âu:

- **Điều 5**: nguyên tắc hợp pháp, công bằng, minh bạch, giới hạn mục đích, tối thiểu hóa, chính xác, lưu giữ giới hạn, bảo mật và trách nhiệm giải trình.
- **Điều 6**: xử lý phải có một căn cứ pháp lý phù hợp; điều kiện và tính cần thiết được đánh giá theo từng mục đích.
- **Điều 9**: với các nhóm dữ liệu đặc biệt, cần thêm điều kiện riêng nếu áp dụng.
- **Điều 14**: khi dữ liệu cá nhân **không được lấy từ chính chủ thể**, controller phải cung cấp thông tin tương ứng, gồm danh tính, mục đích/căn cứ, loại dữ liệu, bên nhận, quyền và **nguồn dữ liệu**, trừ những ngoại lệ được quy định.
- **Điều 26, 28**: nghĩa vụ liên quan đến các controller cùng quyết định hoặc processor theo trường hợp.
- **Điều 30, 35**: hồ sơ hoạt động xử lý và DPIA theo điều kiện áp dụng.
- **Chương V**: quy tắc chuyển dữ liệu cá nhân ra ngoài EEA trong trường hợp thuộc phạm vi GDPR.

### 8.1. Mốc cung cấp thông tin theo Điều 14(3)

Khi Điều 14 áp dụng, thông tin phải được cung cấp trong thời gian hợp lý sau khi nhận dữ liệu, **chậm nhất một tháng**, xét hoàn cảnh cụ thể; nếu dùng dữ liệu để liên lạc với chủ thể thì **chậm nhất lúc liên lạc đầu tiên**, hoặc nếu dự kiến tiết lộ cho người nhận khác thì **chậm nhất khi tiết lộ đầu tiên**, theo các tình huống quy định.

Điều 14(5) có các ngoại lệ **giới hạn** như người đó đã có thông tin hoặc các điều kiện đặc thù do luật quy định. Không tự mặc định “có dữ liệu trong danh sách đối tác” hoặc “dữ liệu công khai” là được miễn thông báo. Cần xem nội dung, mốc, bằng chứng và ngoại lệ thực sự áp dụng.

### 8.2. Không tự chuyển lawful basis theo đường truyền dữ liệu

Ví dụ trường có căn cứ phục vụ tuyển sinh chưa chứng minh nền tảng B có thể dùng hồ sơ học viên để tiếp thị cho một doanh nghiệp C. Mỗi bên quyết định mục đích riêng phải **đánh giá căn cứ tương ứng** và tính minh bạch; còn processor cần tuân thủ chỉ dẫn/phạm vi. Trong GDPR, có thể có những hoạt động không dựa trên consent, nhưng **“legitimate interests” cũng không phải ngoại lệ mặc định cho mọi hoạt động mua danh sách**.

## 9. Năm phép kiểm tra trước khi tiếp nhận

| Phép kiểm | Câu hỏi cần trả lời | Khi chưa đủ thông tin |
| --- | --- | --- |
| **Nguồn gốc** | Ai thu ban đầu, từ đâu, vào lúc nào, qua trung gian nào? | Không chấp nhận tuyên bố “nguồn sạch” không thể kiểm chứng |
| **Vai trò** | Bên chuyển và bên nhận là controller, processor hay quan hệ khác? | Review hợp đồng và thực tế quyết định mục đích |
| **Điều kiện pháp lý** | Hoạt động thu/cho/nhận và xử lý tiếp dựa trên điều kiện nào? | Dừng phạm vi chưa đủ điều kiện, chuyển đánh giá |
| **Mục đích/giảm dữ liệu** | Trường nào cần và cho hoạt động nào? | Loại trường thừa, tách mục đích, từ chối nếu không phù hợp |
| **Quyền/vòng đời** | Chủ thể được thông tin, sửa, phản đối, rút, xóa, tra nguồn thế nào? | Bổ sung cơ chế trước khi vận hành, theo luật áp dụng |

**Quy tắc vận hành:** Một kiểm tra “đã ký DPA” không thể thay thế bốn kiểm tra còn lại. Những quyết định không chắc phải có owner, mốc và kết luận trước khi cho dữ liệu vào luồng xử lý không được đánh giá.

## 10. Phân biệt mục đích thu ban đầu và mục đích sau khi nhận

Một tập dữ liệu không mang theo giấy phép sử dụng vô hạn.

| Mục đích ở nguồn | Mục đích bên nhận đề xuất | Đánh giá |
| --- | --- | --- |
| Tạo tài khoản khóa học tài trợ | Ghi danh chính khóa đó | Kiểm tra vai trò, dữ liệu cần, điều kiện tiếp nhận |
| Quản lý thi kết thúc khóa | Cấp chứng chỉ theo kết quả | Kiểm tra tính liên quan, độ chính xác và điều kiện |
| Ghi nhận đăng ký tham dự hội thảo | Gửi quảng cáo cá nhân hóa nhiều năm | Không mặc định hợp lệ; cần đánh giá mục đích mới |
| Xử lý yêu cầu hỗ trợ | Huấn luyện mô hình AI của vendor | Không suy ra từ việc có ticket; kiểm tra riêng |
| Tạo bảng liên hệ nghề nghiệp công khai | Mua để gửi thư quảng cáo hàng loạt | Công khai không tự cấp quyền dùng |
| Phục vụ thanh toán | Nối lịch sử giao dịch với điểm học | Cần đánh giá tính cần thiết/mục đích và quyền |

### 10.1. Thử nghiệm tính cần thiết

Hỏi: “Nếu không nhận trường này, tính năng cụ thể có hoạt động được không?” Nếu vẫn được, nên bỏ trường. Ví dụ để tạo tài khoản lớp học, có thể cần **ID học viên theo phạm vi, tên dùng trong lớp và địa chỉ liên lạc cần thiết**, nhưng không tự nhiên cần ngày sinh đầy đủ, điểm của toàn bộ các khóa trước hay ghi chú cá nhân của tư vấn viên.

**Đánh giá tính cần thiết phải được làm trước khi import**, không đợi một tháng rồi mới lọc bỏ cột thừa trong warehouse.

## 11. Chứng minh consent: kiểm tra chứ không nhận nhãn “yes”

Một file CSV có cột `consent=true` không tự chứng minh đồng ý hợp lệ cho hoạt động của bên nhận. Khi nguồn dựa trên consent, bộ chứng cứ cần đánh giá:

| Thành phần | Câu hỏi xác minh |
| --- | --- |
| Chủ thể | Bằng cách nào sự đồng ý được liên kết tới đúng cá nhân? |
| Thời điểm | Đồng ý được ghi nhận lúc nào, trước hoạt động nào? |
| Nội dung hiển thị | Người đó đã được cho biết những gì ở phiên bản notice/consent nào? |
| Mục đích | Có nêu rõ mục đích cụ thể bên nhận dự kiến thực hiện không? |
| Bên liên quan | Chủ thể có biết bên chịu trách nhiệm/bên nhận theo luật áp dụng không? |
| Loại dữ liệu | Có phù hợp với nhóm dữ liệu thực tế trong file không? |
| Cách thể hiện | Có hành động rõ, cụ thể, tự nguyện, kiểm chứng được không? |
| Lựa chọn khác | Có bị gộp các mục đích độc lập hoặc bị ép chọn không? |
| Trạng thái hiện tại | Có bị rút/đổi hoặc hết phạm vi hiệu lực không? |
| Bằng chứng nguồn | Nguồn có thể cung cấp bản đối chiếu/biên bản theo quy định không? |
| Quy định áp dụng | Consent có phải điều kiện phù hợp, hay phải xem ngoại lệ/căn cứ khác? |

Nếu danh sách được xây từ form “Nhận email về hội thảo A”, không tự đổi thành consent cho “Trường B chia sẻ điểm cho doanh nghiệp C để tuyển dụng”.

### 11.1. Không sao chép toàn bộ giấy tờ để “chứng minh”

Evidence có thể chứa dữ liệu cá nhân. Nên dùng **reference, version, thời điểm, purpose, status và người chứng nhận** thay vì tạo một kho lưu mọi ảnh căn cước, bản ghi màn hình và thông tin nhạy cảm. Khi cần kiểm tra nội dung gốc, truy cập theo thẩm quyền và lưu bằng chứng tối thiểu có hạn.

## 12. Thông báo cho chủ thể khi nhận dữ liệu gián tiếp

Một trải nghiệm minh bạch giúp chủ thể biết:

1. **Ai nhận và quyết định dùng dữ liệu?** Tên/đầu mối tổ chức theo pháp luật áp dụng.
2. **Dữ liệu từ đâu đến?** Ví dụ trường đối tác, đơn vị khảo thí hoặc nguồn công khai, trong phạm vi phải nêu.
3. **Nhóm dữ liệu nào?** Hồ sơ liên hệ, ghi danh, chứng chỉ, kết quả, sự kiện hoặc dữ liệu dẫn xuất.
4. **Mục đích nào?** Tạo tài khoản, xác nhận học tập, tư vấn học, tiếp thị, báo cáo...
5. **Điều kiện xử lý nào?** Căn cứ/điều kiện theo pháp luật được xác định.
6. **Ai có thể nhận tiếp?** Processor và bên nhận có mục đích độc lập khi liên quan.
7. **Lưu thế nào, bao lâu?** Thời hạn/tiêu chí, backup và quyền tương ứng.
8. **Chủ thể làm gì?** Xem, sửa, yêu cầu cung cấp, thay đổi/rút, phản đối, hạn chế, xóa hoặc quyền khác khi áp dụng.
9. **Liên hệ ở đâu?** Kênh có thật và quy trình để xử lý yêu cầu.

### 12.1. Mẫu thông báo ngắn cho trường hợp ghi danh qua trường

> **Vì sao chúng tôi có thông tin của bạn?** Trường **[đơn vị cung cấp]** đã chuyển một số thông tin liên quan đến việc ghi danh khóa **[tên chương trình]** cho **[đơn vị vận hành]** để tạo tài khoản và quản lý việc tham gia khóa học theo điều kiện áp dụng. Những thông tin chúng tôi nhận có thể gồm **[nhóm dữ liệu thực tế]**. Xem chi tiết về mục đích, bên xử lý, thời hạn lưu và cách thực hiện quyền tại **[đường dẫn hoạt động]**. Nếu có điều gì không chính xác hoặc bạn muốn hỏi về nguồn dữ liệu, hãy liên hệ **[kênh thực tế]**.

Đây là mẫu học tập, **không dùng nguyên xi với placeholder**. Nếu dữ liệu được dùng thêm cho tiếp thị, AI hoặc chuyển tiếp độc lập, phải công bố và đánh giá riêng thay vì ẩn sau chữ “quản lý khóa học”. Với GDPR, áp dụng mốc và nội dung Điều 14 khi đáp ứng điều kiện; không dùng mẫu này để thay thông báo đầy đủ bắt buộc.

## 13. Data provenance: biết dữ liệu từ đâu, qua tay ai

**Provenance** là khả năng truy vết nguồn, cách thu, các lần biến đổi/chuyển giao và phiên bản. Đây là yếu tố quan trọng khi:

- Chủ thể nói “Tôi chưa bao giờ cho tổ chức này email của mình.”
- Học viên phản ánh điểm được gửi không chính xác.
- Một đối tác thu hồi quyền chia sẻ danh sách.
- Có cuộc điều tra nguồn dữ liệu bị rò rỉ.
- Phát hiện bản ghi từ hai người bị ghép sai.
- Một trường dữ liệu bị dùng ngoài mục đích ban đầu.
- Có yêu cầu xóa hoặc hạn chế xử lý phải lan tới các bản sao.

### 13.1. Mô hình lineage cơ bản

```mermaid
flowchart LR
    U["Học viên"] --> F["Form tại trường đối tác"]
    F --> SRC[("Hồ sơ của trường")]
    SRC --> X["Bản xuất có mã lô"]
    X --> I["Intake theo mục đích đã duyệt"]
    I --> ID[("Identity/Enrollment")]
    ID --> OP["Vận hành khóa"]
    ID -. "Chỉ khi đủ điều kiện" .-> AN["Analytics"]
    ID -. "Không tự mở rộng" .-> CRM["Marketing CRM"]
    I --> P["Provenance & Rights Registry"]
    P --> OP
    P --> AN
```

Dữ liệu dòng chấm không phải luồng mặc định được phép. Mỗi nhánh mới cần đánh giá riêng.

### 13.2. Metadata provenance nên có gì?

| Trường | Tại sao cần | Lưu ý |
| --- | --- | --- |
| `sourceOrgId` | Ai cung cấp bản ghi | Chủ thể pháp lý và vai trò |
| `sourceSystemId` | Nguồn kỹ thuật | Có thể có nhiều nguồn trong một tổ chức |
| `datasetId/batchId` | Tra đúng lô nhập | Tránh dùng dữ liệu cá nhân làm mã lô |
| `collectedAt` | Dữ liệu được tạo/thu khi nào | Phân biệt với lúc nhận |
| `receivedAt` | Khi nào bên nhận bắt đầu xử lý | Đối chiếu điều kiện/thông báo |
| `sourcePurposeIds` | Mục đích phía nguồn | Không tự coi là mục đích phía nhận |
| `receivingPurposeIds` | Mục đích được đánh giá bên nhận | Có owner/phê duyệt |
| `lawfulAssessmentRef` | Tham chiếu căn cứ/điều kiện | Không gắn “approved” tùy tiện |
| `consentEvidenceRef` nếu áp dụng | Nguồn chứng minh tình trạng consent | Không lưu payload nhạy cảm thừa |
| `subjectKeyType` | Phương thức định danh | Kiểm tra scope/tenant |
| `schemaVersion` | Diễn giải cột đúng phiên bản | Chống schema drift |
| `transformHistory` | Biến đổi/tái gán dữ liệu | Hỗ trợ sửa/xóa/giải trình |
| `retentionRuleRef` | Hạn lưu và hành động kết thúc | Có rule ở sink |
| `qualityStatus` | Chất lượng/bằng chứng nguồn | Không nhầm xác suất với kết luận |
| `lastRightsSyncAt` | Kết quả đồng bộ quyền mới nhất | Tránh dùng trạng thái cũ |

Metadata cũng có thể là dữ liệu cá nhân nếu liên kết được với người; phải có phân quyền và thời hạn riêng.

## 14. Chất lượng dữ liệu: nguồn có quyền vẫn có thể sai

Ngay cả nguồn được phép chia sẻ, dữ liệu có thể không còn đúng vì:

- Email đã đổi chủ; số điện thoại bị tái sử dụng.
- Trường nhập nhầm tên hoặc điểm.
- Một người có nhiều `studentId`; hai người trùng tên.
- Đơn vị nguồn dùng timezone hoặc schema khác.
- File CSV được xuất từ cache cũ.
- Điểm thi là dữ liệu đang tranh chấp.
- Có thông tin từ người thứ ba trong ghi chú tự do.
- Bản ghi được tổng hợp từ nhiều nguồn mà không còn nguồn gốc trường.

### 14.1. Kiểm tra trước khi nhập

| Kiểm tra | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Schema | Có cột `personal_notes` không khai báo | Chặn/đánh giá, không tự ingest |
| Format | Ngày tháng không thống nhất | Chuẩn hóa có kiểm soát, không suy đoán |
| Uniqueness | Hai bản ghi cùng email | Không tự coi là cùng người |
| Referential integrity | `schoolId` không tồn tại | Từ chối/đối soát với nguồn |
| Freshness | File xuất 18 tháng trước | Kiểm tra còn phù hợp mục đích không |
| Accuracy | Điểm khác kết quả có chữ ký | Escalate tới nguồn có thẩm quyền |
| Tenant scope | Có học viên ngoài tổ chức A | Loại/chặn, kiểm tra lỗi chia sẻ |
| Sensitive fields | Có sức khỏe/hoàn cảnh gia đình | Xem nhu cầu, điều kiện và bảo vệ bổ sung |
| Lineage | Không rõ dữ liệu do ai thu | Không khẳng định lawful provenance |

Đừng dùng một thuật toán “match tên và email giống 80%” để tự ghép hai hồ sơ và phát sinh sai quyền truy cập. **Identity resolution cần nguồn và độ tin cậy**, đặc biệt khi một danh sách được nhập từ nhiều trường.

## 15. Giảm thu thập trước điểm nhập

Một nguyên tắc thực hành: **cho đối tác gửi ít hơn ngay từ đầu**, thay vì nhận tất cả rồi xóa bớt sau.

Ví dụ yêu cầu ghi danh:

| Trường phía đối tác muốn gửi | Có cần không? | Phương án |
| --- | --- | --- |
| `external_student_ref` | Có thể cần | Mã theo trường/chương trình, không dùng ID quốc gia mặc định |
| Tên hiển thị | Có thể cần | Chỉ mức đủ cho lớp học |
| Email liên lạc | Tùy phương thức đăng nhập/liên hệ | Không thu nếu dùng mã mời không cần email |
| Số điện thoại | Không đương nhiên | Chỉ thêm khi mục đích và điều kiện rõ |
| Ngày sinh đầy đủ | Không đương nhiên | Dùng thông tin độ tuổi/điều kiện cần thiết thay vì full date |
| Điểm của tất cả năm học | Không cho việc tạo tài khoản | Không truyền |
| Kết quả điều kiện đầu vào | Có thể cần | Dùng cờ đạt/chưa đạt nếu phù hợp thay vì bảng điểm chi tiết |
| Ghi chú tư vấn tự do | Không cần cho ghi danh | Không gửi |
| Ảnh giấy tờ tùy thân | Rủi ro cao | Chỉ khi có căn cứ và sự cần thiết được xem xét riêng |

### 15.1. Nguyên tắc “định nghĩa schema trước khi yêu cầu file”

Thay vì nói “gửi danh sách học viên”, bên nhận phát hành **hợp đồng schema** có whitelist trường, mức độ định danh, purpose, thời hạn và phương thức truyền. Đối tác không thể thêm cột tùy ý mà pipeline vẫn âm thầm lưu vào bảng raw vô thời hạn.

## 16. Thỏa thuận chia sẻ và quản trị bên cung cấp

Hợp đồng nên phản ánh **mô hình xử lý thực tế**, không phải một mẫu DPA áp dụng cho tất cả.

Những nội dung cần làm rõ theo trường hợp:

1. Danh tính pháp lý và vai trò mỗi bên.
2. Mục đích, loại dữ liệu, nhóm chủ thể và nguồn.
3. Điều kiện để bên cung cấp có thể chia sẻ và bên nhận có thể nhận/xử lý.
4. Thông tin đã cung cấp cho chủ thể, cơ chế consent hoặc ngoại lệ nếu áp dụng.
5. Quyền hạn dùng tiếp, cấm bán/chuyển tiếp ngoài phạm vi.
6. Phương thức truyền, xác thực, phân quyền, mã hóa và kiểm soát file.
7. Độ chính xác, thời điểm cập nhật và sửa lỗi.
8. Cơ chế thông báo rút đồng ý, hạn chế, phản đối, chỉnh sửa và xóa.
9. Thời hạn lưu, trả, hủy và xử lý khi chấm dứt hợp đồng.
10. Subprocessor, địa điểm xử lý/chuyển dữ liệu nếu liên quan.
11. Kiểm tra/audit, xử lý sự cố, trách nhiệm và đầu mối phối hợp.
12. Chứng cứ cần có mà không tiết lộ dữ liệu cá nhân ngoài nhu cầu.

**Lưu ý phân loại:** với processor theo GDPR có các yêu cầu hợp đồng theo Điều 28; giữa hai controller độc lập không thể chỉ dùng các điều khoản processor rồi giả định một bên không còn trách nhiệm riêng.

## 17. Due diligence đối tác: hỏi và kiểm chứng

| Chủ đề | Câu hỏi dành cho bên cung cấp | Bằng chứng nên có |
| --- | --- | --- |
| Nguồn | Dữ liệu ban đầu do ai cung cấp/thu? | Mô tả nguồn và chuỗi xử lý |
| Mục đích | Thu ban đầu để làm gì? | Thông báo/biên bản mục đích |
| Căn cứ/điều kiện | Vì sao được cung cấp cho chúng ta? | Đánh giá có thể đối chiếu, không chỉ khẳng định |
| Consent nếu áp dụng | Chủ thể có biết bên nhận/mục đích này? | Version, scope, thời điểm và phương thức |
| Quyền | Có cơ chế xử lý rút/chỉnh sửa/xóa? | Runbook, kênh thông báo hai chiều |
| Chất lượng | Dữ liệu mới đến đâu, được kiểm tra thế nào? | Quy tắc quality, timestamp |
| Dữ liệu nhạy cảm/trẻ | Có loại nào? Có bảo vệ bổ sung? | Phân loại và kiểm soát |
| Bên nhận tiếp | Đã chia sẻ cho ai khác? | Recipient/data-flow map |
| Region/transfer | Dữ liệu sẽ ở đâu? | Map về khu vực và bên xử lý |
| Bảo mật | Ai được truy cập và xuất? | IAM/assurance tương ứng |
| Retention | Khi hết mục đích xử lý ra sao? | Rule/hợp đồng, kết quả nếu có |
| Sự cố | Cơ chế phản hồi và phối hợp? | Contact, thời gian và kịch bản đã tập |

### 17.1. Cờ đỏ

- “Tất cả người dùng trên internet đều đã đồng ý” nhưng không có bằng chứng.
- “Dữ liệu công khai nên không áp dụng privacy”.
- “Chúng tôi mua từ đối tác khác, không biết nguồn ban đầu”.
- “Đồng ý chia sẻ với các bên liên kết hiện tại và tương lai, mọi mục đích”.
- Không cho biết loại dữ liệu cụ thể hoặc ai là controller.
- Không có cơ chế thông báo đã rút đồng ý, khiếu nại hoặc dữ liệu sai.
- Bán dữ liệu nhạy cảm/người chưa thành niên không rõ căn cứ.
- Không có khả năng hoàn trả/xóa/hạn chế sau hợp đồng.
- Đề nghị gửi file qua tài khoản cá nhân hoặc chat công khai.

**Không nên kết luận “đã rà soát vendor” chỉ bằng một biểu mẫu tự khai chưa được đánh giá.**

## 18. Dữ liệu công khai và data broker: công khai không phải giấy phép vô hạn

Một giảng viên có trang công khai ghi tên, email làm việc và chuyên môn. Có thể dễ tìm các thông tin này, nhưng việc thu thập để **đăng hồ sơ giảng viên với sự phối hợp chính thức** khác với việc scrape hàng nghìn email để bán danh sách quảng cáo.

Cần phân biệt:

- **Công khai:** có thể xem được bởi công chúng trong một ngữ cảnh cụ thể.
- **Được phép thu thập:** hoạt động thu có điều kiện pháp luật phù hợp.
- **Được phép xử lý tiếp:** mục đích, dữ liệu, vai trò và điều kiện riêng đã được đánh giá.
- **Được phép chia sẻ lại:** còn phải xét bên nhận và giới hạn tương ứng.
- **Đã ẩn danh:** cần đánh giá khả năng nhận diện, không chỉ xóa tên.

Nếu tổ chức dùng công cụ tự động để lấy dữ liệu công khai, cần đánh giá nguồn, điều kiện pháp luật, mức độ rủi ro, tác động và tính minh bạch. **Không mặc định dữ liệu public-domain về mặt truy cập là dữ liệu được dùng tự do cho mọi hoạt động cá nhân hóa.**

### 18.1. Trường hợp mua danh sách tiếp thị

Trước khi xem giá hay số lượng lead, hỏi:

- Nguồn đã giải thích mục đích và người nhận nào cho cá nhân?
- Có chứng cứ hợp lệ cho việc bên nhận cụ thể sử dụng dữ liệu?
- Danh sách có trẻ em hoặc dữ liệu nhạy cảm không?
- Có trạng thái từ chối/rút cập nhật không?
- Có thể phân biệt người thực sự quan tâm với bản ghi do suy luận?
- Nếu bị yêu cầu xóa, nguồn và bên nhận có điều phối được không?

Nếu thiếu những yếu tố căn bản, **không nên nhập vào CRM chỉ để “kiểm tra thử”**.

## 19. API, webhook và file batch: cùng nguyên tắc, khác kiểm soát

| Phương thức | Rủi ro nổi bật | Kiểm soát đề xuất |
| --- | --- | --- |
| CSV qua upload portal | Cột thừa, file sai tenant, phát tán bản sao | Schema allowlist, xác thực nguồn, TTL, kiểm soát tệp |
| API pull từ đối tác | Lấy quá nhiều trường, phân trang thiếu, token rộng | Scoped token, field filtering, rate limit, audit |
| Webhook push | Giả mạo nguồn, replay, payload lạ | Signature, timestamp/nonce, schema/version |
| Event subscription | Consumer mới, retention topic, DLQ | ACL, purpose binding, data contracts, TTL |
| Data warehouse share | Join ngoài mục đích, quyền BI rộng | Row/column-level policy, lineage, retention |
| SaaS export/import | Mất provenance, định danh không khớp | Migration plan, mapping và đối soát |
| Secure file transfer | Không có khả năng revoke bản đã tải | Mã hóa, checksum, quyền, hạn xóa và xác nhận |

**Chứng thực API** chỉ nói request đến từ nguồn xác định, **không tự chứng minh** mọi trường trong payload được phép dùng cho mục đích bên nhận.

## 20. Thiết kế *intake gate* theo lớp

Một luồng thu an toàn có thể có các trạng thái:

```mermaid
flowchart TD
    A["Đề xuất nguồn và mục đích nhận dữ liệu"] --> B["Rà soát vai trò, provenance, lawful conditions"]
    B --> C{"Có được phép tiếp nhận không?"}
    C -->|"Không"| D["Không thu / từ chối và xử lý theo quy trình"]
    C -->|"Cần làm rõ"| E["Yêu cầu bằng chứng hoặc thay thiết kế trước thu"]
    E --> B
    C -->|"Có"| F["Cấu hình endpoint + whitelist schema"]
    F --> G["Nhận an toàn, gắn source/batch/purpose"]
    G --> H{"Dữ liệu đúng schema, tenant, chất lượng?"}
    H -->|"Không"| I["Từ chối, sửa tại nguồn hoặc xử lý cách ly có giới hạn"]
    I --> J["Thông báo lỗi không tiết lộ dữ liệu thừa"]
    H -->|"Có"| K["Gắn provenance + hạn lưu + trạng thái quyền"]
    K --> L["Đưa vào đúng sink/purpose đã duyệt"]
    L --> M["Giám sát drift, rights sync và đối soát"]
```

### 20.1. Các lớp không thể thay thế nhau

1. **Legal/purpose gate:** xem hoạt động được phép hay không và đúng phạm vi.
2. **Identity/source gate:** biết ai chuyển và bản ghi thuộc ai, tenant nào.
3. **Schema gate:** chỉ trường được phép, đúng kiểu/version.
4. **Quality gate:** độ mới, nguồn có thẩm quyền, trùng, sai lệch.
5. **Security gate:** xác thực, quyền, kênh và log.
6. **Lifecycle gate:** consent/rights status, retention, xóa và processor.
7. **Runtime monitoring:** kiểm tra sau triển khai để phát hiện drift.

Không chuyển một lỗi `no lawful basis` thành lỗi “thiếu cột” rồi tự sửa file để chấp nhận. **Kiểm tra kỹ thuật không hợp thức hóa nguồn không hợp lệ**.

## 21. Mẫu hồ sơ tiếp nhận dữ liệu có phiên bản

Ví dụ sau dùng thông tin hoàn toàn giả lập:

```yaml
intakeId: PARTNER-COURSE-ENROLLMENT-DEMO
source:
  organizationRef: school-partner-demo
  sourceSystemRef: approved-school-enrollment-api
  roleReviewRef: ROLE-REVIEW-022
data:
  subjectGroups:
    - enrolled_learners
  classes:
    - scoped_external_student_ref
    - display_name
    - account_contact
  excludedFields:
    - full_date_of_birth
    - free_text_adviser_notes
    - unrelated_grades
purposes:
  sourcePurpose: school_training_enrollment
  receivingPurpose: course_account_provisioning
  unrelatedPurposeNotAuthorized:
    - personalized_marketing
legalReview:
  jurisdiction: VN
  lawfulConditionRef: LEGAL-REVIEW-TO-BE-VERIFIED
  consentEvidenceRequiredIfApplicable: true
  status: pending_approval
notification:
  sourceNoticeRef: school-notice-version-under-review
  recipientNoticeRef: platform-notice-version-under-review
  owner: privacy_operations
transport:
  method: authenticated_api
  schemaVersion: "enrollment-v3"
  tenantScope: partner-tenant-demo
  rejectUnknownFields: true
lifecycle:
  retentionRuleRef: enrollment-retention-policy
  rightsSyncChannelRef: partner-rights-channel
  downstreamRecipients:
    - authorized-learning-service
governance:
  dataOwner: enrollment-team
  privacyReviewer: privacy-governance
  securityReviewer: security-team
  changeTriggers:
    - new_field
    - new_purpose
    - new_source
    - consent_rule_change
    - new_recipient
    - retention_change
```

**Đây là mô hình quản trị, không phải giấy phép pháp lý.** Một field `status: approved` do client cung cấp hoặc có sẵn trong file không thể thay thế quyết định phê duyệt có chứng cứ. Khi có dữ liệu thật, các tham chiếu đến danh tính, hồ sơ consent và nguồn phải được bảo vệ.

## 22. Data contracts: kiểm tra schema trước khi import

Một data contract nên gồm:

- Tên và phiên bản tập dữ liệu;
- Source owner và recipient owner;
- Purpose IDs và legal assessment refs;
- Danh sách trường cho phép, kiểu, ràng buộc, ý nghĩa;
- Định danh và tenant scope;
- Phân loại dữ liệu cá nhân/nhạy cảm;
- Quy tắc từ chối trường mới;
- Độ mới, chất lượng, chống trùng;
- Retention và deletion hooks;
- Cơ chế phối hợp quyền/chỉnh sửa/rút đồng ý;
- Quyền truy cập ở mỗi sink và nghĩa vụ bên nhận;
- Thay đổi schema phải qua review trước khi mở rộng luồng.

### 22.1. Ví dụ JSON Schema rút gọn

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Partner enrollment intake",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "sourceStudentRef",
    "tenantRef",
    "courseRef",
    "displayName"
  ],
  "properties": {
    "sourceStudentRef": { "type": "string", "minLength": 1 },
    "tenantRef": { "type": "string", "minLength": 1 },
    "courseRef": { "type": "string", "minLength": 1 },
    "displayName": { "type": "string", "minLength": 1 },
    "contactEmail": { "type": ["string", "null"], "maxLength": 254 }
  }
}
```

Schema này **không tự chứng minh email đã được thu hợp lệ**, không xác thực email đang thuộc về đúng người và không thay thế backend tenant authorization. Trong sản phẩm thật, việc nhận/chuyển trường còn phụ thuộc purpose và điều kiện xử lý.

## 23. Staging và quarantine: để kiểm tra, không để tích trữ

Một khu vực staging có thể hữu ích **sau khi có cơ sở hợp lệ để tiếp nhận và kiểm tra**. Thiết kế tốt cần:

- Mã hóa và phân quyền rất hẹp;
- TTL mặc định và cơ chế tự xóa/hoàn trả;
- Không cho kết nối thẳng sang CRM, AI hoặc warehouse;
- Log **metadata tối thiểu** thay vì toàn bộ payload;
- Tách tài khoản production/data science khỏi vùng kiểm tra;
- Không đưa file thật vào ticket/chat hoặc laptop cá nhân;
- Có quy trình xử lý tệp sai nguồn, sai người, quá nhiều trường, bị phát hiện ngoài scope;
- Bằng chứng trạng thái và kết quả kiểm tra.

**Quarantine không phải giải pháp giữ vô hạn một bộ dữ liệu chưa rõ điều kiện.** Nếu nguồn bị từ chối, cần xử lý bản đã nhận theo quy trình và nghĩa vụ áp dụng, không âm thầm chuyển sang “test dataset”.

## 24. Ví dụ SQL: nhập có scope và chống ghi trùng

Ví dụ PostgreSQL minh họa một bước **ghi metadata** vào bảng ingestion sau khi những điều kiện nghiệp vụ/pháp lý đã được duyệt. Không dùng SQL để tự phán định rằng nguồn hợp pháp.

```sql
-- Bảng/khóa giả lập. Không ghi email hay dữ liệu nhạy cảm vào audit.
INSERT INTO authorized_partner_imports (
    intake_id,
    partner_id,
    approved_tenant_id,
    approved_purpose_id,
    source_batch_id,
    schema_version,
    received_at,
    ingest_status
)
VALUES (
    :approved_intake_id,
    :authenticated_partner_id,
    :server_tenant_id,
    :approved_purpose_id,
    :source_batch_id,
    :schema_version,
    CURRENT_TIMESTAMP,
    'validated_for_ingestion'
)
ON CONFLICT (intake_id, source_batch_id)
DO NOTHING;
```

**Điều kiện giả định:** khóa `intake_id` có bản review hợp lệ, token đối tác được xác thực, tenant và purpose đến từ server, source batch không bị tái sử dụng cho nội dung khác. `ON CONFLICT DO NOTHING` giúp hạn chế nhập lặp nhưng không chứng minh toàn bộ quy trình đã idempotent nếu các sink khác đã nhận dữ liệu.

### 24.1. Không dùng SQL để ép mọi dữ liệu vào một người

Khi hai bản ghi chia sẻ email, không chạy `UPDATE accounts SET ... WHERE email = ...` mà không xác minh identity. Cần có khóa theo nguồn/tenant, mapping có chứng cứ và xử lý conflict, không phỏng đoán ghép danh tính.

## 25. Ví dụ TypeScript: chính sách tiếp nhận mặc định không mở rộng scope

Mã sau minh họa một **cổng kỹ thuật**: chỉ cho qua khi đã có quyết định được chứng thực từ backend và payload phù hợp whitelist. Nó **không tự tạo căn cứ pháp lý** hoặc kết luận của con người.

```ts
type ApprovedIntake = {
  intakeId: string;
  sourceOrgId: string;
  tenantId: string;
  approvedPurposeId: string;
  allowedFields: readonly string[];
  allowedDataClasses: readonly string[];
  policyVersion: number;
  reviewStatus: "approved" | "suspended" | "pending";
  expiresAt: number;
};

type InboundBatch = {
  authenticatedSourceOrgId: string;
  targetTenantId: string;
  purposeId: string;
  fieldNames: readonly string[];
  schemaVersion: string;
};

type Decision =
  | { allow: true; policyVersion: number }
  | { allow: false; reason: string };

function checkIntake(
  policy: ApprovedIntake,
  batch: InboundBatch,
  nowMs: number,
): Decision {
  if (policy.reviewStatus !== "approved") {
    return { allow: false, reason: "review_not_approved" };
  }
  if (nowMs >= policy.expiresAt) {
    return { allow: false, reason: "policy_expired" };
  }
  if (batch.authenticatedSourceOrgId !== policy.sourceOrgId) {
    return { allow: false, reason: "source_mismatch" };
  }
  if (batch.targetTenantId !== policy.tenantId) {
    return { allow: false, reason: "tenant_mismatch" };
  }
  if (batch.purposeId !== policy.approvedPurposeId) {
    return { allow: false, reason: "purpose_mismatch" };
  }
  const allowed = new Set(policy.allowedFields);
  if (batch.fieldNames.some((f) => !allowed.has(f))) {
    return { allow: false, reason: "unknown_or_unapproved_field" };
  }
  return { allow: true, policyVersion: policy.policyVersion };
}
```

**Giới hạn:**

- `ApprovedIntake` phải được lấy từ registry có chữ ký/quyền nội bộ, không do đối tác tự gửi.
- `authenticatedSourceOrgId` phải được xác minh qua kênh tin cậy (ví dụ token mTLS/OAuth phù hợp), không chỉ tên trong JSON.
- `batch.fieldNames` cần được xác nhận từ payload được parse an toàn, không chỉ metadata bên gửi.
- Chưa kiểm tra nội dung, loại dữ liệu nhạy cảm, giới hạn dung lượng, consent/exception evidence, subject mapping, quality, version schema và retention thực tế.
- Không dùng thời hạn `expiresAt` thay thế điều kiện pháp lý, thời hạn lưu hay mốc hợp lệ của sự đồng ý.
- Việc “approved” cho mục đích A không cho phép consumer B dùng data cho mục đích mới.
- Điều kiện xử lý không cần consent (nếu có và hợp lệ) vẫn cần assessment; không biến cổng này thành “consent=true thì cho mọi trường”.

### 25.1. Kiểm thử unit minh họa

```ts
import { describe, expect, it } from "vitest";

const policy: ApprovedIntake = {
  intakeId: "INTAKE-001",
  sourceOrgId: "school-demo",
  tenantId: "tenant-A",
  approvedPurposeId: "course_enrollment",
  allowedFields: ["sourceStudentRef", "courseRef", "displayName"],
  allowedDataClasses: ["student_reference", "course_enrollment"],
  policyVersion: 4,
  reviewStatus: "approved",
  expiresAt: 2000000000000,
};

const valid: InboundBatch = {
  authenticatedSourceOrgId: "school-demo",
  targetTenantId: "tenant-A",
  purposeId: "course_enrollment",
  fieldNames: ["sourceStudentRef", "courseRef", "displayName"],
  schemaVersion: "v4",
};

describe("third-party intake checks", () => {
  it("rejects a new field not in the contract", () => {
    expect(checkIntake(policy, {
      ...valid,
      fieldNames: [...valid.fieldNames, "familyHealthNotes"],
    }, 1900000000000)).toEqual({
      allow: false, reason: "unknown_or_unapproved_field",
    });
  });

  it("rejects cross-tenant or new-purpose imports", () => {
    expect(checkIntake(policy, {
      ...valid,
      targetTenantId: "tenant-B",
    }, 1900000000000)).toMatchObject({ allow: false });
    expect(checkIntake(policy, {
      ...valid,
      purposeId: "personalized_marketing",
    }, 1900000000000)).toMatchObject({ allow: false });
  });

  it("does not accept a suspended review", () => {
    expect(checkIntake({
      ...policy,
      reviewStatus: "suspended",
    }, valid, 1900000000000)).toEqual({
      allow: false, reason: "review_not_approved",
    });
  });
});
```

Những test này chỉ kiểm tra **phần nhỏ của cổng kỹ thuật**. Test end-to-end phải xem dữ liệu có thực sự đến đúng sink, không có trường thừa trong log, không tự chia sẻ tới CRM, và có thể sửa/xóa/hạn chế theo quyền được áp dụng.

## 26. Đồng bộ cập nhật, rút đồng ý và quyền sau khi đã nhận

Một bộ dữ liệu được phép nhận vào thời điểm T có thể không còn được tiếp tục dùng cho cùng hoạt động vào thời điểm T+1.

Ví dụ:

1. Trường đối tác gửi thông tin học viên để lập tài khoản.
2. Học viên phát hiện email sai và gửi yêu cầu chỉnh sửa.
3. Trường sửa tại nguồn, nền tảng phải đánh giá và thực thi theo vai trò.
4. Một chiến dịch hoặc hoạt động tùy chọn mà học viên đã đồng ý có thay đổi/rút consent.
5. Dữ liệu vẫn đang ở queue và processor; nếu chỉ sửa nguồn mà không thông báo các đích, hoạt động có thể tiếp tục dùng trạng thái cũ.

### 26.1. Hợp đồng đồng bộ quyền

| Sự kiện | Tác động cần đánh giá |
| --- | --- |
| `SourceDataCorrected` | Cập nhật canonical record và bản sao cần thiết |
| `SubjectRightRequested` | Tiếp nhận/xác minh, phân loại quyền và scope |
| `ConsentChanged` | Đánh giá hiệu lực theo mục đích/căn cứ; cập nhật điểm dùng |
| `ProcessingRestricted` | Hạn chế những pipeline thuộc phạm vi được áp dụng |
| `ErasureApproved` | Xóa/hạn chế/retention exception trên các đích tương ứng |
| `SourceDatasetRevoked` | Đánh giá quyền nhận/dùng tiếp, ngừng luồng chưa đủ điều kiện |
| `PartnerContractEnded` | Đóng kết nối, trả/xóa dữ liệu và xử lý retention hợp lệ |

Tên sự kiện là gợi ý kỹ thuật; không dùng event name để kết luận rằng luật bắt buộc xóa toàn bộ dữ liệu trong mọi trường hợp. **Cần phân tích quyền, mục đích và nghĩa vụ độc lập**.

### 26.2. Trạng thái cũ từ queue và snapshot

Một job gửi tin tạo trước lúc rút consent có thể chạy muộn; một import cũ có thể ghi đè trạng thái đã sửa. Cần dùng **phiên bản, thời điểm có hiệu lực, kiểm tra tại điểm dùng, replay controls và idempotency** để ngăn hồi sinh việc xử lý không phù hợp.

## 27. Quyền của chủ thể khi không biết bên nhận

Khi người dùng hỏi “Các anh lấy số điện thoại của tôi ở đâu?”, hệ thống cần tránh phản hồi chung chung “từ đối tác”. Một hồ sơ provenance cho phép:

- Xác định nguồn/lô và mục đích tiếp nhận;
- Cung cấp thông tin theo quyền và luật áp dụng;
- Xác minh bản ghi có đúng người trước khi tiết lộ;
- Xác định người chịu trách nhiệm nếu dữ liệu sai;
- Thực hiện quyền xem, cung cấp, sửa, hạn chế, phản đối, rút hoặc xóa khi đáp ứng điều kiện;
- Chuyển yêu cầu tới processor/bên liên quan theo đúng vai trò;
- Không tiết lộ thông tin của chủ thể khác trong cùng tệp.

### 27.1. Cảnh giác với dữ liệu nhiều người

Một trường gửi “Danh sách lớp” có cột tên và email của 40 học viên. Khi A yêu cầu truy cập, không tự xuất lại toàn bộ CSV cho A. Chỉ xác định dữ liệu về A và các thông tin liên quan mà luật cho phép; cân nhắc thông tin người khác, bảo mật và hình thức phản hồi.

### 27.2. Không có provenance là lỗ hổng cần khắc phục

Nếu không còn biết nguồn của một batch, không nên tự điền “nguồn đối tác đáng tin” vào audit. Hãy ghi **unresolved**, giảm/hạn chế xử lý khi cần, điều tra trong phạm vi hợp pháp và cập nhật biện pháp kiểm soát. Không thể chứng minh nguồn khác với chứng minh nguồn hợp lệ.

## 28. Lưu giữ, sao lưu và chấm dứt nguồn

Nguồn bên thứ ba thường tạo thêm nhiều bản sao:

- File nhận ở portal;
- Staging/import table;
- Canonical record;
- Search index và cache;
- Analytics warehouse/feature store;
- File export cho hỗ trợ/BI;
- Queue, dead-letter queue và log;
- Backup/snapshot;
- Nhà cung cấp tiếp nhận ở downstream.

### 28.1. Vòng đời của một batch dữ liệu

| Giai đoạn | Kiểm soát |
| --- | --- |
| Trước nhận | Căn cứ, mục đích, schema, hợp đồng, retention |
| Nhận | Xác thực nguồn, kiểm tra chống tệp độc hại, quota |
| Xác minh | Chất lượng, provenance, tenant và dữ liệu thừa |
| Sử dụng | Quyền, purpose binding, notice và kiểm soát tiếp |
| Đồng bộ | Sửa/rút/xóa/hạn chế theo điều kiện |
| Kết thúc | Xóa/hoàn trả/hạn chế phần phải xử lý; giữ phần có nghĩa vụ |
| Sao lưu/khôi phục | Restore không làm quay lại dữ liệu đã xử lý quyền sai phạm vi |
| Kiểm toán | Bằng chứng tối thiểu, retention của bằng chứng riêng |

**Đừng lưu vô thời hạn file gốc chỉ để “có bằng chứng”.** Bằng chứng có thể là thông tin về batch/schema/source/policy và bản xác nhận có kiểm soát, thay vì giữ mọi bản ghi cá nhân. Nhưng cũng không tự hủy phần cần giữ theo nghĩa vụ hợp lệ; phải xét từng loại dữ liệu và mục đích.

## 29. Chuyển dữ liệu xuyên biên giới và bên nhận tiếp theo

Một tổ chức tại Việt Nam có thể nhận dữ liệu từ đối tác ở nước khác hoặc xử lý qua vendor/cloud ở nước ngoài. Cần kiểm tra:

- Nơi chủ thể cư trú và luật có phạm vi áp dụng;
- Ai là bên cung cấp, bên nhận, processor/controller độc lập;
- Vị trí lưu, xử lý, backup và hỗ trợ từ xa;
- Bên nhận tiếp theo/subprocessor và quyền truy cập xuyên biên giới;
- Điều kiện, hồ sơ, ngoại lệ hoặc bảo đảm chuyển dữ liệu theo luật áp dụng;
- Minh bạch với chủ thể, quyền và phối hợp khi cần;
- Cơ chế xử lý yêu cầu/xóa khi hợp đồng kết thúc.

**Không suy từ việc sử dụng TLS, data center “có chứng nhận” hoặc hợp đồng DPA rằng đã đáp ứng mọi điều kiện chuyển dữ liệu.** GDPR Chương V và pháp luật Việt Nam có cơ chế/điều kiện riêng; việc cần hồ sơ hoặc thủ tục cụ thể phải được đánh giá theo hoạt động thực tế.

## 30. Đánh giá tác động quyền riêng tư khi thu từ nguồn thứ ba

Một đánh giá có cấu trúc nên được kích hoạt khi:

- Nhận tập dữ liệu mới hoặc có nguồn chưa từng được kiểm tra;
- Mở rộng từ tài khoản học sang điểm, sức khỏe, trẻ em hoặc dữ liệu nhạy cảm;
- Mua dữ liệu từ broker hoặc scrape quy mô lớn;
- Kết hợp thông tin từ nhiều trường/đối tác để xây hồ sơ chung;
- Dùng dữ liệu nguồn để huấn luyện AI hoặc đưa ra quyết định ảnh hưởng đáng kể;
- Thêm processor, controller nhận dữ liệu hoặc chuyển vùng xử lý;
- Thay đổi mục đích, thời hạn lưu hoặc cơ chế thực hiện quyền;
- Dữ liệu có chất lượng kém nhưng ảnh hưởng điều kiện học bổng/chứng chỉ;
- Nguồn/consent không thể chứng minh hoặc đã có khiếu nại.

Ở Việt Nam, xem nghĩa vụ **hồ sơ đánh giá tác động xử lý dữ liệu cá nhân** theo Luật 91/2025 và Nghị định 356/2025 trong các trường hợp áp dụng. Với GDPR, đánh giá yêu cầu **DPIA theo Điều 35** khi loại hoạt động có khả năng tạo rủi ro cao; không coi hai thủ tục là một.

### 30.1. Ma trận rủi ro minh họa

| Rủi ro | Hậu quả với chủ thể | Biện pháp giảm |
| --- | --- | --- |
| Nguồn không chứng minh được điều kiện | Dữ liệu bị dùng khi chưa có cơ sở | Từ chối đầu vào, nguồn/chứng cứ review |
| Mục đích thứ cấp không công bố | Mất kiểm soát, quảng cáo ngoài kỳ vọng | Purpose registry, notice, gate ở sink |
| Dữ liệu trẻ em/nhạy cảm thừa | Tác động nặng, tăng khả năng lộ | Whitelist và bảo vệ theo trường hợp |
| Ghép nhầm định danh | Lộ điểm/tài khoản người khác | Tenant-scoped identity, manual conflict |
| Dữ liệu cũ/sai | Quyết định học vụ không chính xác | Source-of-truth, quality/correction flow |
| Không đồng bộ rút đồng ý | Tiếp tục xử lý ngoài phạm vi | Event/version, point-of-use checks |
| File gốc bị sao chép | Bản sao không kiểm soát | Upload portal, TTL, hạn quyền |
| Vendor không phối hợp quyền | Không sửa/xóa đủ đích | Contract, evidence và reconciliation |
| Backfill làm dữ liệu tái sinh | Yêu cầu quyền mất hiệu lực thực tế | Deletion/restriction registry, restore test |

Một bảng rủi ro không đủ nếu chưa có **owner, deadline, bằng chứng và quyết định rủi ro còn lại**.

## 31. Giám sát sau khi mở kết nối

Ngay cả tích hợp được duyệt có thể thay đổi: đối tác thêm cột mới, SDK thay payload, schema version không khớp, consent registry đổi hoặc nguồn mở rộng đối tượng.

Theo dõi:

- Số batch theo nguồn và purpose;
- Số lần bị từ chối vì trường ngoài whitelist;
- Dữ liệu ngoài tenant và bản ghi trùng/không xác minh được;
- Thay đổi loại dữ liệu hoặc độ nhạy;
- Số nguồn thiếu metadata hoặc legal review hết hiệu lực;
- Những trường hợp consent/status bị lệch;
- Tỷ lệ bản ghi có provenance có thể kiểm chứng;
- Yêu cầu quyền không tra lại được nguồn;
- Số recipient/region mới hoặc thời hạn lưu thay đổi;
- Thời gian xử lý ngoại lệ và bằng chứng khắc phục.

**Tránh dùng giám sát privacy để thu thêm nội dung cá nhân vào log.** Ưu tiên thống kê metadata, dữ liệu thử nghiệm, sampling có phân quyền và audit kết quả.

### 31.1. Quy tắc dừng kết nối

Nên có owner và điều kiện **pause/suspend** nếu phát hiện:

- Một nguồn đưa dữ liệu chưa có điều kiện hợp lệ;
- Xuất hiện trường nhạy cảm trái contract;
- Nhà cung cấp phát dữ liệu sang bên nhận chưa được review;
- Cross-tenant leakage;
- Không còn cơ chế thực hiện quyền trong phạm vi bắt buộc;
- Mục đích xử lý đã thay đổi nhưng dataflow tiếp tục chạy;
- Chứng cứ quan trọng không thể xác minh và rủi ro cần chặn theo quy trình.

Dừng đúng luồng cần thiết và giữ bằng chứng tối thiểu; không tùy ý xóa dữ liệu cần bảo toàn để điều tra hoặc nghĩa vụ khác.

## 32. Ma trận kiểm thử thu thập từ bên thứ ba

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| THIRD-01 | Đối tác gửi danh sách đúng scope, nguồn đã duyệt | Chỉ trường đã duyệt đi vào sink phù hợp |
| THIRD-02 | Không có hồ sơ provenance | Không nhập vào luồng production; mở review |
| THIRD-03 | Có hợp đồng nhưng mục đích chưa rõ | Không suy hợp đồng là lawful condition |
| THIRD-04 | CSV thêm cột sức khỏe không khai báo | Chặn trường/batch, đánh giá rủi ro |
| THIRD-05 | Người nhận có `consent=true` nhưng không có version/scope | Không tự cho phép xử lý dựa trên cờ đó |
| THIRD-06 | Consent cho hội thảo A được dùng tiếp thị khóa B | Chặn purpose mismatch, review riêng |
| THIRD-07 | Chủ thể đã rút consent mục đích đang xét | Áp dụng trạng thái có hiệu lực |
| THIRD-08 | Nguồn chia sẻ theo ngoại lệ pháp lý | Có đánh giá đúng điều kiện/giới hạn, không giả yêu cầu consent nếu không áp dụng |
| THIRD-09 | Im lặng được nguồn gắn `agreed` | Không tự công nhận đồng ý hợp lệ |
| THIRD-10 | Đối tác đưa dữ liệu của trẻ | Kiểm tra điều kiện bảo vệ và quyền đại diện |
| THIRD-11 | File chứa ngày sinh/điểm không cần ghi danh | Giảm data ở nguồn, không nhập trường thừa |
| THIRD-12 | Một batch lẫn hai tenant | Từ chối/tách theo quy trình được duyệt; không import chéo |
| THIRD-13 | Cùng email của hai học viên | Không tự merge danh tính |
| THIRD-14 | Email cũ được gán cho người mới | Kiểm tra độ mới và nguồn có thẩm quyền |
| THIRD-15 | Điểm nhận từ đối tác khác nguồn chứng chỉ | Ghi conflict, yêu cầu đối soát |
| THIRD-16 | Dữ liệu trong ghi chú tự do chứa thông tin người khác | Không tự đưa cả ghi chú vào hồ sơ học viên |
| THIRD-17 | API token đối tác bị giả mạo | Từ chối nguồn không xác thực |
| THIRD-18 | Webhook lặp lại cùng batch | Không tạo hàng trùng/bản sao không cần |
| THIRD-19 | Webhook replay quá hạn | Phát hiện timestamp/nonce/signature nếu áp dụng |
| THIRD-20 | API chỉ lấy trang đầu, bỏ phần còn lại | Trạng thái partial, không tuyên bố đồng bộ xong |
| THIRD-21 | Schema version mới thêm field | Gate yêu cầu review trước |
| THIRD-22 | Worker tự đổi purpose từ ghi danh sang CRM | Policy phía server chặn |
| THIRD-23 | Consumer mới đọc topic nguồn mà không review | ACL/purpose policy chặn |
| THIRD-24 | Dữ liệu gửi qua vendor không rõ region | Bắt buộc đánh giá vị trí/transfer liên quan |
| THIRD-25 | Bản nhập đi vào staging không có TTL | Kiểm thử retention fail |
| THIRD-26 | Payload bị ghi đầy đủ vào error log | Giới hạn log/redaction trước gửi |
| THIRD-27 | Một trường công khai được dùng để mua lead | Kiểm tra nguồn/mục đích/điều kiện, không mặc định hợp lệ |
| THIRD-28 | Data broker không biết nguồn gốc | Không đưa vào production, rà soát/loại nguồn |
| THIRD-29 | Chủ thể hỏi lấy số điện thoại từ đâu | Tra provenance và phản hồi đúng phạm vi |
| THIRD-30 | Yêu cầu xem dữ liệu của một học viên | Không xuất toàn bộ danh sách lớp |
| THIRD-31 | Chủ thể sửa email ở nguồn | Đồng bộ theo trách nhiệm, không ghi lại email sai |
| THIRD-32 | Source thay đổi consent, queue chưa cập nhật | Point-of-use guard kiểm tra trạng thái hợp lệ |
| THIRD-33 | Yêu cầu xóa đã hoàn tất ở nguồn nhưng còn CRM | Đối soát các đích được áp dụng trước kết luận |
| THIRD-34 | Restore backup tái tạo dữ liệu đã xóa/hạn chế | Khôi phục có rule áp dụng quyền sau snapshot |
| THIRD-35 | Bên gửi báo “đã gửi yêu cầu xóa” | Không nhầm với bên nhận đã hoàn tất |
| THIRD-36 | Processor và controller độc lập bị gộp vai trò | Review chính xác trách nhiệm từng bên |
| THIRD-37 | Hợp đồng vendor chấm dứt | Ngừng endpoint, xử lý trả/xóa/giữ theo điều kiện |
| THIRD-38 | Điều 14 GDPR áp dụng mà không có nguồn trong notice | Phát hiện thiếu thông tin và thời điểm cung cấp |
| THIRD-39 | Mục đích mới được phê duyệt nhưng file cũ có nguồn không phù hợp | Đánh giá lại khả năng tiếp tục dùng, không suy mở rộng |
| THIRD-40 | Đã pass unit test nhưng network cho thấy chia sẻ ngoài scope | Runtime test fail; chặn và khắc phục |
| THIRD-41 | Đối tác gửi sai checksum hoặc file không toàn vẹn | Từ chối, điều tra không tự sửa bằng đoán |
| THIRD-42 | Bên nhận không thể tìm bản ghi theo subject ID khi có yêu cầu | Yêu cầu giải pháp mapping/rights trước vận hành |
| THIRD-43 | Data warehouse chỉ có pseudonym | Đánh giá khả năng liên kết, không mặc định là ẩn danh |
| THIRD-44 | Nội dung dữ liệu bị huấn luyện AI cho mục đích khác | Chặn/đánh giá riêng dataflow, vendor và quyền |
| THIRD-45 | Một lô có hàng trùng nhưng idempotency dùng email | Sửa dedupe theo source/batch/tenant và version |
| THIRD-46 | Tổ chức tiếp nhận file chưa đủ điều kiện rồi để “quarantine vĩnh viễn” | Không chấp nhận cách xử lý tiếp nhận ngoài điều kiện |
| THIRD-47 | Một yêu cầu quyền liên quan dữ liệu nhiều bên | Phối hợp đúng vai trò, không tiết lộ người khác |
| THIRD-48 | Báo cáo tổng hợp số batch thành công 100% nhưng 1 nguồn không rõ provenance | Không tuyên bố đủ compliance; xử lý điểm mù |

**Cách thực hiện:** test bằng dữ liệu tổng hợp và các tenant giả lập, ghi điều kiện trước, policy/version, expected sink, runtime flow, evidence và bước khắc phục. Một mã HTTP 200 hoặc kết quả parse CSV đúng **không chứng minh lawful intake**.

## 33. Case study: trường gửi danh sách học viên để tạo khóa bồi dưỡng

### 33.1. Bối cảnh

Một trường X ký hợp đồng sử dụng nền tảng học trực tuyến A cho khóa kỹ năng. Trường gửi tệp gồm:

- `schoolStudentId`;
- Họ tên, email và số điện thoại;
- Ngày sinh đầy đủ;
- Điểm các môn năm trước;
- Ghi chú về sức khỏe và hoàn cảnh gia đình;
- Cột “đã đồng ý chia sẻ = YES”.

Yêu cầu nghiệp vụ chính của nền tảng: **tạo tài khoản, ghi danh khóa học, gửi thông báo lịch và cấp chứng chỉ**. Marketing muốn dùng số điện thoại/email để gửi ưu đãi. Data Team muốn ghép điểm với hồ sơ quảng cáo để dự đoán khả năng mua khóa mới.

### 33.2. Phân tích đúng phạm vi

| Thành phần | Câu hỏi | Quyết định đề xuất để đánh giá |
| --- | --- | --- |
| Vai trò | A xử lý theo chỉ dẫn X hay quyết định mục đích riêng? | Phân định từng hoạt động; không gộp chung |
| Mục đích ghi danh | Cần những trường nào? | Chỉ mã theo trường, tên/email nếu thực sự cần |
| Ngày sinh | Cần tuổi hay ngày tháng đầy đủ? | Không nhận full DOB nếu không có nhu cầu/điều kiện |
| Điểm năm trước | Có cần cấp tài khoản khóa kỹ năng? | Không truyền cho mục đích ghi danh |
| Ghi chú sức khỏe | Có thuộc dữ liệu nhạy cảm? | Không gửi mặc định; đánh giá trường hợp riêng nếu cần |
| Consent = YES | Ai đồng ý, nội dung gì, lúc nào? | Chưa đủ bằng chứng; kiểm tra chứng cứ/ngoại lệ phù hợp |
| Tiếp thị | Có phải mục đích riêng? | Không dùng mặc định từ file nhập |
| AI/analytics | Có cần dữ liệu cá nhân chi tiết? | Tách purpose, dùng dữ liệu giả lập/tổng hợp khi thử |
| Thông báo | Học viên biết ai nhận dữ liệu không? | Xác minh minh bạch/kênh quyền theo luật |
| Vòng đời | Khi hết khóa, dữ liệu xử lý sao? | Retention/rights theo mục đích và hợp đồng |

### 33.3. Thiết kế cải tiến

1. X nhận **schema** chỉ chứa trường phục vụ khóa, kèm purpose và tenant.
2. Hai bên xác định vai trò, điều kiện chuyển–nhận và chứng cứ cần thiết.
3. A xây cổng tiếp nhận yêu cầu, **không cấp quyền cho Marketing đọc raw import**.
4. Nếu file có trường sức khỏe hoặc ngoài chương trình, chặn/không nhập và ghi xử lý phù hợp.
5. Bản ghi được gắn provenance, khóa theo nguồn và tenant; không tự merge theo email.
6. Thông tin chủ thể và kênh quyền được tổ chức theo luật thực sự áp dụng.
7. Vendor gửi email nếu có chỉ nhận trường cần thiết và nghĩa vụ tương ứng.
8. Dữ liệu tiếp thị/AI chỉ được thêm nếu có **đánh giá và điều kiện riêng**.
9. X/A có quy trình đồng bộ sửa, thay đổi lựa chọn, hạn chế, xóa/giữ theo trách nhiệm.
10. Có test runtime, backup/restore và đối soát khi khóa kết thúc.

### 33.4. Khi nào được kết luận intake sẵn sàng?

**Không phải** khi file “import không lỗi”. Cần bằng chứng rằng **nguồn, mục đích, vai trò, điều kiện xử lý, schema, nơi dùng, thông báo, quyền và lưu giữ** đã được xem xét và những điểm bắt buộc đã đạt. Những mục đích mới như quảng cáo hoặc AI không được “ăn theo” quyết định cho ghi danh.

## 34. Phản mẫu cần tránh

| Phản mẫu | Hậu quả | Thay bằng |
| --- | --- | --- |
| “Partner gửi tức là được phép” | Bỏ qua nguồn và quyền tiếp nhận | Provenance và legal/purpose review |
| “Có DPA nghĩa là được marketing” | Lẫn processor với controller/mục đích | Phân vai và đánh giá từng hoạt động |
| “Đối tác đã hỏi consent đâu đó” | Không biết phạm vi/thời điểm | Chứng cứ consent nếu sử dụng căn cứ đó |
| “Consent=true là đủ” | Dễ giả/lỗi thời hoặc thiếu mục đích | Notice version, scope, status, mapping |
| “Dữ liệu công khai thì miễn quản lý” | Thu và tái dùng ngoài bối cảnh | Phân tích mục đích/điều kiện/notice |
| “Mua dữ liệu đã làm sạch là ẩn danh” | Có thể còn liên kết đến cá nhân | Đánh giá định danh và kỹ thuật |
| “Nhận hết để phòng cần” | Overcollection và retention | Schema whitelist ở nguồn |
| “Quarantine thì xử lý gì cũng hợp lệ” | Giữ dữ liệu không có căn cứ | Kiểm tra trước tiếp nhận; TTL khi được phép |
| “Đã mã hóa file nên không phải dữ liệu cá nhân” | Bỏ qua trách nhiệm và quyền | Phân loại đúng, giảm dữ liệu |
| “Email là ID duy nhất” | Ghép sai người và cross-tenant | Scoped ID, mapping có xác minh |
| “File nhập xong có thể giữ mãi” | Bản sao vô hạn và lộ dữ liệu | Retention/return/delete policy |
| “Sửa ở bảng chính là xong” | Cache/warehouse/vendor còn sai | Data lineage và reconciliation |
| “Nút tắt consent ở UI là đủ” | Queue/worker tiếp tục dùng | Policy enforcement tại điểm dùng |
| “Vendor thông báo đã nhận = đã xóa” | Kết luận sai trạng thái | Xác nhận và đối soát |
| “Luật GDPR Điều 14 áp dụng như nhau ở mọi nước” | Nhầm khung pháp lý | Ánh xạ luật và điều kiện áp dụng |
| “Chỉ kiểm tra file hợp schema” | Thiếu tính hợp pháp và công bằng | Multi-layer intake gate |

## 35. Checklist trước khi thu thập dữ liệu từ bên thứ ba

- [ ] Xác định loại hoạt động và chiều truyền dữ liệu: nhận từ nguồn nào, về tổ chức nào.
- [ ] Xác minh nguồn gốc ban đầu và chuỗi chuyển giao theo mức cần thiết.
- [ ] Phân định vai trò controller/processor/bên kiểm soát và bên nhận độc lập.
- [ ] Đánh giá riêng điều kiện **bên gửi được chia sẻ** và **bên nhận được thu/xử lý**.
- [ ] Xác định mục đích cụ thể, tính cần thiết và khác biệt với mục đích của nguồn.
- [ ] Kiểm tra consent đúng phạm vi hoặc ngoại lệ/căn cứ khác khi áp dụng, không tự suy.
- [ ] Có thông tin cho chủ thể theo pháp luật, nguồn dữ liệu và kênh liên hệ.
- [ ] Dữ liệu nhạy cảm, trẻ em và nhóm dễ bị tổn thương được đánh giá bổ sung khi liên quan.
- [ ] Chỉ yêu cầu trường cần thiết; có whitelist schema và từ chối cột mới.
- [ ] Có data contract, source ID, tenant ID, version và provenance.
- [ ] Kiểm tra sự chính xác, độ mới, liên kết danh tính và bản ghi trùng.
- [ ] Kênh truyền có xác thực nguồn, quyền, mã hóa và chống replay khi thích hợp.
- [ ] Không đưa dữ liệu ngoài scope vào log, ticket, laptop hoặc kho phân tích.
- [ ] Staging/quarantine chỉ hoạt động khi hợp lệ, phân quyền hẹp và có TTL.
- [ ] Các đích sử dụng tiếp được duyệt theo purpose, không tự mở sang CRM/AI.
- [ ] Có cơ chế quyền truy cập, chỉnh sửa, hạn chế, phản đối, rút và xóa/giữ theo điều kiện.
- [ ] Hợp đồng với nguồn/vendor nêu cooperation, sự cố, retention và chuyển tiếp.
- [ ] Nơi lưu, region, backup và dữ liệu xuyên biên giới được xem xét khi liên quan.
- [ ] Có khả năng truy ngược một bản ghi từ request quyền đến source/batch.
- [ ] Có sự kiện/phiên bản đồng bộ thay đổi quyền và dữ liệu ở downstream.
- [ ] Có runbook cho nguồn không rõ, chứng cứ thiếu hoặc payload sai phạm vi.
- [ ] Có privacy risk assessment/hồ sơ tác động khi pháp luật hoặc rủi ro yêu cầu.
- [ ] Runtime monitoring phát hiện schema drift, bên nhận mới và sử dụng sai mục đích.
- [ ] Các ngoại lệ và điểm chưa rõ có owner, trạng thái và quyết định trước phát hành.
- [ ] Có test cross-tenant, unknown field, consent scope, vendor, restore và DSAR.

## 36. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi

1. Điểm khác nhau giữa thu trực tiếp và thu từ bên thứ ba là gì? Vì sao không thể chỉ kiểm tra form ở bên nhận?
2. Một hợp đồng giữa trường học và nền tảng có tự cho phép dùng danh sách học viên để quảng cáo không?
3. Điều 11 Luật 91/2025/QH15 yêu cầu gì về thu thập dữ liệu cá nhân, và có ngoại lệ theo luật không?
4. Tại sao cột `consent=true` không chứng minh đầy đủ quyền dùng dữ liệu?
5. Trong GDPR, Điều 14 khác Điều 13 ở khía cạnh nguồn dữ liệu như thế nào?
6. Khi Điều 14 GDPR áp dụng, mốc thời gian cơ bản và các tình huống liên lạc/cung cấp là gì?
7. Vì sao dữ liệu công khai trên website không tự có nghĩa được dùng để mua bán danh sách?
8. Phân biệt vai trò processor với controller độc lập ở một dịch vụ nhận dữ liệu từ trường.
9. Metadata provenance nào giúp tìm nguồn khi học viên hỏi “anh lấy số điện thoại ở đâu?”?
10. Một bản ghi đúng định dạng nhưng có điểm thi lỗi thời. Đây là lỗi gì?
11. Vì sao hạn chế trường trong schema tốt hơn nhận tất cả rồi xóa sau?
12. Quarantine có tự cho phép lưu dữ liệu không có điều kiện thu hợp lệ không?
13. Tại sao cần kiểm tra tenant khi nhập danh sách lớp từ hai trường?
14. Học viên rút đồng ý tiếp thị sau khi job đã xếp hàng. Cơ chế nào bảo vệ ở điểm dùng?
15. Cần xem gì khi dữ liệu đối tác được đưa vào AI hoặc feature store?
16. Vì sao xóa ở import table không đủ nếu warehouse và backup còn dữ liệu?
17. Có nên tự xóa chứng từ hợp lệ khi người dùng chỉ yêu cầu không gửi quảng cáo không?
18. Nêu ba rủi ro khi dùng data broker nhưng không kiểm chứng được nguồn ban đầu.
19. Làm sao thiết kế bằng chứng đúng mà không giữ toàn bộ hồ sơ cá nhân trong audit?
20. Khi hợp đồng với bên gửi kết thúc, những hệ thống và bên nhận nào phải được xem xét?

### Bài tập thực hành

Nền tảng A chuẩn bị nhận dữ liệu từ **hai trường đối tác**, một nhà khảo thí và một nhà cung cấp CRM. Các dữ liệu đề xuất gồm:

- Danh sách ghi danh với `externalStudentId`, tên, email, ngày sinh, số điện thoại;
- Điểm thi và mã chứng chỉ;
- Ghi chú tư vấn, có thể chứa thông tin sức khỏe;
- CRM lead với cột `consent=true` nhưng không có phiên bản thông báo;
- Một warehouse chứa mã giả danh liên kết tới hoạt động học.

Nhóm Marketing muốn chạy quảng cáo ngay, đội Data muốn nạp tất cả vào một kho để thử mô hình dự đoán, còn Product chỉ cần tạo tài khoản cho một khóa học.

Hãy:

1. Vẽ **sơ đồ nguồn → intake → kiểm tra → hệ thống đích**, chỉ rõ chiều dữ liệu và vai trò từng bên.
2. Lập bảng **source → data class → original purpose → receiving purpose → lawful assessment → owner**.
3. Phân biệt ba mục đích: vận hành khóa, kiểm chứng thành tích và quảng cáo/AI; chỉ ra những trường tối thiểu cho từng mục đích.
4. Nêu chứng cứ cần hỏi trường/CRM về nguồn, notice, consent hoặc điều kiện khác.
5. Thiết kế data contract chỉ cho phép trường phù hợp, chặn cột sức khỏe không được duyệt.
6. Lập quy trình identity mapping khi hai người dùng chung email hoặc một người có hai ID.
7. Vẽ workflow xử lý sửa email, rút đồng ý và yêu cầu xóa theo những đích liên quan.
8. Viết ít nhất **tám test cases**, bao gồm sai tenant, nguồn giả, mục đích quảng cáo, GDPR Article 14 khi áp dụng, batch trùng, dữ liệu nhạy cảm, vendor không phản hồi và restore.
9. Thiết kế chứng cứ provenance tối thiểu, thời hạn xử lý tệp nhập và audit.
10. Nêu điều kiện để **tiếp nhận trong phạm vi giới hạn**, **tạm dừng** hoặc **từ chối toàn bộ lô** khi chưa đủ bằng chứng.
11. Viết thông báo ngắn cho học viên giải thích vì sao nền tảng có dữ liệu của họ, cách liên hệ và phạm vi sử dụng.
12. Đề xuất một thay đổi *Privacy by Design* để ngăn trường hợp một nguồn mới tự động được dùng cho mọi consumer.

**Tiêu chí đánh giá:** Lời giải phải cho thấy **nguồn và mục đích được chứng minh, dữ liệu được giảm trước thu, chủ thể được thông tin và có cơ chế quyền, bên nhận có giới hạn rõ, việc xử lý tiếp theo được thực thi và có bằng chứng kiểm tra được**.

## 37. Ghi nhớ và nguồn tham khảo

- **Thu từ bên thứ ba vẫn là xử lý dữ liệu cá nhân.** Không thể lấy việc đã nhận tệp làm bằng chứng được phép sử dụng.
- **Hai chiều phải được đánh giá:** quyền chuyển của nguồn và quyền nhận/dùng tiếp của bên nhận.
- **Nguồn gốc, mục đích và vai trò quan trọng hơn nhãn “đối tác uy tín”.** Có hợp đồng chưa đủ để dùng cho mục đích mới.
- **Consent không tự mang theo quyền vô hạn.** Khi dựa trên consent, cần chứng cứ về mục đích, bên, thời điểm và trạng thái có hiệu lực.
- **Đối với Việt Nam, Điều 9, 11 và 15 Luật 91/2025/QH15 là điểm xuất phát quan trọng** để kiểm tra consent, thu thập và cung cấp dữ liệu.
- **Đối với GDPR, Điều 14 có nghĩa vụ thông tin đặc thù** khi không thu từ chủ thể, theo mốc và ngoại lệ được quy định.
- **Công khai không đồng nghĩa tự do tái sử dụng.** Data broker và dữ liệu nguồn công khai cần review độc lập.
- **Giảm dữ liệu ở nguồn và gắn provenance từ đầu** giúp giảm rủi ro chất lượng, chia sẻ và thực hiện quyền.
- **Quarantine không là giấy phép pháp lý; mã hóa không làm dữ liệu hết tính cá nhân.**
- **Kiểm chứng phải bao trùm downstream:** CRM, queue, analytics, AI, processor, backup và restore.

**Nguồn pháp lý và hướng dẫn để đối chiếu:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — đặc biệt Điều 9 (sự đồng ý), Điều 11 (thu thập, phân tích, tổng hợp), Điều 15 (cung cấp dữ liệu) và Điều 19 (trường hợp xử lý không cần đồng ý).
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — văn bản hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — đặc biệt Điều 5, 6, 9, 12–14, 26, 28, 30, 35 và Chương V.
4. [European Data Protection Board — Transparency guidelines](https://www.edpb.europa.eu/our-work-tools/general-guidance/gdpr-guidelines-recommendations-best-practices_en) — tra cứu hướng dẫn và văn bản chính thức có liên quan đến nghĩa vụ thông tin, tính công bằng và chia sẻ.
5. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro privacy theo hệ thống và vòng đời.

Đây là nội dung học tập/thiết kế, **không thay thế đánh giá pháp lý cho nguồn, hoạt động hoặc nhà cung cấp cụ thể**. Khi triển khai thật cần xác minh văn bản hiện hành, thẩm quyền các bên, điều kiện riêng cho nhóm dữ liệu và nghĩa vụ theo ngành.

Hãy tự hỏi trước khi bấm “Import”: **“Nếu ngày mai một học viên hỏi tại sao chúng ta có dữ liệu của họ, chúng ta có thể chứng minh nguồn, mục đích, điều kiện xử lý, người nhận và cách thực hiện quyền mà không phải đoán không?”**
