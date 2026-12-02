# Tỷ lệ dữ liệu có mục đích rõ ràng

Một ứng dụng đặt hàng thu email để gửi xác nhận giao dịch, số điện thoại để hỗ trợ giao hàng và lịch sử thao tác để xử lý lỗi. Theo thời gian, sản phẩm bổ sung SDK phân tích, dữ liệu xuất cho đối tác và các trường mới trong API. Nhóm phát triển có thể vẫn giải thích được mục đích của vài trường quan trọng, nhưng không ai chắc một số định danh thiết bị và sự kiện hành vi được thu để làm gì, ai sử dụng hoặc khi nào phải xóa. Nếu không đo lường, việc “chỉ xử lý dữ liệu cho mục đích xác định” dễ trở thành cam kết khó kiểm chứng.

**Tỷ lệ dữ liệu có mục đích rõ ràng** là một chỉ số quản trị cho biết trong phạm vi đã chọn, bao nhiêu **đơn vị sử dụng dữ liệu cá nhân** có mục đích xử lý được mô tả cụ thể, có người chịu trách nhiệm và được xác nhận phù hợp với cách dữ liệu thực tế đang được sử dụng. Chỉ số giúp tìm những điểm còn mơ hồ trong danh mục dữ liệu, ưu tiên rà soát hoạt động xử lý và theo dõi hiệu quả cải tiến.

Trong chương **Đo lường và cải tiến** của học phần **Bảo vệ dữ liệu và quyền riêng tư** (`SECURITY_DATA_PROTECTION_PRIVACY`), KPI này liên kết trực tiếp với **giới hạn mục đích**, **giảm thiểu dữ liệu**, thông báo minh bạch, quản lý chia sẻ, lưu giữ/xóa, quyền chủ thể dữ liệu, **Privacy by Design** và PIA/DPIA. Một tỷ lệ cao là tín hiệu hữu ích về năng lực quản trị, **không tự chứng minh mọi hoạt động xử lý là hợp pháp, cần thiết hoặc an toàn**.

Sau bài học, người học có thể:

1. Định nghĩa chỉ số và lựa chọn đơn vị đo, mẫu số, tử số có thể kiểm toán.
2. Phân biệt mục đích “đã ghi” với mục đích **rõ ràng, đã được xác minh và còn hiệu lực**.
3. Tính KPI bằng ví dụ, kể cả dữ liệu không rõ nguồn, xử lý nhiều mục đích và luồng bên thứ ba.
4. Thiết kế danh mục dữ liệu, bộ quy tắc kiểm tra, dashboard và cơ chế xác minh bằng chứng.
5. Diễn giải đúng giới hạn của số liệu và triển khai vòng cải tiến liên tục.

## 1. Vì sao phải đo mức độ rõ ràng của mục đích?

Một mục đích rõ ràng giúp trả lời những câu hỏi vận hành quan trọng:

- **Thu thập:** trường dữ liệu này có thật sự cần cho chức năng đã xác định không?
- **Sử dụng:** dịch vụ nào được phép dùng trường đó và cho tác vụ cụ thể nào?
- **Chia sẻ:** một API, SDK, nhà cung cấp hay đối tác có nhận dữ liệu để làm đúng mục đích đã xác định không?
- **Minh bạch:** nội dung giải thích cho người dùng có phản ánh cách xử lý đang diễn ra không?
- **Lưu giữ:** khi mục đích kết thúc, hệ thống có thể biết nên xóa, ẩn danh hóa hoặc áp dụng ngoại lệ lưu giữ hợp lệ ra sao không?
- **Thực hiện quyền:** khi người dùng phản đối hoặc thay đổi lựa chọn trong trường hợp áp dụng, có biết luồng nào cần dừng/cập nhật không?
- **Đánh giá tác động:** có đủ thông tin để phân tích sự cần thiết, tính tương xứng và rủi ro đối với cá nhân không?

Ví dụ, trường `device_id` trong một SDK có thể được giải thích chung là “phục vụ hoạt động ứng dụng”. Cách nói này không đủ giúp nhóm kiểm toán biết nó cần cho phát hiện lỗi, phân tích hiệu năng, quảng cáo theo hành vi hay liên kết hoạt động trên nhiều ứng dụng. **Nếu mục đích mơ hồ, các kiểm soát đi kèm cũng khó được đặt đúng**.

### KPI đo điều gì, không đo điều gì?

| Chỉ số có thể phản ánh | Chỉ số không tự chứng minh |
|---|---|
| Mức bao phủ của việc gắn mục đích có thể kiểm tra cho các luồng dùng dữ liệu cá nhân. | Có căn cứ/điều kiện xử lý hợp lệ cho từng mục đích theo luật áp dụng. |
| Tính đầy đủ và còn hiệu lực của hồ sơ mục đích, owner, bằng chứng đối chiếu. | Mọi trường thu thập đều thật sự cần thiết, tương xứng hoặc được dùng công bằng. |
| Những hệ thống hoặc nhà cung cấp có khoảng trống mô tả mục đích. | Người dùng đã được thông báo đúng hoặc đã có lựa chọn/sự đồng ý hợp lệ khi cần. |
| Xu hướng cải thiện quản trị dữ liệu qua các kỳ, với cách đo nhất quán. | Dữ liệu đã được bảo vệ, chia sẻ đúng quyền, xóa đúng hạn và không có rủi ro còn lại. |

Vì vậy, đây là **KPI dẫn đường** để cải thiện quản trị mục đích xử lý; cần xem cùng chỉ số giảm thu thập, thực thi quyền, lưu giữ, chia sẻ và các phát hiện audit.

## 2. Khó nhất là chọn đúng đơn vị đo

Nếu chỉ hỏi “bao nhiêu trường dữ liệu có gắn purpose?”, cùng một email có thể được dùng để xác nhận đơn hàng, hỗ trợ và tiếp thị. Một dòng có ghi “email: phục vụ bán hàng” sẽ che mất việc dữ liệu được dùng lại cho mục đích khác.

Trong bài này, **đơn vị đo chuẩn đề xuất** là một *đơn vị sử dụng dữ liệu* (*data-use unit*), định danh bằng:

> **Một trường hoặc nhóm dữ liệu được xác định rõ × một hoạt động xử lý/luồng sử dụng cụ thể × một hệ thống hoặc bên nhận, trong phạm vi đánh giá.**

Ví dụ:

| ID đơn vị | Trường/nhóm dữ liệu | Hoạt động và bên sử dụng | Mục đích cần xác minh |
|---|---|---|---|
| `U-001` | Email khách hàng | Gửi xác nhận đơn hàng bởi Order Service | `send_order_confirmation` |
| `U-002` | Email khách hàng | Gửi nội dung tiếp thị bởi Marketing Service | `send_marketing_messages` |
| `U-003` | Email khách hàng | Tra cứu để xử lý yêu cầu hỗ trợ bởi Support Service | `handle_customer_support_request` |
| `U-004` | Mã thiết bị | SDK bên thứ ba gửi telemetry | Chưa xác định rõ |

Ba dòng đầu đều sử dụng email nhưng **không nên gộp thành một dòng**: mục đích, bên nhận, điều kiện xử lý và thời hạn lưu có thể khác. Mặt khác, không được tách `U-004` thành nhiều bản ghi “có mục đích” chỉ để làm đẹp số liệu.

