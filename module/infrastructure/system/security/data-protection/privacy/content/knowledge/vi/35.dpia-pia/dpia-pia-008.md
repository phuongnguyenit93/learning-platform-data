# Tham vấn các bên liên quan

Một nhóm sản phẩm muốn phân tích hành vi sử dụng để cá nhân hóa trải nghiệm. Đội kỹ thuật thấy giải pháp khả thi, nhưng bộ phận hỗ trợ nhận ra người dùng không hiểu dữ liệu được theo dõi trong bao lâu; bộ phận an ninh phát hiện thông tin sẽ đi qua nhà cung cấp mới; một nhóm người dùng lo dữ liệu bị dùng để xếp hạng họ mà không thể sửa kết quả sai. Nếu đánh giá tác động quyền riêng tư chỉ do người thiết kế tính năng thực hiện, nhiều hệ quả có thể bị bỏ qua.

**Tham vấn các bên liên quan** là quá trình chủ động tiếp nhận, kiểm chứng và phản hồi ý kiến của người có trách nhiệm, có chuyên môn hoặc có thể chịu ảnh hưởng từ hoạt động xử lý dữ liệu cá nhân. Trong chương **DPIA và PIA** thuộc học phần **Bảo vệ dữ liệu và quyền riêng tư** (`SECURITY_DATA_PROTECTION_PRIVACY`), tham vấn giúp đưa nguyên tắc **Privacy by Design** vào quyết định về mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ, xóa và kiểm soát rủi ro.

Sau bài học, bạn có thể:

1. Xác định những nhóm nên tham vấn trong PIA/DPIA và giá trị từ góc nhìn của từng nhóm.
2. Tổ chức hoạt động tham vấn an toàn, đúng thời điểm, có mục tiêu và phương pháp rõ ràng.
3. Thu thập bằng chứng về tác động thực tế đối với cá nhân, đặc biệt nhóm dễ bị ảnh hưởng.
4. Chuyển phản hồi thành rủi ro, phương án thiết kế, kiểm soát, người chịu trách nhiệm và bằng chứng kiểm thử.
5. Phân biệt tham vấn nội bộ, tham vấn người chịu ảnh hưởng và thủ tục với cơ quan có thẩm quyền khi pháp luật áp dụng yêu cầu.

## 1. Vì sao PIA/DPIA cần tham vấn?

**Privacy Impact Assessment (PIA)** và **Data Protection Impact Assessment (DPIA)** là các hình thức đánh giá có cấu trúc về hoạt động xử lý dữ liệu cá nhân, mức độ cần thiết, tương xứng, các tác động tới cá nhân và biện pháp kiểm soát. Tên gọi, tiêu chí bắt buộc, nội dung hồ sơ và nghĩa vụ pháp lý thay đổi tùy khu vực, loại dữ liệu và tổ chức. Bài này dùng **PIA/DPIA** như cách gọi chung cho công việc đánh giá, không giả định một mẫu hay một thời hạn pháp lý duy nhất.

Trong khi sơ đồ kiến trúc cho biết dữ liệu đi qua những đâu, tham vấn giúp trả lời:

- **Ai chịu tác động?** Có người, nhóm hoặc hoàn cảnh sử dụng nào chưa được nhóm thiết kế tính đến?
- **Họ có thể chịu tác động thế nào?** Lộ thông tin, mất quyền kiểm soát, bị theo dõi, phân loại sai, phân biệt đối xử, tổn hại tài chính hoặc an toàn?
- **Có phương án ít xâm phạm hơn không?** Thu ít trường hơn, xử lý trên thiết bị, dùng dữ liệu tổng hợp, giảm thời hạn lưu, giới hạn người nhận hoặc bỏ tính năng không cần thiết?
- **Kiểm soát có vận hành được không?** Người dùng thật có hiểu cách rút lựa chọn? Đội kỹ thuật có thể xóa dữ liệu ở cache và nhà cung cấp? Quyền truy cập có được kiểm thử?

Tham vấn thực chất khác với gửi tài liệu để xin chữ ký cuối dự án. Người được tham vấn cần hiểu phạm vi, có cơ hội nêu phản biện **trước khi quyết định khó đảo ngược**, và nhận được phản hồi về cách ý kiến của mình được xử lý.

**Tham vấn không thay thế trách nhiệm phê duyệt.** Số đông ủng hộ một tính năng không chứng minh mọi hoạt động xử lý đều hợp pháp hoặc ít rủi ro. Một cảnh báo có căn cứ từ nhóm ít người vẫn có thể quyết định việc cần thiết kế lại sản phẩm.

## 2. Xác định các bên liên quan

Hãy lập bản đồ người **quyết định**, **thiết kế/vận hành**, **đánh giá kiểm soát**, **nhận dữ liệu** và **chịu ảnh hưởng**. Không chỉ mời những người có trong sơ đồ tổ chức.