**Khóa đơn vị** phải ổn định và không phụ thuộc việc mục đích đã được điền hay chưa. Có thể dùng `asset_id + field_id + processing_activity_id + recipient_or_system_id`. Nếu dùng `purpose_code` làm một phần bắt buộc của khóa, các hoạt động chưa có purpose dễ biến mất khỏi mẫu số, khiến KPI tăng giả.

### Những cách đo khác vẫn có giá trị

| Cách đo | Ưu điểm | Hạn chế |
|---|---|---|
| **Theo trường dữ liệu (field)** | Dễ bắt đầu từ schema và data catalog. | Không phân biệt một trường được dùng cho nhiều mục đích. |
| **Theo hoạt động/luồng sử dụng (data-use unit)** | Gắn rõ trường, mục đích, hệ thống/bên nhận và trách nhiệm; được chọn làm KPI chính trong bài. | Cần mapping đầy đủ các luồng và quy tắc chống trùng. |
| **Theo tập dữ liệu (dataset)** | Hữu ích ở cấp quản trị tài sản. | Một bảng lớn có thể có trường không rõ mục đích nhưng vẫn được ghi “đã mô tả”. |
| **Theo bản ghi (record)** | Phù hợp một số bài toán cụ thể về vòng đời bản ghi. | Một số lượng lớn bản ghi đồng dạng có thể lấn át các xử lý nhạy cảm ít bản ghi. |
| **Theo số lượng chủ thể** | Hữu ích để đánh giá mức độ ảnh hưởng. | Không phản ánh trực tiếp chất lượng tài liệu mục đích của từng luồng. |

Không trộn các đơn vị này trong cùng một tử số/mẫu số. Nếu tổ chức dùng cách đo khác, phải **đổi tên chỉ số, công bố định nghĩa và giữ sự nhất quán qua các kỳ**.

## 3. Khi nào một mục đích được coi là “rõ ràng”?

Không nên tính một ô nhập bất kỳ vào tử số. Một purpose được xem là **rõ, kiểm chứng được** khi thỏa đồng thời các tiêu chí vận hành đã thống nhất:

1. **Cụ thể:** mô tả hành động xử lý và giá trị cần đạt, không chỉ là cụm từ rộng như “cải thiện trải nghiệm”, “vì kinh doanh” hay “để phân tích”.
2. **Gắn đúng dữ liệu và hoạt động:** chỉ ra trường/nhóm dữ liệu nào được dùng, cho bước xử lý nào và bởi hệ thống/bên nhận nào.
3. **Có người chịu trách nhiệm:** owner nghiệp vụ/dữ liệu có thẩm quyền xác nhận mục đích và trả lời khi luồng thay đổi.
4. **Có lập luận cần thiết:** nêu vì sao dữ liệu đó cần cho mục đích hoặc vì sao phương án ít dữ liệu hơn chưa phù hợp; có thể liên kết tới đánh giá/PBDesign.
5. **Đã được xác nhận theo quy trình:** trạng thái phê duyệt hiện hành, ngày/phiên bản, người kiểm tra và tài liệu tham chiếu.
6. **Khớp vận hành thực tế:** payload, schema, API, SDK, workflow và bên nhận đang chạy không mâu thuẫn với mục đích được ghi.
7. **Còn hiệu lực:** không bị thay thế bởi thiết kế, luồng sử dụng hoặc bên nhận mới mà chưa rà soát lại.

Điều này tạo nên hai mức để báo cáo:

- **Mức A – Có ghi mục đích (documented):** có mã, mô tả, mapping và chủ sở hữu; chưa chắc đã kiểm tra đủ.
- **Mức B – Mục đích rõ ràng, được xác minh (verified):** đáp ứng bộ tiêu chí trên và có bằng chứng còn hiệu lực. **Mức B là tử số của KPI chính** trong bài.

Có thể có một lớp kiểm tra tuân thủ khác về căn cứ xử lý, sự đồng ý, thông báo, thỏa thuận và thời hạn, nhưng **không nên đánh đồng** KPI mục đích rõ ràng với kết luận tuân thủ pháp luật. Những mục này phải được đánh giá song song theo khu vực pháp lý và chính sách có hiệu lực.

### So sánh mục đích chưa rõ và đã cải thiện

| Chưa rõ | Rõ hơn và có thể kiểm tra |
|---|---|
| “Cải thiện sản phẩm” | “Ghi thời gian tải màn hình và mã lỗi đã giảm nhận dạng để phát hiện phiên bản ứng dụng bị lỗi; chỉ đội vận hành nhận; giữ trong thời hạn được duyệt.” |
| “Dùng dữ liệu khách hàng để vận hành” | “Dùng địa chỉ giao hàng của đơn đang hoạt động để lập vận đơn và chuyển cho đơn vị vận chuyển được phê duyệt.” |
| “Phân tích hành vi” | “Đếm số lần tính năng tìm kiếm được sử dụng theo phiên bản ứng dụng nhằm xác định lỗi thao tác; không thu nội dung truy vấn tự do nếu không cần.” |
| “Bảo đảm an toàn” | “Lưu sự kiện đăng nhập thất bại, mốc thời gian và mã tài khoản đã giảm khả năng nhận dạng để phát hiện tấn công đăng nhập.” |
| “Nghiên cứu AI” | “Đánh giá chất lượng câu trả lời bằng tập dữ liệu tổng hợp được phê duyệt; không tự động đưa hội thoại thật của người dùng vào dữ liệu huấn luyện.” |

Câu mô tả dài không đồng nghĩa chất lượng tốt. Điều quan trọng là **đủ chính xác để xác định loại dữ liệu nào được phép xử lý, ai được dùng, bao lâu và theo giới hạn nào**.

## 4. Định nghĩa công thức, mẫu số và tử số

Trong một kỳ đo xác định:

\[
\text{Tỷ lệ mục đích rõ ràng (\%)} =
\frac{\text{Số đơn vị sử dụng dữ liệu cá nhân có mục đích được xác minh}}{\text{Tổng đơn vị sử dụng dữ liệu cá nhân đang hoạt động trong phạm vi}} \times 100
\]

**Mẫu số:** tất cả các đơn vị sử dụng dữ liệu cá nhân đang hoạt động trong phạm vi, **kể cả** chưa có mục đích, mục đích chưa rõ, hồ sơ thiếu owner, dùng dữ liệu từ SDK, bên xử lý, bản sao phân tích và luồng chưa hoàn thành đánh giá. Nếu phạm vi bao gồm dữ liệu đã giả danh nhưng vẫn có thể liên kết cá nhân, phải tính theo cách phân loại phù hợp. Hoạt động đang nghi có dữ liệu cá nhân nhưng chưa phân loại xong cần được theo dõi như **tập chưa xác định** và không thể âm thầm loại khỏi báo cáo.

**Tử số:** các đơn vị thuộc mẫu số thỏa toàn bộ bộ tiêu chí *verified* đã định nghĩa, với dấu vết phê duyệt, nguồn bằng chứng và thời điểm còn hiệu lực.

**Không thuộc mẫu số:** đơn vị đã được chứng minh không xử lý dữ liệu cá nhân theo phạm vi, hoạt động ngừng hẳn trước kỳ đánh giá hoặc tài sản nằm ngoài phạm vi được công bố. Việc loại trừ phải có lý do, người xác nhận và khả năng rà soát; không loại dữ liệu chưa rõ mục đích chỉ vì việc thu thập chưa được phê duyệt.

### Quy tắc ranh giới và chống đếm trùng

- **Một đơn vị sử dụng có một mã chuẩn**, kể cả được mô tả trong nhiều bảng catalog, repository hoặc ticket.
- **Một trường cho hai consumer/mục đích khác nhau:** lập hai đơn vị khi đó là hai luồng sử dụng khác biệt.
- **Một pipeline trung gian thuần kỹ thuật:** không nhất thiết tạo thêm nhiều đơn vị ở mọi bước hạ tầng; chỉ tách khi khác hoạt động, bên nhận hoặc trách nhiệm mục đích. Quy tắc này phải được viết trước khi chốt baseline.
- **Nhiều mục đích trên một luồng:** tách thành các hoạt động có ranh giới nếu có thể. Nếu không tách được, chỉ tính đạt khi **tất cả mục đích đang thực hiện** được làm rõ, phê duyệt và kiểm chứng; một mục đích hợp lệ không che được mục đích khác còn mơ hồ.
- **Chuyển dữ liệu cho nhà cung cấp:** xem cả mục đích tổ chức gửi dữ liệu và giới hạn xử lý của bên nhận. “Nhà cung cấp xử lý theo hợp đồng” chưa tự giải thích mục đích cụ thể.
- **Ngưng xử lý:** chỉ loại khi có bằng chứng luồng thực sự đã dừng và được ghi nhận trong lịch sử, không chỉ vì nhóm sản phẩm tuyên bố “không còn dùng”.

### Ví dụ tính toán

Nhóm đo kiểm kê **120 đơn vị sử dụng dữ liệu cá nhân** trong phạm vi một sản phẩm:

| Trạng thái | Số đơn vị | Có tính vào tử số? |
|---|---:|---|
| Mục đích cụ thể, owner, lập luận cần thiết và bằng chứng vận hành đã được xác minh | 84 | Có |
| Đã ghi mục đích và owner nhưng chưa hoàn thành xác minh | 18 | Không |
| Chưa ghi mục đích hoặc chưa biết rõ bên dùng | 12 | Không |
| Mục đích quá chung, hết hiệu lực hoặc mâu thuẫn luồng thực tế | 6 | Không |
| **Tổng** | **120** | **84** |

Do đó:

\[
\frac{84}{120} \times 100 = 70\%
\]

**Tỷ lệ có ghi mục đích** ở mức A có thể là `(84 + 18) / 120 = 85%` nếu các dòng khác không đáp ứng; còn **tỷ lệ mục đích rõ ràng đã xác minh** là **70%**. Báo cáo hai số này cạnh nhau giúp nhận ra 15 điểm phần trăm hồ sơ đang chờ xác minh, thay vì tuyên bố đã đạt 85%.

**Diễn giải đúng:** trong phạm vi và thời điểm được xác định, 70% đơn vị sử dụng dữ liệu đáp ứng định nghĩa “rõ ràng, đã xác minh”. Không thể khẳng định “70% dữ liệu cá nhân của mọi khách hàng được xử lý hợp pháp” hoặc “chỉ 30% còn rủi ro”.

## 5. Thiết kế nguồn dữ liệu cho phép đo

Một hệ thống đo đáng tin nên kết nối **danh mục hoạt động xử lý**, **catalog dữ liệu**, **sơ đồ luồng dữ liệu**, **sổ mục đích**, **hồ sơ phê duyệt** và **bằng chứng vận hành**. Bảng dữ liệu minh họa:

| Trường quản trị | Giải thích |
|---|---|
| `use_id` | ID ổn định của một đơn vị sử dụng; không phụ thuộc purpose. |
| `asset_id` / `field_id` | Hệ thống, bảng, API hoặc sự kiện và trường/nhóm dữ liệu. |
| `processing_activity_id` | Hành động thực tế: thu, đọc, tạo báo cáo, chia sẻ, lưu, xóa, suy luận… |
| `recipient_or_system_id` | Dịch vụ, nhóm hoặc bên thứ ba thực hiện/nhận dữ liệu. |
| `data_subject_category` | Nhóm chủ thể: khách hàng, nhân viên, trẻ em… khi cần phân biệt. |
| `personal_data_class` | Loại và mức nhạy cảm theo chính sách phân loại. |
| `purpose_codes` / `purpose_description` | Mục đích cụ thể trong sổ mục đích được chuẩn hóa. |
| `business_owner` | Người/đơn vị chịu trách nhiệm cập nhật và xác nhận mục đích. |
| `necessity_rationale_ref` | Tài liệu giải thích cần dữ liệu này thay vì phương án ít dữ liệu hơn. |
| `approval_status` / `policy_version` | Trạng thái và phiên bản phê duyệt mục đích. |
| `evidence_ref` | Liên kết đến bằng chứng kiểm tra luồng thực tế đã được bảo vệ. |
| `last_verified_at` / `last_changed_at` | Mốc đối chiếu và thay đổi hệ thống. |
| `lifecycle_state` / `scope_status` | Đang hoạt động, ngừng, phạm vi, ngoại lệ có lý do. |
| `purpose_quality_status` | `verified`, `documented_only`, `missing`, `ambiguous`, `stale` hoặc `conflict`. |

Có thể bổ sung tham chiếu căn cứ/điều kiện xử lý, thông báo minh bạch, retention, hợp đồng bên nhận, quyền dữ liệu và DPIA. Tuy nhiên, **việc lưu đủ trường metadata không chứng minh nội dung chính xác**; phải có quy trình đối chiếu với hoạt động thực tế.

### Ví dụ một đơn vị sử dụng dữ liệu

```yaml
use_id: U-0042
asset_id: mobile_telemetry_event
field_id: app_error_code
processing_activity_id: collect_and_aggregate
recipient_or_system_id: operations_monitoring_service
data_subject_category: app_users
personal_data_class: potentially_linkable_event
purpose_codes:
  - diagnose_app_failures
purpose_description: >
  Tổng hợp mã lỗi theo phiên bản ứng dụng để phát hiện
  sự cố ảnh hưởng trải nghiệm người dùng.
business_owner: mobile_operations_team
necessity_rationale_ref: MIN-DATA-042
approval_status: approved
policy_version: PURPOSE-2026-03
evidence_ref: EVIDENCE-042
last_verified_at: "2026-11-20"
last_changed_at: "2026-11-10"
lifecycle_state: active
purpose_quality_status: verified
```

Các tên trường và mã tham chiếu là **định dạng minh họa do tổ chức có thể tự định nghĩa**, không phải tiêu chuẩn pháp lý hay cú pháp chính thức của công cụ catalog nào. Không dùng dữ liệu cá nhân thật trong ví dụ, báo cáo đào tạo hoặc bản xuất kiểm tra.

## 6. Thu thập đủ dữ liệu trước khi tính tỷ lệ

Một báo cáo sẽ sai lệch nếu danh mục chỉ chứa những trường đã được nhóm sản phẩm khai báo. Muốn biết mẫu số có đủ hay không, cần kiểm tra nhiều nguồn:

1. **Hệ thống nguồn:** schema cơ sở dữ liệu, biểu mẫu web/mobile, API request/response, event broker, file upload.
2. **Luồng xử lý:** ETL/ELT, data warehouse, báo cáo, hệ thống hỗ trợ, công cụ tìm kiếm, cache, hàng đợi, bản sao lưu.
3. **Bên thứ ba:** SDK analytics, quảng cáo, công cụ crash report, nền tảng AI, cloud, đối tác thanh toán và nhà cung cấp hỗ trợ.
4. **Thực tế vận hành:** cấu hình kết nối, lịch thay đổi, phát hiện audit, thông tin xuất dữ liệu, log kỹ thuật được giảm dữ liệu.
5. **Nguồn kinh doanh:** chủ sản phẩm, chủ dữ liệu, procurement, hỗ trợ khách hàng, privacy/legal và nhóm quản trị danh mục.

Không cần tải toàn bộ bản ghi cá nhân về kho đo lường. Có thể kiểm tra **metadata**, cấu trúc, luồng mạng trên tài khoản thử hoặc thống kê tổng hợp với quyền được cấp phù hợp.

### Hai chỉ số đi kèm để đánh giá độ tin cậy

Đặt một số mục đích cho 100% trường trong catalog rất dễ nếu catalog thiếu nhiều trường. Do đó cần báo cáo thêm:

**Độ bao phủ kiểm kê (inventory coverage):**

\[
\text{Coverage} =
\frac{\text{Số đơn vị dự kiến đã được kiểm kê và đối soát}}{\text{Tổng đơn vị phát hiện được trong phạm vi kiểm tra}} \times 100\%
\]

**Độ mới của bằng chứng (verification freshness):**

\[
\text{Freshness} =
\frac{\text{Số đơn vị verified có bằng chứng còn hiệu lực}}{\text{Số đơn vị đã từng được verified}} \times 100\%
\]

Hai công thức chỉ dùng khi có tiêu chí rõ cho “phát hiện được”, “dự kiến”, “còn hiệu lực” và kỳ kiểm tra. Không được coi số luồng chưa phát hiện = 0 nếu khả năng khám phá nguồn chưa được kiểm chứng. Các hoạt động chưa biết phân loại dữ liệu phải được theo dõi riêng.

**Ví dụ:** báo cáo đạt 98% mục đích verified nhưng mới đối soát được 65% SDK và data pipeline sẽ không đáng tin như báo cáo 90% với phạm vi đối soát gần đầy đủ, cùng mức rủi ro.

## 7. Quy trình xác minh chất lượng mục đích

```mermaid
flowchart TD
    A[Khám phá luồng sử dụng dữ liệu] --> B[Tạo ID đơn vị và phân loại]
    B --> C{Có mục đích, owner và mapping?}
    C -- Không --> D[Missing / cần bổ sung]
    C -- Có --> E{Mô tả cụ thể và có lập luận cần thiết?}
    E -- Không --> F[Ambiguous / yêu cầu làm rõ]
    E -- Có --> G{Được phê duyệt và còn hiệu lực?}
    G -- Không --> H[Pending / stale]
    G -- Có --> I{Khớp luồng xử lý thực tế?}
    I -- Không --> J[Conflict / cần điều tra]
    I -- Có --> K[Verified / tính vào tử số]
    D --> L[Chủ việc và hành động]
    F --> L
    H --> L
    J --> L
    K --> M[Giám sát thay đổi và tái kiểm]
```

Quy trình kiểm tra mẫu cho mỗi đơn vị:

1. Xác định **dữ liệu cá nhân** theo ngữ cảnh, gồm định danh gián tiếp hoặc dữ liệu có thể liên kết.
2. So mục đích với hoạt động thật, bên nhận thật và thông báo/policy hiện hành.
3. Đọc lập luận cần thiết, xem có dữ liệu ít hơn vẫn đạt mục đích không.
4. Xác minh chủ sở hữu, quyết định phê duyệt, thời gian, phạm vi và phiên bản.
5. Kiểm tra bằng chứng schema/SDK/API/queue/log đã giảm dữ liệu, không chỉ tin bản tự khai.
6. Nếu dữ liệu phục vụ nhiều mục đích, bảo đảm từng hoạt động được ghi rõ và không ẩn một mục đích mới.
7. Đánh dấu trạng thái và việc cần làm, không tự động coi khoảng trống là đạt.

Kết quả `verified` phải có **phiên bản/timestamp** hoặc cơ chế xác định khi bằng chứng hết hiệu lực. Thay đổi liên quan mục đích, bên nhận, trường dữ liệu, cách thu hoặc lưu giữ có thể khiến trạng thái cần rà soát lại ngay cả khi chưa đến chu kỳ định kỳ.

## 8. Tính KPI bằng dữ liệu quản trị và SQL minh họa

Khi danh mục đã thống nhất đơn vị đo và trạng thái, có thể tính định kỳ từ một bảng kiểm kê được duyệt. Điều kiện quan trọng là **logic tính phải khớp chính sách**; một phép truy vấn SQL đúng cú pháp không tự bảo đảm dữ liệu nguồn hoàn chỉnh.

Ví dụ bảng `privacy_data_uses` chứa mỗi đơn vị sử dụng dữ liệu một dòng, với các trường: `use_id`, `in_scope`, `lifecycle_state`, `purpose_quality_status`, `business_owner`, `approval_status`, `last_verified_at` và `evidence_ref`. Ở đây, `purpose_quality_status = 'verified'` chỉ được gán bởi quy trình đã kiểm tra mục đích và bằng chứng ở phần trước.

```sql
WITH active_scope AS (
  SELECT
      use_id,
      purpose_quality_status,
      business_owner,
      approval_status,
      evidence_ref,
      last_verified_at
  FROM privacy_data_uses
  WHERE in_scope = TRUE
    AND lifecycle_state = 'active'
),
quality_flags AS (
  SELECT
      use_id,
      CASE
        WHEN purpose_quality_status = 'verified'
         AND business_owner IS NOT NULL
         AND approval_status = 'approved'
         AND evidence_ref IS NOT NULL
         AND last_verified_at IS NOT NULL
        THEN 1 ELSE 0
      END AS is_verified
  FROM active_scope
)
SELECT
    COUNT(*) AS total_active_uses,
    COALESCE(SUM(is_verified), 0) AS verified_uses,
    CASE
      WHEN COUNT(*) = 0 THEN NULL
      ELSE ROUND(
        100.0 * COALESCE(SUM(is_verified), 0) / COUNT(*), 2
      )
    END AS verified_purpose_rate_pct
FROM quality_flags;
```

**Giả định của truy vấn:**

- `use_id` đã được đảm bảo duy nhất bởi quy trình tạo dữ liệu hoặc ràng buộc cơ sở dữ liệu; nếu không, phải giải quyết trùng lặp từ nguồn trước khi tính. Không sửa bằng cách bỏ các dòng “khó”.
- Các trạng thái `verified` được thiết lập từ bước kiểm chứng, **không phải chỉ vì trường mô tả khác rỗng**.
- Quy tắc bằng chứng còn hiệu lực phải được xử lý trong bước gán trạng thái hoặc bổ sung vào truy vấn theo chính sách; kiểm tra `last_verified_at IS NOT NULL` chưa đủ để phát hiện bằng chứng quá cũ.
- Trường hợp mẫu số bằng 0 trả `NULL` hoặc trạng thái **không có cơ sở để tính**, không hiển thị 100%.
- Không dùng SQL này để xác định căn cứ pháp lý; đánh giá tuân thủ phải được thực hiện riêng.