| Nhóm | Kiến thức hoặc góc nhìn | Vấn đề cần tham vấn |
|---|---|---|
| Chủ sản phẩm/nghiệp vụ | Mục đích, nhu cầu và các phương án triển khai. | Dữ liệu nào thật sự cần? Có lựa chọn ít xâm phạm hơn không? |
| Chủ sở hữu dữ liệu | Nguồn, phân loại, chất lượng và vòng đời dữ liệu. | Ai có quyền quyết định chia sẻ và xóa? |
| Kỹ thuật, kiến trúc, vận hành | API, luồng dữ liệu, cache, log, backup và giới hạn hệ thống. | Dữ liệu được sao chép ở đâu? Có thể thực thi kiểm soát không? |
| An ninh thông tin/IAM | Phân quyền, mã hóa, giám sát, kịch bản tấn công, ứng phó. | Những đường truy cập hoặc tiết lộ ngoài dự kiến là gì? |
| Privacy/DPO nếu có | Quyền của cá nhân, nguyên tắc xử lý, quản trị rủi ro. | Tác động riêng tư và biện pháp nào chưa được xem xét? |
| Pháp chế/tuân thủ | Luật theo thị trường, nghĩa vụ, hợp đồng và thủ tục. | Khi nào cần DPIA, tham vấn hoặc thông báo theo quy định? |
| Chăm sóc khách hàng, UX, nghiên cứu người dùng | Khiếu nại, hành vi thật, khả năng hiểu và tiếp cận. | Người dùng có hiểu và điều chỉnh lựa chọn được không? |
| Chủ thể dữ liệu hoặc đại diện phù hợp | Hậu quả trong đời sống, cảm nhận kiểm soát, kỳ vọng. | Dữ liệu và quyết định này ảnh hưởng họ ra sao? |
| Nhà cung cấp/bên xử lý dữ liệu | Dịch vụ bên ngoài, bên xử lý tiếp, dữ liệu lưu và giới hạn xóa. | Có bên nhận hoặc bản sao chưa được mô tả không? |
| Nhóm dễ bị ảnh hưởng hoặc tổ chức đại diện | Nguy cơ đặc thù theo độ tuổi, khả năng tiếp cận, quan hệ quyền lực. | Những tác động mà khảo sát chung có thể bỏ sót là gì? |

Không nhất thiết mời tất cả nhóm cho mọi hoạt động. Ưu tiên dựa trên **mức rủi ro**, **khả năng chịu tổn hại**, **trách nhiệm quyết định**, **khoảng trống thông tin** và **phạm vi chia sẻ**. Ghi rõ nhóm nào được mời, nhóm nào chưa đại diện, lý do và cách bù đắp khoảng trống bằng chứng.

### Người tham gia có thể có xung đột lợi ích

Nhà cung cấp có thể khẳng định dịch vụ của họ bảo mật, nhưng có động cơ thương mại để được lựa chọn. Nhóm phát triển có thể ưu tiên tiến độ; nhân viên có thể ngại phản đối công cụ giám sát do cấp quản lý đề xuất. Cần tách **ý kiến chuyên môn** khỏi **quyết định có thẩm quyền**, ghi vai trò người góp ý và tạo kênh phản hồi độc lập khi phù hợp.

## 3. Tham vấn ở thời điểm nào?

Tham vấn phải bắt đầu **khi còn thời gian để lựa chọn cách xử lý ít dữ liệu hơn**, rồi lặp lại tại các mốc thay đổi đáng kể.

```mermaid
flowchart LR
    A[Xác định mục đích] --> B[Tham vấn sớm: ai chịu tác động?]
    B --> C[Lập bản đồ dữ liệu và phương án]
    C --> D[Tham vấn chuyên môn và người dùng]
    D --> E[Đánh giá rủi ro, thiết kế kiểm soát]
    E --> F[Phản hồi và xử lý bất đồng]
    F --> G[Phê duyệt / thiết kế lại]
    G --> H[Thử nghiệm và giám sát]
    H -->|Thay đổi dữ liệu, mục đích hoặc rủi ro| B
```

| Mốc | Câu hỏi tham vấn | Đầu ra |
|---|---|---|
| Khởi tạo | Có thật sự cần xử lý? Ai chịu ảnh hưởng? | Mục đích, lựa chọn thay thế, nhóm chủ thể. |
| Thiết kế sơ bộ | Trường dữ liệu, bên nhận, luồng và thời hạn nào là cần thiết? | Sơ đồ xử lý, danh mục dữ liệu và giả thuyết rủi ro. |
| Trước quyết định quan trọng | Biện pháp giảm thiểu nào thực sự phù hợp? | Phản hồi, quyết định, rủi ro còn lại dự kiến. |
| Trước phát hành | Quyền truy cập, xóa dữ liệu, thông báo và khiếu nại đã được thử chưa? | Bằng chứng kiểm thử và điều kiện phát hành. |
| Trong vận hành | Khiếu nại, sự cố hoặc thay đổi nào khiến đánh giá cũ không còn đúng? | Bản cập nhật PIA/DPIA, chủ việc và kế hoạch rà soát. |

**Các thay đổi có thể cần tham vấn lại:** bổ sung mục đích, dữ liệu nhạy cảm, nhóm người dùng hoặc bên nhận; triển khai AI/hồ sơ hóa mới; thay nhà cung cấp hoặc quốc gia xử lý; kéo dài thời hạn lưu; thay cấu trúc quyền; xuất hiện sự cố hoặc phản ánh nghiêm trọng. Tần suất xem lại tùy mức độ thay đổi, nghĩa vụ và chính sách quản trị được duyệt.

## 4. Lập kế hoạch tham vấn

Một kế hoạch tham vấn cần ghi:

1. **Mục tiêu:** nhận diện tác động, so sánh phương án hay xác minh khả năng thực hiện biện pháp?
2. **Phạm vi:** tính năng, dữ liệu, người chịu ảnh hưởng, các luồng chia sẻ và phần chưa được đánh giá.
3. **Người tham gia:** vai trò, cách chọn đại diện, sự đa dạng nhóm, khả năng xung đột lợi ích.
4. **Phương pháp:** workshop, phỏng vấn, khảo sát, thử giao diện, rà soát tài liệu hoặc phản biện độc lập.
5. **Bảo vệ thông tin:** tài liệu cung cấp, dữ liệu nhận diện được phép chia sẻ, kênh, quyền xem và thời hạn lưu.
6. **Lịch và trách nhiệm:** ai điều phối, ghi ý kiến, quyết định, kiểm thử và trả lời người tham gia.
7. **Tiêu chí hoàn tất:** ý kiến nào phải được xử lý trước khi phát hành, rủi ro nào cần nâng cấp cấp duyệt.

Ví dụ kế hoạch cho tính năng đề xuất bài học:

| Hoạt động | Nhóm tham gia | Nội dung | Đầu ra |
|---|---|---|---|
| Workshop kỹ thuật | Product, Engineering, Data Owner, Security | Có thể đề xuất mà không thu vị trí/danh bạ không? | Sơ đồ dữ liệu và phương án tối thiểu. |
| Rà soát chính sách | Privacy/DPO, Legal | Mục đích, điều kiện xử lý, người dùng là trẻ nếu có, quyền. | Danh sách điều kiện và điểm còn thiếu. |
| Phỏng vấn người dùng | Nhóm người dùng đa dạng và đại diện hợp lệ khi cần | Có hiểu sử dụng dữ liệu và cách từ chối không? | Rủi ro trải nghiệm và minh bạch. |
| Đánh giá bên xử lý | Procurement, Security, Vendor Owner | SDK gửi trường nào, đến đâu và hỗ trợ xóa thế nào? | Hồ sơ nhà cung cấp và khoảng trống kiểm soát. |
| Họp quyết định | Chủ dự án, Privacy, Security | Các biện pháp đã có bằng chứng chưa? | Rủi ro còn lại, chủ việc và quyết định. |

Với nhóm khó tiếp cận, kế hoạch cần nêu rào cản và phương án thay thế. Tránh chỉ mời những người ủng hộ sản phẩm hoặc thành viên dễ liên hệ rồi khẳng định mẫu đó đại diện cho toàn bộ người dùng.

## 5. Chọn phương pháp tham vấn

| Phương pháp | Điểm mạnh | Hạn chế cần kiểm soát |
|---|---|---|
| Phỏng vấn bán cấu trúc | Phát hiện tác động riêng tư chưa dự đoán được. | Câu hỏi dễ dẫn dắt; dữ liệu phản hồi có thể nhạy cảm. |
| Workshop đa chức năng | Tìm điểm rủi ro giữa hệ thống và phân chia trách nhiệm. | Một nhóm hoặc cấp quản lý có thể áp đảo. |
| Khảo sát | Tiếp cận nhiều người và xem xu hướng hiểu biết. | Mẫu tự chọn chưa chắc đại diện; câu hỏi đóng dễ bỏ sót hậu quả. |
| Thử nghiệm giao diện | Kiểm tra trực tiếp việc hiểu và thay đổi lựa chọn. | Cần bối cảnh thực và người tham gia đa dạng. |
| Rà soát kiến trúc/threat modeling | Phát hiện rủi ro qua API, IAM, log, cache, bên xử lý. | Có thể tập trung quá nhiều vào bảo mật, bỏ qua hệ quả xã hội. |
| Phản biện độc lập | Giảm thiên lệch khi dự án có lợi ích xung đột hoặc rủi ro lớn. | Phải cung cấp đủ bằng chứng và nói rõ giới hạn rà soát. |
| Tham vấn có hỗ trợ tiếp cận | Thu ý kiến từ nhóm ít được đại diện. | Cần ngôn ngữ, hình thức và đại diện phù hợp bối cảnh. |

Nên đặt câu hỏi mở như **“Nếu dữ liệu này hiện trên màn hình khóa, điều gì có thể xảy ra?”** thay vì **“Bạn có đồng ý thông báo này an toàn không?”**. Trình bày phương án thật: không triển khai, dùng dữ liệu tổng hợp, xử lý cục bộ, thu ít hơn hoặc giới hạn thời hạn lưu; không chỉ hỏi người tham gia có chấp nhận phương án duy nhất không.

## 6. Tham vấn người chịu ảnh hưởng một cách an toàn

Những người chịu tác động không nhất thiết hiểu thuật ngữ “DPIA”, nhưng họ hiểu tình huống sử dụng: thiết bị dùng chung, bị theo dõi ngoài giờ làm, không thể từ chối thu thập, kết quả dự đoán sai hoặc khó xóa tài khoản. Hãy mô tả **bằng ví dụ đời thường**, giải thích rủi ro và lựa chọn thay vì đưa cả đặc tả kỹ thuật.

Trước khi lấy ý kiến, cần cho người tham gia biết:

- Ai tổ chức, mục đích tham vấn và các thông tin được thu trong quá trình này.
- Việc tham gia có tự nguyện không, cách bỏ qua câu hỏi hoặc rút lui khi phù hợp.
- Có ghi âm/ghi hình không, ai xem phản hồi, có công bố câu trích dẫn hay định danh không.
- Dữ liệu phản hồi được giữ trong bao lâu, kênh hỏi thêm và quyền liên quan theo quy định áp dụng.
- Kết quả góp ý có thể được sử dụng để quyết định thế nào; không hứa mọi ý kiến đều được chấp nhận.