### Truy vấn tìm nguyên nhân chưa đạt

```sql
SELECT
    COALESCE(purpose_quality_status, 'unclassified') AS quality_status,
    COUNT(*) AS use_count
FROM privacy_data_uses
WHERE in_scope = TRUE
  AND lifecycle_state = 'active'
GROUP BY COALESCE(purpose_quality_status, 'unclassified')
ORDER BY use_count DESC;
```

Một công cụ đo chỉ trả “70%” chưa chỉ ra cách sửa. Bảng trạng thái, nhóm dữ liệu nhạy cảm, hệ thống, owner và nguyên nhân sẽ giúp giải quyết ưu tiên đúng nơi.

### Kiểm tra đối soát trước khi công bố

1. **Kiểm tra khóa:** mọi luồng sử dụng dữ liệu có ID ổn định và không trùng trong cùng kỳ.
2. **Kiểm tra phân loại:** dòng `unknown` hay `unclassified` không bị lọc khỏi mẫu số chỉ vì thiếu owner hoặc purpose.
3. **Kiểm tra scope:** hoạt động đang dùng thực tế, kể cả bên thứ ba, được bao phủ theo quy tắc đã công bố.
4. **Kiểm tra phiên bản:** dữ liệu KPI phải có thời điểm chốt, ngày phê duyệt và số phiên bản danh mục.
5. **Kiểm tra thay đổi:** khi bản ghi đổi từ active sang retired, có bằng chứng dừng sử dụng; thay đổi phải có lịch sử.
6. **Kiểm tra phát hiện mới:** đối chiếu schema và luồng thực tế với catalog để phát hiện dữ liệu chưa có trong mẫu số.

## 9. Thiết kế dashboard giúp ra quyết định

Dashboard hữu ích cần trả lời: **tỷ lệ bao nhiêu, đáng tin đến đâu, khoảng trống nằm ở đâu, đang cải thiện hay đi lùi và ai chịu trách nhiệm?**

### Một bảng điều khiển mẫu

| Kỳ đo (minh họa) | Đơn vị trong phạm vi | Đã verified | Tỷ lệ KPI chính | Có ghi nhưng chưa xác minh | Thiếu/mơ hồ/xung đột |
|---|---:|---:|---:|---:|---:|
| Tháng 8 | 100 | 62 | 62% | 19 | 19 |
| Tháng 9 | 108 | 73 | 67,6% | 18 | 17 |
| Tháng 10 | 115 | 79 | 68,7% | 20 | 16 |
| Tháng 11 | 120 | 84 | 70% | 18 | 18 |

Số liệu hoàn toàn giả lập, dùng để minh họa phép đo. Mẫu số tăng từ 100 lên 120 có thể vì hệ thống phát hiện thêm luồng chưa từng được kiểm kê, **không nhất thiết là tổ chức xử lý thêm 20 loại dữ liệu mới**. Phải ghi nhận nguyên nhân thay đổi phạm vi và khả năng so sánh.

### Những chiều phân tích nên có

- **Theo hệ thống/chủ sở hữu:** API, mobile, data warehouse, support, HR, vendor; chỉ rõ đội phụ trách.
- **Theo mức độ nhạy cảm:** nhóm dữ liệu liên quan trẻ em, sức khỏe, vị trí, thông tin tài chính, dữ liệu suy luận và nhóm thông thường.
- **Theo hoạt động xử lý:** thu thập, dùng nội bộ, chia sẻ, phân tích, đào tạo AI, xuất file, lưu giữ.
- **Theo bên nhận:** nội bộ, đối tác, SDK, bên xử lý phụ, luồng chuyển dữ liệu khác.
- **Theo tình trạng:** thiếu mục đích, mục đích chung chung, thiếu owner, thiếu lập luận cần thiết, chờ phê duyệt, bằng chứng hết hiệu lực, lệch thực tế.
- **Theo thời gian:** xu hướng KPI, luồng mới được phát hiện, thời gian đóng sai lệch, phát hiện tái diễn.

Nên để người xem chuyển từ tỷ lệ tổng hợp sang **danh sách ID đơn vị, owner, lý do chưa đạt và hạn xử lý**, nhưng không tự động cho mọi người xem dữ liệu cá nhân thô. Với báo cáo điều hành, thường chỉ cần metadata và số liệu tổng hợp.

### Không để tỷ lệ tổng che giấu nhóm rủi ro cao

Giả sử một sản phẩm đạt **95%** vì 950/1.000 đơn vị đã verified; nhưng 50 đơn vị chưa đạt lại chứa vị trí chính xác, dữ liệu trẻ em hoặc chia sẻ với nhà cung cấp ngoài tổ chức. Tỷ lệ cao không khiến khoảng trống này trở nên ít quan trọng.

Do đó nên bổ sung các chỉ số:

| Chỉ số phụ | Ý nghĩa |
|---|---|
| **Verified rate cho nhóm rủi ro cao** | Tỷ lệ mục đích đã xác minh riêng ở luồng dữ liệu nhạy cảm/ảnh hưởng lớn. |
| **Số luồng rủi ro cao chưa có mục đích rõ** | Tín hiệu ưu tiên điều tra, không bị hòa tan vào tỷ lệ chung. |
| **Mức bao phủ kiểm kê nguồn/SDK** | Độ tin cậy của mẫu số và danh mục. |
| **Tỷ lệ purpose hết hiệu lực sau thay đổi** | Khả năng bắt lệch giữa tài liệu và hệ thống thực tế. |
| **Thời gian khắc phục trạng thái chưa đạt** | Hiệu quả chuyển từ phát hiện sang giải quyết nguyên nhân. |
| **Tỷ lệ luồng có quyết định giảm dữ liệu hoặc dừng xử lý** | Cho biết hoạt động cải tiến có giảm bề mặt xử lý thực tế hay chỉ thêm metadata. |

Có thể dùng trọng số rủi ro để **ưu tiên công việc**, nhưng không được bí mật thay đổi tử số/mẫu số của KPI chính. Nếu công bố chỉ số có trọng số, phải công bố phương pháp và tên gọi khác để tránh hiểu nhầm.

## 10. Khi nào coi KPI đáng tin?

KPI chỉ có giá trị khi **định nghĩa, dữ liệu nguồn, thủ tục xác minh và giới hạn** được công bố.

### Các điều kiện chất lượng

| Thuộc tính | Cần kiểm tra |
|---|---|
| **Tính đầy đủ (completeness)** | Có đủ hệ thống, SDK, kho dữ liệu, bên thứ ba và các hoạt động chưa rõ trong phạm vi? |
| **Tính đúng (accuracy)** | Purpose đã phê duyệt có khớp dữ liệu đi qua API, event, telemetry và tác vụ thực tế? |
| **Tính nhất quán (consistency)** | Mỗi team dùng cùng khóa đơn vị, tên trạng thái, cách phân loại và ngưỡng? |
| **Tính kịp thời (timeliness)** | Một thay đổi sản phẩm có khiến trạng thái cần rà soát lại trước kỳ tính tiếp? |
| **Tính truy vết (traceability)** | Một kết quả verified có thể mở bằng chứng, owner, quyết định, phiên bản và lần kiểm tra? |
| **Tính tái lập (reproducibility)** | Có thể tính lại số liệu tại kỳ chốt với cùng nguồn, logic và kết quả? |
| **Tính bảo mật (confidentiality)** | Dashboard/bằng chứng có làm lộ dữ liệu cá nhân hoặc chi tiết hệ thống nhạy cảm không? |