**Đồng ý tham gia phỏng vấn không đồng nghĩa đồng ý cho sản phẩm thu thập dữ liệu vì mục đích đang đánh giá.** Mục đích và điều kiện xử lý của hoạt động nghiên cứu và tính năng sản phẩm phải được xác định riêng.

### Cân nhắc các nhóm dễ bị ảnh hưởng

Với **trẻ em**, cách tham gia phải phù hợp độ tuổi, năng lực, lợi ích của trẻ và yêu cầu đối với người đại diện hợp lệ theo pháp luật áp dụng. Tránh yêu cầu trẻ kể trải nghiệm nhạy cảm chỉ để thu lời trích dẫn.

Với **người lao động**, khảo sát về công cụ giám sát do cấp quản lý tổ chức dễ khiến nhân viên ngại phản đối. Cần cân nhắc kênh độc lập, hạn chế định danh phản hồi và ngăn kết quả bị dùng cho đánh giá hiệu suất.

Với **người khuyết tật, người ít tiếp cận công nghệ hoặc nhóm có rào cản ngôn ngữ**, phải lựa chọn cách trình bày dễ hiểu và hỗ trợ cần thiết. Nếu không tham vấn trực tiếp được, ghi giới hạn và có thể dùng nghiên cứu thứ cấp, chuyên gia, tổ chức đại diện hoặc thử nghiệm bổ sung.

### Nếu không thể tham vấn trực tiếp

Có trường hợp cần giữ kín một phần cơ chế chống gian lận, không thể tuyển mẫu phù hợp hoặc việc hỏi có thể gây thêm nguy cơ. Khi đó, ghi **lý do cụ thể**, phê duyệt ngoại lệ nếu quy trình yêu cầu, dùng nguồn bằng chứng thay thế có chất lượng, ghi rõ giới hạn và đặt mốc xem xét lại. **Không diễn giải “không có ý kiến” thành “đã đồng thuận”.**

## 7. Bộ câu hỏi tham vấn theo rủi ro

| Chủ đề | Câu hỏi | Bằng chứng cần xem |
|---|---|---|
| Mục đích | Nếu không có trường dữ liệu này, chức năng còn hoạt động được không? | Kịch bản nghiệp vụ và phương án thay thế. |
| Giảm thu thập | Có thể dùng nhóm tuổi, dữ liệu tổng hợp hoặc xử lý trên thiết bị? | Schema, SDK, truy vấn và dữ liệu thử. |
| Minh bạch | Người dùng có hiểu mục đích và người nhận không? | Mẫu thông báo và kết quả kiểm thử hiểu biết. |
| Quyền cá nhân | Có thể truy cập, sửa, xóa, phản đối/rút lựa chọn khi áp dụng không? | Giao diện, API và quy trình xử lý yêu cầu. |
| Phân quyền | Ai xem được dữ liệu từng người? Kiểm tra vai trò đã đủ chưa? | Quyền cấp đối tượng, log và negative tests. |
| Bên thứ ba | Ai nhận dữ liệu; họ được dùng tiếp cho mục đích nào? | Hợp đồng, danh mục bên nhận, luồng mạng. |
| Lưu giữ | Dữ liệu nằm trong backup, queue, cache, analytics bao lâu? | Retention, thử nghiệm xóa và khôi phục. |
| AI/hồ sơ hóa | Kết quả sai có thể gây thiệt hại hoặc bất công ra sao? | Đánh giá mô hình, đường khiếu nại, giám sát con người. |
| Tác động ngoài dự kiến | Trường hợp xấu có thể xảy ra trong đời sống là gì? | Kịch bản và phản hồi người dùng. |
| Vận hành | Ai kiểm tra biện pháp vẫn còn hiệu lực sau khi phát hành? | SLA, giám sát, báo cáo lỗi và chủ việc. |

Không bắt người tham gia tiết lộ bệnh án, điều kiện gia đình, tài khoản thật hoặc trải nghiệm gây tổn thương nếu chỉ cần tình huống giả lập để đánh giá.

## 8. Ghi nhận và phản hồi ý kiến có thể kiểm toán

PIA/DPIA không nên chỉ ghi “đã tham vấn”. Cần lưu tối thiểu **mã ý kiến**, nhóm tham gia và tư cách phản hồi, thời điểm, phương pháp, bản thiết kế được xem, rủi ro liên quan, quyết định, lý do, người thực hiện, bằng chứng kiểm chứng và trạng thái.

| Mã | Nguồn | Ý kiến | Mã rủi ro | Hướng xử lý | Trạng thái |
|---|---|---|---|---|---|
| `F-01` | Người dùng thử | Push chứa thông tin nhạy cảm bị lộ trên màn hình khóa. | `R-03` | Chuyển sang thông báo chung, xem chi tiết sau xác thực. | Chấp nhận, chờ kiểm thử. |
| `F-02` | Đội phân tích | Muốn lưu lịch sử hành vi lâu hơn để đo hiệu quả. | `R-07` | Thử chỉ số tổng hợp và thời hạn ngắn hơn. | Cần kiểm chứng. |
| `F-03` | Nhà cung cấp | Chưa hỗ trợ xóa log trong thời hạn được đề xuất. | `R-09` | Đánh giá thay nhà cung cấp hoặc thay luồng dữ liệu. | Đang mở. |

Mẫu cấu trúc dữ liệu *minh họa cho tổ chức tự thiết kế*:

```yaml
consultation_id: PIA-CONSULT-014
assessment_ref: PIA-2026-017
design_version: 3
participant_group: affected_users
method: moderated_usability_test
feedback_id: F-01
issue: lock_screen_preview_exposes_context
risk_ref: R-03
proposal: neutral_push_and_authenticated_detail
owner_role: mobile_product_owner
decision: accepted
decision_reason: reduces_unnecessary_disclosure
evidence_required: lock_screen_privacy_test
status: awaiting_verification
```

Nên tách danh tính người tham gia khỏi bản tổng hợp khi có thể; không đưa phỏng vấn nguyên văn vào ticket, tài liệu dùng rộng hoặc kho mã nguồn. **Chấp nhận một biện pháp chưa có nghĩa biện pháp đã được thực thi hoặc kiểm thử thành công.**

### Biến phản hồi thành một quyết định rõ ràng

```mermaid
flowchart LR
    A[Ý kiến và nguồn bằng chứng] --> B[Liên kết rủi ro/cơ hội]
    B --> C[Kiểm chứng tác động và nguyên nhân]
    C --> D[So sánh các biện pháp]
    D --> E[Quyết định có lý do]
    E --> F[Giao chủ việc và kiểm thử]
    F --> G[Đánh giá rủi ro còn lại]
    G --> H[Phản hồi kết quả phù hợp]
```

Nếu **bác bỏ** góp ý, ghi căn cứ có thể kiểm chứng: ví dụ đề xuất không đáp ứng mục đích bắt buộc, dữ kiện khác cho thấy đánh giá ban đầu không chính xác, hoặc đã có biện pháp tương đương đáp ứng đầy đủ rủi ro. “Không phù hợp” mà không giải thích là hồ sơ khó kiểm toán. Nếu **tiếp nhận** góp ý nhưng chưa hoàn thành việc sửa, giữ rủi ro ở trạng thái chưa đóng.

## 9. Từ phản hồi đến sổ rủi ro PIA/DPIA

Đánh giá tác động cần tập trung vào **rủi ro đối với quyền và lợi ích của cá nhân**, không chỉ rủi ro tài chính, hình ảnh hay chế tài đối với tổ chức. Hậu quả có thể là mất quyền kiểm soát, tiết lộ đời sống riêng tư, bị giám sát quá mức, mất cơ hội, bị phân biệt đối xử hoặc nguy cơ an toàn cá nhân.

Một cách nối phản hồi với risk register:

| Trường | Ví dụ |
|---|---|
| Mã rủi ro | `R-03: location-sharing-exposure` |
| Chủ thể bị ảnh hưởng | Người dùng chia sẻ thiết bị hoặc gặp tình huống không an toàn trong gia đình |
| Nguyên nhân | Chia sẻ vị trí được bật mặc định, không có giới hạn người xem và thời hạn |
| Hậu quả | Lộ hành trình, mất quyền kiểm soát và nguy cơ bị theo dõi |
| Bằng chứng tham vấn | `F-07`: người dùng không nhận ra đang chia sẻ liên tục |
| Phương án | Bỏ vị trí liên tục nếu không cần; nếu cần, mặc định tắt và giới hạn người nhận/thời hạn |
| Chủ sở hữu kiểm soát | Chủ sản phẩm và kỹ sư phân quyền |
| Kiểm chứng | Test mặc định, thử thu hồi, test API trái quyền, kiểm tra log và cache |
| Rủi ro còn lại | Đánh giá lại sau thử nghiệm, không tự giảm chỉ nhờ cam kết thực hiện |

### Phân biệt giả thuyết, bằng chứng và kết luận

- **Ý kiến chưa được kiểm chứng:** “Người dùng có thể vô tình chia sẻ vị trí khi không muốn”. Cần ghi là nguy cơ cần khảo sát và thử giao diện.
- **Bằng chứng tái hiện:** thử nghiệm cho thấy luồng chia sẻ vẫn mở sau khi người dùng tắt lựa chọn. Đây là cơ sở rõ hơn để nâng mức rủi ro và sửa lỗi.
- **Cam kết kiểm soát:** “Sẽ thêm phân quyền”. Chưa phải bằng chứng rủi ro đã giảm.
- **Bằng chứng hoàn thành:** kiểm thử truy cập đối tượng, thử thu hồi và bản ghi cấu hình được duyệt xác nhận kiểm soát hoạt động.
- **Rủi ro còn lại:** ngay sau khi kiểm soát đạt, vẫn có khả năng người dùng bị lộ dữ liệu do thiết bị dùng chung hoặc bên nhận chụp lại màn hình; phải đánh giá phần này riêng.

Khi một ý kiến làm thay đổi **mục đích, dữ liệu cần thu, bên nhận, thời hạn lưu hoặc quyền thực hiện của chủ thể**, cập nhật toàn bộ sơ đồ xử lý và tài liệu liên quan; không chỉ sửa một ô trong bảng rủi ro.

## 10. Xử lý bất đồng, xung đột lợi ích và phản hồi trái chiều

Nhóm kinh doanh có thể muốn phân tích chi tiết, nhóm an ninh cần log điều tra, người dùng lo bị theo dõi, kỹ sư muốn triển khai nhanh. Tham vấn giúp đặt từng lập luận cạnh **mục đích, yêu cầu pháp lý, tác động, bằng chứng và phương án thay thế**.

Quy trình xử lý bất đồng:

1. **Phát biểu thành câu hỏi có thể kiểm chứng:** “Cần GPS liên tục” trở thành “Có chỉ số nghiệp vụ nào không thể đạt nếu chỉ dùng khu vực tổng hợp hay xác nhận tại thời điểm?”.
2. **Liệt kê phương án thật:** không thực hiện, giảm thu thập, xử lý cục bộ, hạn chế chia sẻ hoặc lưu ngắn hơn.
3. **Tách giới hạn bắt buộc và mong muốn:** lợi ích thương mại không tự xóa bỏ yêu cầu về quyền và điều kiện xử lý.
4. **Ghi lập luận các bên:** gồm góc nhìn thiểu số, điều chưa rõ, tính đại diện của mẫu và kiểm chứng còn thiếu.
5. **Nâng cấp theo thẩm quyền:** người có quyền phê duyệt quyết định dựa trên đánh giá rủi ro còn lại, tham vấn privacy/legal khi cần.
6. **Giải thích quyết định:** phản hồi cho người đã tham gia ở mức phù hợp, không tiết lộ dữ liệu của người khác.

Không coi **sự im lặng** là đồng thuận. Một nhóm chưa phản hồi cần được đánh dấu “chưa có ý kiến” và đánh giá xem có cần bổ sung trước khi quyết định. Không biến phiếu khảo sát thành một cơ chế hợp thức hóa hoạt động xử lý trái nguyên tắc hoặc pháp luật áp dụng.

**Ví dụ bất đồng:** Product muốn giữ toàn bộ nội dung cuộc trò chuyện người dùng “để cải thiện AI”. Privacy đề xuất dùng dữ liệu thử nghiệm tổng hợp và các phản hồi đã loại bỏ thông tin cá nhân. Cách ra quyết định tốt là xác định chất lượng mô hình bị ảnh hưởng thế nào, có mục đích/điều kiện xử lý phù hợp không, người dùng được giải thích và kiểm soát ra sao, bản ghi và nhà cung cấp có thể xóa dữ liệu không. Nếu chưa giải đáp được, chưa nên coi rủi ro đã được chấp nhận.

## 11. Tham vấn cơ quan có thẩm quyền khác gì tham vấn stakeholder?

Cần phân biệt **tham vấn dự án** với **tham vấn trước, đăng ký, nộp hồ sơ hoặc xin ý kiến cơ quan có thẩm quyền** theo pháp luật cụ thể.

Tùy quốc gia, vai trò bên kiểm soát/bên xử lý, loại dữ liệu, phạm vi hoạt động và mức rủi ro còn lại, tổ chức có thể phải thực hiện DPIA, lưu giữ hoặc nộp đánh giá, và trong những trường hợp nhất định phải trao đổi/tham vấn cơ quan có thẩm quyền trước khi xử lý. Không có một thủ tục và mốc thời gian duy nhất áp dụng cho mọi nơi.

Người phụ trách quyền riêng tư/pháp chế cần làm rõ:

- Chế độ pháp lý nào áp dụng với dữ liệu, chủ thể, bên nhận và khu vực xử lý?
- Tổ chức đóng vai trò nào trong từng hoạt động xử lý?
- Có điều kiện kích hoạt một thủ tục tham vấn cơ quan, thông báo hoặc lưu hồ sơ không?
- Thủ tục yêu cầu những nội dung, mẫu, thời hạn, cơ sở xác định mốc và người ký nào?
- Rủi ro còn lại, ý kiến chưa xử lý và giới hạn bằng chứng nào phải thể hiện?
- Ai tiếp nhận phản hồi của cơ quan và cập nhật biện pháp, quyết định, thời điểm triển khai?

Tham vấn nhà tư vấn độc lập hoặc tổ chức xã hội **không thay thế thủ tục pháp lý bắt buộc**; ngược lại, ý kiến của cơ quan cũng không tự thực hiện các biện pháp kiểm soát kỹ thuật. Phải lưu rõ tài liệu, quyết định và người chịu trách nhiệm.

## 12. Bảo vệ quyền riêng tư của chính người tham vấn

Hoạt động tham vấn có thể tạo ra **dữ liệu cá nhân mới**: danh sách người tham gia, phản hồi về bệnh án, vị trí, khó khăn gia đình, thông tin người lao động, ghi âm hoặc bản khảo sát. Phải áp dụng mục đích xác định, giảm dữ liệu, phân quyền và lưu giữ giới hạn cho chính hoạt động này.

| Rủi ro trong tham vấn | Biện pháp phù hợp |
|---|---|
| Danh sách người tham gia tiết lộ họ thuộc nhóm dễ bị ảnh hưởng. | Dùng mã tham gia, hạn chế danh sách định danh, không công khai nhóm cá nhân. |
| Phỏng vấn ghi nhiều chi tiết đời sống riêng. | Dùng kịch bản giả lập, cho phép bỏ qua câu hỏi, lược danh tính trong tổng hợp. |
| Công cụ khảo sát ngoài tổ chức tự thu IP, mã thiết bị, câu trả lời. | Đánh giá nhà cung cấp, trường dữ liệu, bên nhận, nơi lưu và thời hạn. |
| Biên bản hoặc ghi âm được chia sẻ rộng. | Nêu trước điều kiện ghi âm theo yêu cầu áp dụng, phân quyền, dùng bản tóm tắt tối thiểu. |
| Nhân viên lo bị đánh giá vì nêu bất đồng. | Tách định danh khỏi phân tích, dùng kênh độc lập hoặc bảo mật phù hợp. |
| Lưu bản thô vô thời hạn sau khi PIA kết thúc. | Đặt retention theo mục đích và quy định; xóa hoặc giảm khả năng nhận dạng khi hết cần. |