### Những bẫy làm tỷ lệ “đẹp giả”

1. **Mẫu số quá hẹp:** chỉ đo các trường đã có trong bảng catalog, không xem API, SDK, log hoặc luồng dữ liệu mới.
2. **Nhập mục đích quá chung:** mọi dòng đều ghi “cải thiện dịch vụ”, dù không thể biết được dữ liệu dùng vào hoạt động gì.
3. **Phê duyệt hình thức:** chủ dữ liệu duyệt toàn bộ bằng một lần nhấp mà không kiểm tra thực tế.
4. **Không xử lý mục đích mới:** trường ban đầu dùng để giao hàng, sau được analytics dùng tiếp mà không có dòng sử dụng mới.
5. **Không phát hiện hết hiệu lực:** dữ liệu đã chuyển sang vendor mới, nhưng mapping cũ vẫn mang nhãn verified.
6. **Loại số khó ra khỏi phạm vi:** đẩy các dòng thiếu mục đích sang “out of scope” hoặc “backlog chưa đo” mà không có lý do.
7. **Chỉ báo tốt do dừng kiểm kê:** kỳ sau không phát hiện thêm dữ liệu nào nên tỷ lệ giữ ở mức cao, dù sản phẩm vẫn thay đổi.
8. **Báo cáo một con số:** bỏ qua tình trạng dữ liệu nhạy cảm, chủ thể bị tác động và lỗ hổng có tính hệ thống.

Một chương trình đo tốt phải tạo động lực **giảm luồng xử lý không cần thiết và làm rõ trách nhiệm**, không tạo động lực điền nhãn để đạt KPI.

## 11. Chọn mục tiêu và ngưỡng cải tiến

Không có một tỷ lệ mục đích rõ ràng cố định được mọi pháp luật, chuẩn hoặc tổ chức công nhận là ngưỡng an toàn chung. Mục tiêu quản trị phải căn cứ vào rủi ro, năng lực kiểm kê, phạm vi hệ thống, nghĩa vụ thực tế và thời hạn có thể kiểm chứng.

### Phương pháp đặt mục tiêu

1. **Đo baseline:** chốt phạm vi, phương pháp, mẫu số và tỷ lệ verified lần đầu; ghi rõ khoảng trống dữ liệu nguồn.
2. **Chia theo rủi ro:** các đơn vị đang dùng dữ liệu nhạy cảm, trẻ em, theo dõi hành vi, chuyển bên thứ ba hoặc có tác động lớn phải được ưu tiên.
3. **Đặt mục tiêu cải tiến theo kỳ:** xác định tỷ lệ/khối lượng cần hoàn thành và **không được làm tăng rủi ro** chỉ để đạt số liệu.
4. **Đặt guardrails:** không để hoạt động mới bắt đầu xử lý dữ liệu cá nhân mà chưa qua đánh giá mục đích và yêu cầu phê duyệt phù hợp.
5. **Đưa vào quy trình thay đổi:** trường dữ liệu, mục đích hoặc bên nhận mới phải cập nhật catalog và kiểm chứng trước/đúng thời điểm phát hành.
6. **Rà lại theo chu kỳ:** khi inventory mở rộng, cập nhật baseline để hiểu xu hướng; công bố lý do và không so sánh các kỳ không đồng nhất mà không điều chỉnh.

**Ví dụ mục tiêu nội bộ hoàn toàn minh họa:** tăng tỷ lệ verified từ 70% lên 85% trong hai quý, đồng thời yêu cầu **toàn bộ các luồng được xác định là rủi ro cao phải được xử lý theo ưu tiên trước phát hành mới**, và nâng mức bao phủ kiểm kê từ 80% lên 95%. Các mức này **không phải chuẩn pháp lý** hoặc lời khuyên áp dụng giống nhau cho mọi hệ thống.

Thực tế, một nhóm xử lý 6 đơn vị dữ liệu nhạy cảm đang bị chia sẻ ngoài mục đích có thể quan trọng hơn nhóm bổ sung mô tả cho 30 trường ít rủi ro. Mục tiêu định lượng không được thay thế thứ tự ưu tiên an toàn.

## 12. Hành động khi phát hiện dữ liệu không có mục đích rõ

Không nên yêu cầu mọi đội chỉ “điền thêm mô tả”. Phải phân biệt từng nguyên nhân và hành động:

| Nguyên nhân chưa đạt | Điều cần làm | Ví dụ bằng chứng đóng |
|---|---|---|
| Không ai biết luồng dữ liệu do ai sở hữu. | Gắn owner tạm để điều tra; truy nguồn qua pipeline, mã và hợp đồng. | Owner được xác nhận và bản đồ luồng đầy đủ. |
| Có dữ liệu nhưng không có nhu cầu nghiệp vụ thực. | Cân nhắc ngừng thu thập, xóa theo quy định/điều kiện áp dụng và kiểm soát bản sao. | Thay đổi schema/cấu hình, kết quả xác minh ngừng gửi, kế hoạch xử lý dữ liệu cũ. |
| Mục đích mô tả quá rộng. | Phân rã tác vụ, nhóm dữ liệu, người nhận và điều kiện sử dụng. | Mã purpose cụ thể, phê duyệt và bằng chứng luồng khớp. |
| Một trường bị sử dụng lại cho mục đích mới. | Tách luồng, đánh giá tính cần thiết, căn cứ/điều kiện xử lý và minh bạch. | Hồ sơ thay đổi, quyết định và cập nhật kiểm soát liên quan. |
| Mục đích đã ghi nhưng bên nhận không xác định. | Kiểm tra SDK, nhà cung cấp, hợp đồng và luồng chuyển dữ liệu. | Danh mục bên nhận, cấu hình luồng thực tế và phạm vi được duyệt. |
| Không có bằng chứng vận hành. | Thiết lập phép kiểm tra tối thiểu có kiểm soát, cập nhật bằng chứng. | Kết quả kiểm tra độc lập và phiên bản hiệu lực. |
| Mục đích cũ không còn phù hợp với sản phẩm. | Đánh giá lại, thay đổi hoặc ngừng xử lý; cập nhật lưu giữ/xóa và thông báo. | Decision log, kết quả triển khai và kiểm chứng. |
| Dữ liệu còn ở cache, log hoặc bản sao phụ. | Xác định mục đích lưu riêng, trách nhiệm, thời hạn; hạn chế sao chép dư. | Danh mục bản sao, retention và kiểm thử xóa theo trường hợp. |

**Lưu ý an toàn:** phát hiện một luồng xử lý có mục đích không rõ, nhất là luồng có nguy cơ gây hại, có thể cần **kích hoạt đánh giá và biện pháp kiểm soát tạm thời ngay** (ví dụ tạm ngừng thu hoặc chia sẻ) theo thẩm quyền. Việc cập nhật catalog không đủ để xử lý hoạt động sai mục đích đang diễn ra.

### Quy trình cải tiến theo PDCA

```mermaid
flowchart LR
    A[Plan: chọn phạm vi, tiêu chí, baseline] --> B[Do: kiểm kê và xác minh]
    B --> C[Check: đo KPI, kiểm tra nguồn và rủi ro]
    C --> D[Act: giảm dữ liệu, sửa mục đích và kiểm soát]
    D --> E[Kiểm chứng hiệu lực, đóng phát hiện]
    E --> A
```