Không trích nguyên văn câu chuyện có thể nhận dạng trong báo cáo phân phối rộng. Nếu cần minh chứng trường hợp thực tế, phải đánh giá khả năng tái nhận dạng, lược chi tiết và giới hạn người xem.

## 13. Tình huống thực hành: ứng dụng điểm danh bằng vị trí

**Bối cảnh:** một nền tảng học tập đề xuất điểm danh học sinh qua vị trí GPS trên điện thoại. Nhóm sản phẩm muốn giảm thao tác thủ công, đồng thời định thu tọa độ 5 phút một lần để phân tích thời gian di chuyển và cho người đại diện theo dõi hành trình.

### Bước 1 — Xác định người chịu ảnh hưởng và chuyên gia

- **Học sinh và người đại diện hợp lệ:** nguy cơ giám sát ngoài giờ học, thiết bị dùng chung, trường hợp không có điện thoại, hậu quả khi vị trí bị lộ.
- **Giáo viên và trường học:** yêu cầu điểm danh, xử lý học sinh đến muộn và sửa điểm danh sai.
- **Privacy/legal:** điều kiện xử lý dữ liệu trẻ em và mối quan hệ giữa nhà trường, nhà cung cấp, người đại diện.
- **Kỹ thuật/bảo mật:** độ chính xác GPS, API, quyền truy cập, log, SDK và cách ngừng thu thập.
- **Nhà cung cấp bản đồ hoặc thiết bị nếu có:** dữ liệu rời máy, lưu ở đâu, có tái sử dụng hoặc hỗ trợ xóa không.

### Bước 2 — Đặt câu hỏi trung lập

“Điểm danh cần biết trẻ có mặt tại lớp trong một thời điểm hay cần hành trình liên tục?”; “Nếu GPS sai hoặc hết pin, học sinh có bị đánh dấu vắng và cách sửa thế nào?”; “Có thể dùng điểm danh của giáo viên, mã lớp hoặc thiết bị của trường mà không thu GPS không?”; “Ai được xem vị trí, trong bao lâu và bằng cách nào có thể thu hồi?”

### Bước 3 — Đối chiếu phản hồi với biện pháp

| Phản hồi/rủi ro | Phương án | Bằng chứng cần có |
|---|---|---|
| Học sinh không có điện thoại hoặc GPS sai. | Kênh điểm danh thay thế và sửa kết quả. | Thử trên thiết bị, mạng và hoàn cảnh đa dạng. |
| Theo dõi liên tục không cần để xác nhận có mặt. | Bỏ thu vị trí theo chu kỳ, cân nhắc giải pháp không dùng GPS. | Kiểm tra mã, SDK, dữ liệu gửi và log. |
| Người có quyền xem vị trí quá rộng. | Không xây chức năng theo dõi liên tục hoặc giới hạn chính sách theo quan hệ và mục đích. | Kiểm thử quyền đối tượng và lịch sử truy cập. |
| SDK vị trí lưu dữ liệu ngoài phạm vi. | Thay SDK, hạn chế trường dữ liệu hoặc không tích hợp. | Hồ sơ nhà cung cấp và kiểm tra lưu lượng. |
| Học sinh không sửa được điểm danh sai. | Luồng yêu cầu sửa, người duyệt, phản hồi có bằng chứng. | Kiểm thử với học sinh và giáo viên. |

### Bước 4 — Ghi quyết định

Giả sử sau tham vấn, nhóm quyết định **không triển khai thu GPS liên tục**, chuyển sang điểm danh tại lớp bằng phương án ít dữ liệu hơn. Hồ sơ PIA/DPIA cần ghi: phương án xem xét, nguồn góp ý, lý do, điều kiện xử lý của giải pháp mới, biện pháp còn phải thực hiện, chủ việc, kết quả kiểm chứng và rủi ro còn lại.

**Bài học:** tham vấn hiệu quả có thể dẫn đến **bỏ hẳn hoạt động xử lý không cần thiết**, không chỉ thêm một lớp mã hóa cho việc thu thập quá mức.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ hỏi nhóm phát triển. | Bỏ sót tác động đời sống và rủi ro của bên nhận. | Lập bản đồ người chịu ảnh hưởng và chuyên môn độc lập. |
| Hỏi sau khi ký hợp đồng hoặc phát hành. | Không còn không gian thay đổi thiết kế. | Tham vấn từ xác định mục đích và trước mốc quyết định. |
| Coi tỷ lệ đồng ý cao là căn cứ duy nhất. | Che khuất tổn hại nghiêm trọng của nhóm ít người. | Đánh giá hậu quả, tính đại diện và các nghĩa vụ riêng. |
| Nhầm tham gia khảo sát với sự đồng ý xử lý dữ liệu. | Mục đích và điều kiện xử lý sai. | Tách tham vấn khỏi hành vi xử lý của sản phẩm. |
| Chỉ ghi “đã tham vấn”. | Không truy xuất được lập luận và trách nhiệm. | Gắn feedback ID, risk ID, quyết định, chủ việc và test. |
| Chấp nhận biện pháp nhưng không kiểm thử. | Rủi ro trên giấy đã giảm, thực tế vẫn tồn tại. | Để trạng thái mở tới khi có bằng chứng hiệu quả. |
| Thu nhiều dữ liệu nhạy cảm khi phỏng vấn. | Chính PIA tạo thêm nguy cơ riêng tư. | Giảm câu hỏi, dùng mã, giới hạn quyền xem và thời hạn. |
| Không phản hồi cho người tham gia. | Mất niềm tin và bỏ lỡ phát hiện chưa xử lý. | Trả lời kết quả theo phạm vi phù hợp và tiếp nhận góp ý sau đó. |