Trong thực tế, vòng cải tiến không kết thúc ở việc tăng tỷ lệ: dữ liệu không còn cần thiết phải được **loại khỏi luồng xử lý một cách có kiểm soát**; hệ thống tiếp tục đo và kiểm tra các thay đổi.

## 13. Phân công trách nhiệm và tích hợp vào SDLC

Nếu KPI chỉ thuộc nhóm quản trị dữ liệu mà không gắn với các quyết định sản phẩm, mỗi kỳ đo có thể tái phát hiện cùng một khoảng trống.

| Vai trò | Trách nhiệm nên có |
|---|---|
| **Product / Business Owner** | Xác định mục đích cụ thể, tính cần thiết, trường hợp sử dụng và quyết định có tiếp tục xử lý. |
| **Data Owner / Data Steward** | Duy trì catalog, phân loại dữ liệu, mapping, chất lượng metadata và kiểm soát thay đổi. |
| **Engineering / Architecture** | Gắn field, API, event và consumer với purpose; ngừng luồng dư; cung cấp bằng chứng thực thi. |
| **Privacy / DPO nếu có** | Quy định tiêu chí, đánh giá tác động và rủi ro, giám sát quyền chủ thể và sự phù hợp của quy trình. |
| **Legal / Compliance** | Xem các yêu cầu/điều kiện xử lý theo pháp luật và hợp đồng, phân biệt kiểm soát tự nguyện với nghĩa vụ bắt buộc. |
| **Security / Audit** | Đối chiếu thực tế, kiểm tra quyền truy cập và bên nhận, xác minh bằng chứng và phát hiện sai lệch. |
| **Vendor Owner / Procurement** | Kiểm soát mục đích nhận/xử lý dữ liệu của nhà cung cấp, thay đổi SDK và nghĩa vụ trong hợp đồng. |
| **Lãnh đạo phụ trách** | Giao mục tiêu, nguồn lực, giải quyết xung đột và xử lý rủi ro quan trọng chưa được khắc phục. |

### Đưa purpose mapping thành điều kiện thiết kế

Trong một thay đổi có dữ liệu cá nhân, quy trình có thể yêu cầu:

1. Tạo hoặc cập nhật **data-use unit** khi thêm trường, endpoint, sự kiện, SDK hoặc bên nhận.
2. Chọn purpose đã được phê duyệt hoặc đề xuất purpose mới với mô tả cụ thể.
3. Gắn owner, bằng chứng cần thiết, phân loại dữ liệu, quyền truy cập và quy tắc lưu giữ.
4. Đánh giá điều kiện xử lý, minh bạch và PIA/DPIA nếu hoạt động làm phát sinh yêu cầu phù hợp.
5. Kiểm tra tự động những trường metadata bắt buộc và review thay đổi ảnh hưởng mục đích.
6. Sau triển khai, đối chiếu runtime và đưa kết quả vào lần tính KPI kế tiếp.

Ví dụ trong kiểm tra pull request, có thể cảnh báo khi response API bổ sung `birthDate` nhưng bản thiết kế không giải thích hoạt động xử lý và mục đích. Quy tắc lint **chỉ phát hiện thiếu khai báo**; vẫn cần người có trách nhiệm đánh giá việc thu ngày sinh có thực sự cần, có điều kiện xử lý phù hợp và rủi ro nào cần giảm.

## 14. Tình huống thực hành: ứng dụng học tập mở rộng analytics

**Bối cảnh:** một ứng dụng giáo dục có danh mục 80 đơn vị sử dụng dữ liệu liên quan hồ sơ và tiến độ học. Bản đầu ghi được mục đích cho phần lớn trường: mã học sinh để hiển thị lớp, tiến độ để lưu bài, email người đại diện để liên hệ theo nghiệp vụ. Một bản cập nhật thêm SDK phân tích và các sự kiện chứa mã thiết bị, thời gian thao tác, nội dung tìm kiếm cùng khả năng phân nhóm học sinh.

### Bước 1 — Kiểm tra đối tượng và phạm vi

Đối tượng có thể gồm trẻ em nên tác động quyền riêng tư phải được đánh giá phù hợp hơn: nội dung tìm kiếm, hành vi học tập và nhóm suy luận có thể tiết lộ thông tin về khả năng, sở thích hoặc hoàn cảnh của trẻ. Đội kiểm kê phải tìm cả luồng SDK đang phát sinh thực tế, không chỉ những trường đã khai báo.

### Bước 2 — Chốt dữ liệu KPI

Sau rà soát, phát hiện 20 luồng sử dụng mới hoặc trước đó chưa nằm trong catalog. Tổng **100 đơn vị** đang hoạt động được đưa vào phạm vi với cùng khóa/tiêu chí.

| Trạng thái sau đánh giá | Số đơn vị |
|---|---:|
| Purpose được xác minh và có bằng chứng | 68 |
| Có mục đích ghi lại nhưng chưa kiểm chứng đủ | 17 |
| Chưa biết chính xác mục đích, owner hoặc bên nhận | 9 |
| Mục đích chung chung hoặc mâu thuẫn luồng thực tế | 6 |
| **Tổng** | **100** |

**KPI = 68/100 = 68%.** Không tính 85% chỉ vì 17 dòng có mô tả chưa kiểm chứng; cũng không giữ mẫu số 80 để báo tỷ lệ cao hơn.

### Bước 3 — Điều tra và so sánh phương án

Đối với dữ liệu `search_query` và `device_id` gửi cho SDK, nhóm cần hỏi:

- Mục đích nghiệp vụ cụ thể là phát hiện lỗi tìm kiếm, đo tốc độ tải hay hồ sơ hóa trẻ để xếp hạng?
- Có thể dùng **số lượt tìm kiếm tổng hợp** hoặc mã lỗi thay cho nội dung truy vấn đầy đủ không?
- SDK/bên xử lý có thu thêm định danh, dữ liệu thiết bị hoặc dùng lại cho mục đích khác không?
- Điều kiện xử lý, thông báo minh bạch, yêu cầu với dữ liệu trẻ em, quyền truy cập và lưu giữ đã được đánh giá chưa?
- Nếu người dùng thay đổi quyền/lựa chọn trong trường hợp áp dụng, hệ thống có dừng luồng tương ứng không?

### Bước 4 — Quyết định cải tiến

Nhóm quyết định bỏ gửi nội dung truy vấn tự do và mã thiết bị không cần thiết; chuyển thống kê hiệu năng thành dữ liệu tổng hợp; chỉ giữ những sự kiện thực sự cần cho mục đích đã được rà soát. Các mục đích còn lại được chủ dữ liệu xác nhận, cập nhật thông báo và luồng quản lý bên xử lý theo quy trình.

Một số đơn vị không còn hoạt động sẽ được **retired có bằng chứng**; một số đơn vị còn hoạt động được **verified sau khi kiểm tra thực tế**. Do thay đổi mẫu số, báo cáo cần trình bày số lượng luồng ngừng, số được bổ sung, số chuyển trạng thái và KPI mới, không chỉ một phần trăm.

### Bước 5 — Kiểm chứng sau phát hành

Thử traffic SDK bằng dữ liệu giả lập, kiểm tra API/event, log, quyền truy cập, cấu hình bên nhận và tác vụ xóa. Đối chiếu với catalog, cập nhật bản đánh giá tác động khi cần. Nếu kiểm tra không đạt, giữ mục đích ở trạng thái chưa verified và mở việc sửa.

**Điểm mấu chốt:** KPI tốt thúc đẩy **loại bỏ dữ liệu không cần thiết** chứ không chỉ giúp các dòng chưa rõ có thêm nhãn “phục vụ cải tiến sản phẩm”.

## 15. Cách đọc xu hướng và trao đổi kết quả

Giả sử tỷ lệ từ 80% giảm xuống 72% sau một kỳ. Có ít nhất ba khả năng:

- **Kiểm kê tốt lên:** phát hiện thêm nhiều luồng chưa được ghi, làm mẫu số tăng. Tổ chức nhìn thấy rủi ro trước đây bị ẩn.
- **Quản trị kém đi:** hệ thống phát hành nhiều mục đích/SDK mới nhưng chưa thực hiện mapping và phê duyệt.
- **Tiêu chí kiểm chứng chặt hơn:** những dòng trước đây được tính vì “có mô tả” nay phải chứng minh hoạt động thực tế, làm tử số giảm.

Ba trường hợp có ý nghĩa rất khác nhau. Báo cáo nên ghi **cầu nối biến động** (*KPI bridge*):

| Nguyên nhân biến động | Cần công bố |
|---|---|
| Thêm đơn vị mới được phát hiện | Số lượng, nguồn phát hiện, nguy cơ và trách nhiệm. |
| Đơn vị chuyển từ thiếu → verified | Số lượng, bằng chứng và kiểm tra chất lượng. |
| Đơn vị verified bị rút trạng thái | Do thay đổi hệ thống, mục đích hết hiệu lực hay phát hiện sai sót. |
| Đơn vị được retired | Bằng chứng luồng ngừng, dữ liệu cũ được xử lý theo chính sách. |
| Đổi định nghĩa hoặc phạm vi | Khả năng so sánh kỳ trước; có cần tính lại baseline không? |

**Không tô hồng xu hướng.** Việc giảm KPI do khám phá dữ liệu bị bỏ sót có thể là tiến bộ về độ minh bạch; nhưng những luồng chưa rõ vẫn cần xử lý, đặc biệt nếu dữ liệu nhạy cảm đang được gửi cho bên nhận ngoài tổ chức.

Trong báo cáo điều hành, một đoạn giải thích tốt hơn “KPI giảm 8 điểm phần trăm” là:

> “Tỷ lệ đơn vị sử dụng dữ liệu có mục đích đã xác minh đạt 72% trong kỳ. Mức giảm chủ yếu do đưa thêm 24 luồng SDK vào danh mục và phát hiện các mục đích chưa phê duyệt. Đội Mobile và Privacy đã có kế hoạch xác minh từng luồng, ưu tiên dữ liệu nhạy cảm; cần đánh giá tạm dừng các hoạt động không có mục đích hợp lệ.”

Ví dụ này chỉ minh họa cấu trúc báo cáo, không phải số liệu thực của tổ chức nào.

## 16. Checklist triển khai KPI

- [ ] Đã đặt tên, mục tiêu và **đơn vị đo** (field, data-use unit hay cách khác) rõ ràng.
- [ ] Có phạm vi, thời kỳ chốt, hệ thống, bên nhận và chủ thể dữ liệu áp dụng.
- [ ] Mẫu số bao gồm luồng thiếu mục đích hoặc đang xác minh; việc loại trừ có lý do và bằng chứng.
- [ ] Mỗi đơn vị có ID ổn định không phụ thuộc trường purpose, có quy tắc chống trùng.
- [ ] Có tiêu chí **documented** và **verified** riêng, tránh đếm mục đích chung chung là đạt.
- [ ] Tử số yêu cầu mục đích cụ thể, owner, lập luận cần thiết, phê duyệt và đối chiếu thực tế còn hiệu lực.
- [ ] Có chính sách xử lý trường dùng cho nhiều mục đích và luồng nhận dữ liệu bên thứ ba.
- [ ] Có kiểm tra inventory coverage, bằng chứng mới/cũ và các nguồn ngoài catalog.
- [ ] KPI không bị xem là kết luận về căn cứ xử lý, tính cần thiết, bảo mật hoặc tuân thủ pháp lý.
- [ ] Đã phân tích số liệu theo độ nhạy, hệ thống, owner, hoạt động, bên nhận và nguyên nhân không đạt.
- [ ] Có quy trình triage riêng cho luồng nhạy cảm/ảnh hưởng lớn và cơ chế tạm dừng hoạt động rủi ro khi cần.
- [ ] Dashboard có xu hướng, cầu nối biến động, khoảng trống bằng chứng và hành động đi kèm.
- [ ] Có kế hoạch giảm thu thập, sửa mục đích, ngừng chia sẻ hoặc xử lý dữ liệu không còn cần thiết.
- [ ] Có điều kiện kiểm tra purpose mapping trong SDLC, review thay đổi và tái kiểm runtime.
- [ ] Có chủ việc, hạn, bằng chứng đóng và giám sát việc tái diễn.
- [ ] Báo cáo dùng metadata/tổng hợp phù hợp, không tạo kho dữ liệu cá nhân thô mới chỉ để đo lường.

### Câu hỏi tự kiểm tra

1. Vì sao chỉ đếm số trường có gắn một chuỗi purpose trong catalog dễ dẫn đến KPI sai?
2. Một trường email được dùng cho xác nhận đơn, hỗ trợ và tiếp thị nên xuất hiện thế nào trong đơn vị đo chính của bài?
3. Với 120 đơn vị, 84 verified, 18 documented nhưng chưa kiểm chứng và 18 thiếu hoặc mơ hồ, KPI chính bằng bao nhiêu?
4. Nếu tổ chức bổ sung 30 luồng từ SDK vào mẫu số, vì sao tỷ lệ có thể giảm dù công việc kiểm kê tốt hơn?
5. Sự khác biệt giữa “mục đích rõ ràng” và “mọi điều kiện xử lý đều phù hợp pháp luật” là gì?
6. Khi các luồng nhạy cảm chưa rõ mục đích chỉ chiếm 3% tổng số, có được để sau chỉ vì KPI chung cao không?
7. Vì sao cần theo dõi đơn vị được retired có bằng chứng thay vì chỉ xóa dòng khỏi danh mục?
8. Một dashboard đạt 100% verified nhưng thiếu dữ liệu từ các SDK và bản xuất bên thứ ba có đáng tin không?

**Tỷ lệ dữ liệu có mục đích rõ ràng** là công cụ để biến nguyên tắc giới hạn mục đích thành hoạt động đo lường và cải tiến có trách nhiệm. Chỉ số có giá trị khi mẫu số phản ánh các luồng xử lý thực tế, tử số đòi hỏi mục đích cụ thể đã được xác minh, các ngoại lệ được nêu rõ và khoảng trống dẫn tới hành động. Mục tiêu cuối cùng không phải một con số đẹp, mà là **mỗi hoạt động dùng dữ liệu cá nhân đều có lý do rõ ràng, phạm vi cần thiết, người chịu trách nhiệm và biện pháp bảo vệ có thể kiểm chứng**.