## 15. Đo chất lượng tham vấn

Không thể đánh giá tham vấn chỉ bằng số buổi họp hoặc tỷ lệ phiếu trả lời. Các chỉ báo hữu ích gồm:

- **Độ bao phủ:** nhóm chịu ảnh hưởng, chuyên môn, bên nhận và nhà cung cấp quan trọng đã được tham gia đến đâu?
- **Tính kịp thời:** ý kiến có đến trước mốc kiến trúc/hợp đồng/phát hành khó đảo ngược?
- **Chất lượng bằng chứng:** có thử nghiệm, tình huống và dữ kiện hay chỉ xác nhận chung?
- **Tỷ lệ ý kiến được xử lý có lý do:** phản hồi được chấp nhận, bác bỏ, cần thêm kiểm chứng hay chưa quyết định?
- **Hiệu quả giảm rủi ro:** biện pháp nào đã triển khai và có bằng chứng; còn sự cố hay khiếu nại liên quan sau phát hành?
- **Tính an toàn và tiếp cận:** người tham gia có cơ hội phản hồi độc lập, dễ hiểu và không bị ép tiết lộ thông tin không cần?
- **Khả năng cập nhật:** khi mục đích, dữ liệu, đối tác hoặc rủi ro đổi, kế hoạch tham vấn có được mở lại không?

Mục tiêu là **quyết định có thể giải thích và kiểm chứng**, không phải đạt tỷ lệ “đồng thuận” cao nhất.

## 16. Checklist trước khi ký duyệt PIA/DPIA

- [ ] Hoạt động xử lý, mục đích, dữ liệu, nhóm chủ thể và các bên nhận đã được xác định rõ.
- [ ] Có danh sách stakeholder, lý do chọn, nhóm thiếu đại diện và cách xử lý khoảng trống.
- [ ] Nhóm privacy/DPO nếu có, pháp chế, an ninh, chủ dữ liệu, kỹ thuật và người chịu ảnh hưởng được tham vấn tương xứng với rủi ro.
- [ ] Ý kiến được nhận khi còn có thể điều chỉnh thiết kế, giảm dữ liệu hoặc thay nhà cung cấp.
- [ ] Câu hỏi trung lập; người tham gia hiểu các phương án và cách phản hồi.
- [ ] Đã xem xét yêu cầu tham gia an toàn, phù hợp lứa tuổi, khả năng tiếp cận và quan hệ quyền lực.
- [ ] Chính hoạt động tham vấn có mục đích, phân quyền, thời hạn lưu và quy trình bảo vệ dữ liệu người tham gia.
- [ ] Mỗi ý kiến có nguồn, mã, liên kết rủi ro, quyết định, lý do, chủ việc và bằng chứng.
- [ ] Không coi sự im lặng hoặc mẫu khảo sát tiện lợi là bằng chứng mọi người đồng ý.
- [ ] Biện pháp giảm thiểu đã được **thực thi và kiểm chứng**, không chỉ mô tả trên giấy.
- [ ] Bất đồng, giới hạn bằng chứng và rủi ro còn lại được đưa đến người có thẩm quyền.
- [ ] Đã xem xét nghĩa vụ tham vấn/trao đổi với cơ quan có thẩm quyền theo quy định áp dụng.
- [ ] Có cơ chế phản hồi cho người tham gia và nhận phản ánh sau triển khai.
- [ ] Có kế hoạch rà soát lại khi dữ liệu, mục đích, đối tượng, nhà cung cấp hoặc tác động thay đổi.

### Câu hỏi tự kiểm tra

1. Vì sao chỉ có ý kiến đội kỹ thuật và chủ sản phẩm chưa đủ cho một PIA/DPIA?
2. Làm cách nào để nhân viên phản đối hệ thống giám sát mà không bị áp lực từ cấp quản lý?
3. Trong trường hợp nào phản hồi của nhóm ít người quan trọng hơn tỷ lệ hài lòng chung?
4. Khi không thể tham vấn người chịu ảnh hưởng trực tiếp, phải ghi những giới hạn và bằng chứng thay thế nào?
5. Phân biệt “đã tham vấn”, “đã quyết định” và “biện pháp giảm rủi ro đã được kiểm chứng”.
6. Vì sao danh tính và câu trả lời của người tham gia cũng cần được bảo vệ trong quá trình đánh giá?

Tham vấn các bên liên quan biến PIA/DPIA thành **quy trình học hỏi và ra quyết định có trách nhiệm**. Thực hiện tốt nghĩa là mời đúng người, hỏi đúng vấn đề, tiếp nhận phản hồi trái chiều, giảm tối đa dữ liệu không cần thiết trong cả sản phẩm lẫn quá trình tham vấn, rồi liên kết mỗi nhận định với quyết định, kiểm soát và bằng chứng. Cách làm này giúp bảo vệ quyền của chủ thể dữ liệu từ thiết kế đến vận hành và khi hoạt động xử lý thay đổi.
