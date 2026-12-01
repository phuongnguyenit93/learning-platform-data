# Điểm xử lý trên data map: xác định nơi dữ liệu được dùng, biến đổi và chia sẻ

## 1. Điểm xử lý là gì?

Trong chương **Data map**, bản đồ dữ liệu (data map) không chỉ liệt kê nơi dữ liệu đang được lưu. Bản đồ còn phải chỉ ra **các điểm mà dữ liệu được tiếp nhận, đọc, thay đổi, kết hợp, lọc, xuất, truyền, ghi lại hoặc xóa**. Các vị trí hoặc bước thực hiện thao tác đó được gọi là **điểm xử lý dữ liệu** (data processing points).

Một **điểm xử lý** là một thành phần hoặc một bước nghiệp vụ có thể xác định được, tại đó dữ liệu đi qua một hoặc nhiều thao tác có mục đích cụ thể. Điểm xử lý có thể là màn hình nhập thông tin, API, dịch vụ nghiệp vụ, phép biến đổi trong pipeline, câu lệnh truy vấn, tiến trình xử lý sự kiện, hệ thống báo cáo, tác vụ sao lưu hoặc thao tác xuất CSV thủ công. Điểm này có thể **lưu** dữ liệu, nhưng không bắt buộc phải có kho lưu trữ riêng.

Ví dụ, một đơn hàng đi qua các điểm xử lý: API tiếp nhận địa chỉ → dịch vụ kiểm tra đơn → database → hàng đợi phát sự kiện → adapter gửi dữ liệu cho hãng vận chuyển. Trong cùng luồng còn có những điểm bị bỏ sót: middleware ghi log request, hệ thống tracing, job sao lưu, công cụ xuất báo cáo, bộ dữ liệu kiểm thử và thao tác phục hồi.

**Mục đích của việc ghi nhận điểm xử lý** là biết dữ liệu được sử dụng **ở đâu, bởi ai, để làm gì, dưới hình thức nào và cần kiểm soát ra sao**. Từ đó có thể kiểm tra phân loại, tối thiểu hóa dữ liệu, masking, hạn chế chia sẻ, retention và xóa trên toàn bộ vòng đời.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, việc xác định điểm xử lý tạo cầu nối giữa **kiểm kê dữ liệu và gắn nhãn nhạy cảm** với **chính sách thực thi ở từng vị trí có thể làm lộ hoặc nhân bản dữ liệu**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt điểm xử lý, nơi lưu trữ và đường truyền dữ liệu trên một data map.
2. Xác định các điểm xử lý chính, phụ và dễ bị bỏ sót trong hệ thống nhiều dịch vụ.
3. Ghi metadata đầu vào, thao tác, đầu ra, mục đích, chủ sở hữu và biện pháp bảo vệ cho mỗi điểm.
4. Dùng data map để đánh giá điểm thu thập thừa, nơi cần masking, ranh giới chia sẻ và điều kiện retention/xóa.
5. Kiểm chứng điểm xử lý trong bản đồ bằng chứng kỹ thuật và cập nhật khi luồng dữ liệu thay đổi.

## 2. Phân biệt điểm xử lý, điểm lưu và luồng truyền

Ba khái niệm có liên hệ nhưng cần thể hiện rõ ràng để không bỏ sót rủi ro.

| Khái niệm | Vai trò trên bản đồ | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **Điểm xử lý (processing point)** | Nơi thực hiện thao tác với dữ liệu. | API xác thực yêu cầu, job gộp bản ghi, dịch vụ tạo nhãn giao hàng. | Dữ liệu được thao tác thế nào và vì sao? |
| **Điểm lưu trữ (data store)** | Nơi dữ liệu tồn tại tạm thời hoặc dài hạn. | Database, object storage, cache, index, backup, file xuất. | Dữ liệu lưu gì, giữ bao lâu, ai đọc được? |
| **Luồng truyền (data flow)** | Quan hệ chuyển dữ liệu giữa các điểm. | HTTP request, message trên queue, file SFTP, dữ liệu đẩy sang BI. | Trường nào đi qua, tới bên nào và biên tin cậy nào? |

Một thành phần có thể đóng nhiều vai trò. Database là nơi lưu, đồng thời là điểm xử lý khi thực hiện truy vấn kết hợp và lọc. API có thể chỉ truyền tiếp dữ liệu, nhưng khi xác thực, kiểm tra trường hoặc chuyển đổi DTO thì nó cũng là điểm xử lý. Hàng đợi lưu tạm message; consumer lại có thể biến đổi và sao chép payload vào kho khác.

### Khi nào nên tách thành hai điểm xử lý?

Tách khi **mục đích, quyền truy cập, loại dữ liệu, trách nhiệm, ranh giới tin cậy hoặc cách áp dụng control thay đổi đáng kể**. Ví dụ, dịch vụ nhận đơn có thể được mô hình thành hai điểm: bước kiểm tra dữ liệu đầu vào và bước gửi thông tin giao vận ra đối tác. Hai bước có dữ liệu được phép dùng và người nhận khác nhau.

Ngược lại, không cần vẽ mọi hàm nội bộ như một nút nếu chúng có cùng trách nhiệm, mục đích và điều kiện bảo vệ. Độ chi tiết của data map phải **đủ để quyết định và xác minh control**, chứ không nhằm sao chép toàn bộ cấu trúc mã nguồn.

## 3. Các nhóm điểm xử lý thường gặp

| Nhóm | Điểm xử lý minh họa | Rủi ro thường gặp | Loại quyết định cần đưa ra |
| --- | --- | --- | --- |
| **Thu thập (collection)** | Form đăng ký, API tạo đơn, webhook nhận dữ liệu. | Thu trường thừa, nhập thông tin ngoài mục đích. | Trường bắt buộc, mục đích, kiểm tra schema và giới hạn đầu vào. |
| **Xác minh và chuẩn hóa** | Validator, chuẩn hóa địa chỉ, đối chiếu tài khoản. | Kết hợp nguồn làm tăng khả năng nhận diện, lỗi làm sai dữ liệu. | Phạm vi truy cập, độ chính xác, trường được thêm và bản ghi cần giữ. |
| **Xử lý nghiệp vụ** | Tạo đơn, tính phí, xác định đơn được giao. | Lạm quyền xem/sửa; thao tác trên hồ sơ không liên quan. | Quyền theo vai trò, đối tượng và mục đích. |
| **Biến đổi/tổng hợp** | ETL/ELT, masking, aggregation, anonymization pipeline. | Dữ liệu trung gian còn nhận diện; ghép bảng làm tăng nhạy cảm. | Đầu vào tối thiểu, đánh giá đầu ra, quyền và thời hạn dữ liệu tạm. |
| **Chia sẻ/truyền dữ liệu** | API đối tác, export CSV, message publisher. | Gửi quá nhiều trường hoặc quá rộng đối tượng. | Danh sách trường/bản ghi, bên nhận, điều kiện sử dụng tiếp. |
| **Tra cứu/hiển thị** | Dashboard, trang hỗ trợ, API tìm kiếm. | Lộ trường đầy đủ hoặc nhiều bản ghi hơn nhu cầu. | Projection, masking, lọc hàng và giới hạn export. |
| **Quan sát/chẩn đoán** | HTTP access log, tracing, error report, APM. | Token và dữ liệu cá nhân xuất hiện trong log. | Chỉ ghi metadata cần thiết, che trước khi ghi, quyền đọc và retention. |
| **Lưu, sao lưu, phục hồi** | Backup job, snapshot, cache writer, restore process. | Nhân bản thông tin nhạy cảm, phục hồi dữ liệu đã hết hạn. | Bảo vệ bản sao, chu kỳ giữ, quyền phục hồi và xử lý sau restore. |
| **Kiểm thử/phát triển** | Seed dữ liệu, import bản dump, pipeline tạo fixture. | Dữ liệu sản xuất hoặc secret lọt sang môi trường yếu hơn. | Ưu tiên dữ liệu nhân tạo hoặc khử định danh được đánh giá. |
| **Kết thúc vòng đời** | Job xóa, ẩn danh, dọn cache, hủy bản xuất. | Xóa thiếu hệ thống hoặc xóa khi còn nghĩa vụ hợp lệ. | Quy tắc retention, phạm vi xóa, theo dõi lỗi và ngoại lệ. |

Các điểm trong bảng không phải lúc nào cũng có một dịch vụ riêng. Một tác vụ định kỳ hoặc một thao tác quản trị thủ công có thể là điểm xử lý quan trọng nếu nó truy cập dữ liệu nhạy cảm hoặc tạo bản sao.

## 4. Bản đồ ví dụ: luồng thông tin giao hàng

Giả sử ứng dụng bán hàng thu nhận thông tin người nhận, ghi đơn, gửi dữ liệu sang đối tác giao vận và lập báo cáo số đơn theo tỉnh. Data map cần chỉ ra cả luồng **chính** lẫn các luồng **phụ**.

~~~mermaid
flowchart LR
    U["Khách nhập địa chỉ"] --> A["P1: API tiếp nhận"]
    A --> V["P2: Kiểm tra và tạo đơn"]
    V --> D[("S1: Order DB")]
    D --> Q["P3: Tạo sự kiện giao hàng"]
    Q --> M[("S2: Queue")]
    M --> P["P4: Adapter giao vận"]
    P --> X["Đối tác giao hàng"]
    D --> T["P5: Tổng hợp theo tỉnh"]
    T --> R[("S3: Báo cáo")]
    A -. "Log có chọn lọc" .-> L[("S4: Log/Tracing")]
    V -. "Log có chọn lọc" .-> L
    D -. "Sao lưu" .-> B[("S5: Backup")]
    D -. "Dữ liệu thử nghiệm theo chính sách" .-> E["P6: Tạo dữ liệu test"]
    E --> Z[("S6: Test environment")]
    D --> H["P7: Retention / xóa"]
~~~

Ký hiệu trong sơ đồ: **P** là điểm xử lý; **S** là nơi lưu trữ. Các đường nét đứt minh họa kênh phụ. Sơ đồ chỉ là mô hình ví dụ: để hoàn thiện data map thật phải ghi rõ đầu vào/đầu ra, trường dữ liệu, nguồn nhận và điều kiện bảo vệ tại từng nút và đường nối.

### Bảy điểm xử lý phải trả lời các câu hỏi khác nhau

| Điểm | Dữ liệu đầu vào | Thao tác | Dữ liệu ra và control trọng tâm |
| --- | --- | --- | --- |
| **P1 – API tiếp nhận** | Thông tin đơn và giao nhận do client gửi. | Kiểm tra schema, xác thực người gửi, loại/từ chối trường ngoài nhu cầu. | Chỉ chuyển trường được phép; hạn chế ghi request body vào log. |
| **P2 – Tạo đơn** | Trường đã kiểm tra và ngữ cảnh người dùng. | Áp quy tắc nghiệp vụ, gắn dữ liệu với đơn, lưu. | Chỉ ghi dữ liệu cần cho xử lý đơn; bảo đảm quyền sửa và tính toàn vẹn. |
| **P3 – Tạo sự kiện** | Thông tin đơn từ nguồn tin cậy. | Chọn bản ghi và trường để đưa vào message. | Không mặc định đưa toàn bộ đối tượng khách hàng vào queue. |
| **P4 – Adapter giao vận** | Thông tin giao nhận của đơn cần giao. | Kiểm tra bên nhận, tạo payload theo hợp đồng. | Chỉ chia sẻ trường cần giao, qua kênh thích hợp; ràng buộc mục đích. |
| **P5 – Tổng hợp** | Trạng thái, thời gian giao, tỉnh của các đơn liên quan. | Lọc kỳ, nhóm và đếm. | Hạn chế dữ liệu cá nhân ở bảng trung gian; đánh giá rủi ro suy ra cá nhân. |
| **P6 – Tạo dữ liệu test** | Mẫu schema/quy tắc nghiệp vụ hoặc dữ liệu nguồn được cho phép. | Sinh dữ liệu giả, khử định danh khi được phê duyệt. | Không nhân bản dữ liệu sản xuất thô và secret vào test. |
| **P7 – Retention/xóa** | Bản ghi có điều kiện hết hạn theo chính sách. | Xóa, ẩn danh hoặc xử lý theo quy định đã duyệt. | Bao quát bản chính, index, cache, dữ liệu tạm và xử lý backup/restore. |

**Quan sát quan trọng:** P3 và P4 đều liên quan đến giao dữ liệu ra ngoài, nhưng P3 có thể tạo message nội bộ còn P4 vượt qua ranh giới sang đối tác. Vì thế phải đánh giá riêng quyền, trường được phép gửi, danh tính bên nhận và giới hạn sử dụng của từng điểm.

## 5. Metadata cần ghi cho từng điểm xử lý

Một điểm xử lý không được mô tả đầy đủ chỉ bằng tên “Order Service”. Bản ghi nên thể hiện **mục đích, đầu vào, hành động, đầu ra, người chịu trách nhiệm, nhãn và control**.

| Trường metadata | Câu hỏi tương ứng |
| --- | --- |
| **point_id, point_name, type** | Điểm xử lý nào, thuộc nhóm nào và có định danh ổn định không? |
| **system, environment** | Nằm trong ứng dụng, dịch vụ và môi trường nào? |
| **business_purpose** | Chức năng nghiệp vụ cần thao tác dữ liệu để làm gì? |
| **owner, technical_operator** | Ai xác nhận mục đích/chính sách, ai vận hành điểm xử lý? |
| **input_assets, fields, classification** | Dữ liệu nào đi vào, trường nào, nhãn và lý do ra sao? |
| **operation** | Thu thập, đọc, lọc, join, masking, tổng hợp, truyền, sao lưu hay xóa? |
| **output_assets, recipients** | Dữ liệu đi đâu, ai/hệ thống nào có thể nhận? |
| **trust_boundary** | Có vượt môi trường, miền quyền hoặc ranh giới tổ chức không? |
| **allowed_scope** | Giới hạn bản ghi, trường, đối tượng, độ chi tiết và khoảng thời gian? |
| **controls** | Phân quyền, mã hóa, lọc log, giới hạn export, retention, giám sát? |
| **retention, copies** | Dữ liệu trung gian/đầu ra tồn tại bao lâu và còn bản sao ở đâu? |
| **evidence, review_trigger** | Đoạn cấu hình, hợp đồng API, kiểm tra hoặc sự kiện nào chứng minh/cần xem lại? |

### Ví dụ bản ghi cho adapter giao vận

~~~yaml
# Metadata data map minh họa, không phải cấu hình có hiệu lực tự động.
point_id: p4.delivery_provider_adapter
point_name: Gui thong tin giao hang
type: outbound_data_transfer
system: shipping_integration
environment: production
business_purpose: fulfill_assigned_orders
business_owner: order_operations
technical_operator: integration_team
input:
  asset: order.shipping_contacts
  classification: confidential
  fields:
    - order_reference
    - recipient_name
    - delivery_phone
    - delivery_address
  row_scope: orders_assigned_to_approved_provider
operation:
  - select_required_fields
  - map_to_provider_contract
  - send_over_approved_channel
output:
  recipient: contracted_delivery_provider
  permitted_use: delivery_and_related_support
trust_boundary: internal_to_external_provider
controls:
  - authorized_service_identity
  - approved_recipient
  - minimal_payload
  - secure_transport
  - no_contact_details_in_logs
retention_ref: approved_delivery_data_schedule
evidence:
  - provider_payload_contract
  - authorization_test
  - logging_test
review_triggers:
  - recipient_change
  - new_field
  - purpose_change
~~~

Các trường trong ví dụ mang tính mô tả và cần được điều chỉnh theo hệ thống quản trị thật. Đặc biệt, **bản ghi YAML không tự chặn dữ liệu**; các control phải được thực thi trong code, cấu hình, hợp đồng và quy trình vận hành.

## 6. Kết nối điểm xử lý với nhãn phân loại và minimization

Khi một điểm xử lý nhận dữ liệu **Confidential**, nhãn nguồn giúp xác định mức cẩn trọng. Tuy nhiên, chính sách cụ thể còn phụ thuộc thao tác, mục đích và bên nhận. Có thể dùng chuỗi câu hỏi sau:

1. **Có cần xử lý dữ liệu này không?** Nếu chức năng không cần, ưu tiên không thu thập hoặc không gửi tới điểm đó.
2. **Cần trường và bản ghi nào?** Chọn trường tối thiểu, lọc theo đối tượng và thời gian cần thiết.
3. **Có cần giá trị đầy đủ không?** Nếu chỉ dùng thống kê, cân nhắc tổng hợp; nếu chỉ để xác minh, cân nhắc masking khi hiển thị.
4. **Dữ liệu có bị kết hợp và tăng nhạy cảm không?** Rà soát khả năng tái nhận diện, kể cả khi trường đơn lẻ không nhạy cảm.
5. **Điểm nhận có quyền và mục đích hợp lệ không?** Phân quyền theo hành động, vai trò, đối tượng và bối cảnh.
6. **Có sinh ra bản sao không?** Ghi nhận cache, temporary table, queue, log, file xuất và backup.
7. **Khi nào phải kết thúc xử lý?** Xác định lịch lưu/xóa của dữ liệu trung gian và đầu ra theo chính sách.

### Ví dụ: cùng một nguồn, hai quyết định khác nhau

Từ bảng đơn hàng có **tên, điện thoại, địa chỉ, tỉnh, thời gian giao, trạng thái**:

- Điểm **tạo phiếu giao hàng** được nhận thông tin liên hệ và địa chỉ của đơn giao cho đối tác được phê duyệt, trong phạm vi cần thiết để giao hàng.
- Điểm **báo cáo tỷ lệ giao đúng hạn theo tỉnh** chỉ cần tỉnh, các mốc thời gian và trạng thái cần cho cách tính; không cần tên, điện thoại hoặc địa chỉ chi tiết.

Nếu cả hai điểm đều nhận nguyên bản ghi khách hàng rồi “chỉ dùng vài trường”, rủi ro vẫn tăng do hệ thống trung gian và log có thể giữ dữ liệu không cần. **Tối thiểu hóa nên diễn ra trước hoặc ngay tại ranh giới chuyển dữ liệu**, thay vì chỉ che bớt trên màn hình cuối.

### Dữ liệu dẫn xuất cần đánh giá lại

Một điểm join kết hợp email với lịch sử mua hàng có thể tạo tập dữ liệu nhạy cảm hơn từng bảng riêng. Một điểm aggregation có thể làm giảm độ chi tiết, nhưng nhóm có ít người đôi khi cho phép suy đoán thông tin cá nhân. Vì vậy, data map cần ghi **nhãn và lý do đánh giá cho đầu ra**, không tự động sao chép hoặc tự động hạ nhãn.

## 7. Control cụ thể đặt ở điểm xử lý nào?

| Điểm/ranh giới | Control ưu tiên cân nhắc | Cách kiểm chứng |
| --- | --- | --- |
| **Form và API nhận dữ liệu** | Danh sách trường cho phép; kiểm tra schema; xác thực/ủy quyền; loại dữ liệu ngoài mục đích. | Gửi request có trường thừa, kiểm tra dữ liệu không bị lưu ngoài dự kiến. |
| **Dịch vụ đọc/ghi dữ liệu** | Quyền theo đối tượng và hành động; giới hạn cột/bản ghi; kiểm tra sửa đổi. | Thử tài khoản không sở hữu đơn, kiểm tra API từ chối truy cập. |
| **Transformer / ETL / report** | Loại định danh không cần; lọc thời gian; kiểm tra đầu ra và dữ liệu tạm. | Đối chiếu schema và payload trước/sau biến đổi. |
| **Queue và event producer** | Payload tối thiểu; giới hạn consumer; retention của message. | Kiểm tra message mẫu và danh sách consumer hợp lệ. |
| **API/export bên ngoài** | Xác thực phía gửi/nhận; danh sách trường; phạm vi bên nhận và quyền chia sẻ tiếp. | Kiểm tra payload, cấu hình quyền và hồ sơ phê duyệt tích hợp. |
| **UI hỗ trợ / tìm kiếm** | Masking và phân quyền xem chi tiết; giới hạn export. | Dùng vai trò khác nhau thử hiển thị và tải xuống. |
| **Logging/tracing** | Allowlist trường, lọc secret, giới hạn quyền đọc và hạn lưu. | Dùng giá trị giả dễ nhận biết, tìm trong log và tracing. |
| **Backup/restore** | Quyền truy cập hạn chế, bảo vệ lưu trữ, chu kỳ giữ và quy trình phục hồi. | Kiểm tra cấu hình backup và kịch bản phục hồi/xử lý dữ liệu hết hạn. |
| **Test data pipeline** | Dùng dữ liệu tổng hợp nhân tạo hoặc khử định danh được đánh giá; không dùng secret thật. | Kiểm tra dữ liệu seed, quyền truy cập và thời gian giữ. |
| **Retention / deletion job** | Điều kiện hết hạn, ngoại lệ hợp lệ, xử lý mọi bản sao cần thiết. | Theo dõi job, số bản ghi được xử lý, lỗi và kết quả đối soát. |

**Chú ý:** “mã hóa mọi nơi” hoặc “ẩn tên cột” chưa đủ để trả lời ai được sử dụng dữ liệu và vì sao. Tương tự, nhãn “Restricted” trên một file không ngăn việc nhân bản file sang bucket khác nếu điểm xuất không kiểm tra chính sách.

## 8. Ranh giới tin cậy và điểm xử lý ẩn

Data map nên đánh dấu **trust boundary** tại nơi người, hệ thống, môi trường hoặc tổ chức có miền quyền khác nhau bắt đầu nhận dữ liệu:

- Browser/client → backend: dữ liệu từ nguồn không tin cậy đi vào hệ thống.
- Dịch vụ nội bộ → bên thứ ba: thay đổi chủ thể nhận và điều kiện sử dụng.
- Production → development/test: thay đổi môi trường, người truy cập và mục đích.
- Database chính → kho phân tích: thay đổi người dùng, thao tác và thời hạn lưu.
- Dịch vụ nghiệp vụ → logging/APM/monitoring: dữ liệu có thể được ghi vào hệ thống giám sát với quyền riêng.
- Hệ thống hoạt động → backup: hình thành bản sao có quy trình lưu và khôi phục riêng.

Đặc biệt, **điểm xử lý ẩn** xuất hiện khi dữ liệu được sinh bản sao mà đội nghiệp vụ không chủ động gọi tên. Ví dụ:

1. Reverse proxy ghi header chứa thông tin xác thực hoặc query string chứa thông tin cá nhân.
2. Framework ghi stack trace kèm request body khi lỗi.
3. Tác vụ ETL tạo bảng tạm và quên xóa sau khi hoàn thành.
4. Dịch vụ tự động retry và đưa toàn bộ payload vào dead-letter queue.
5. Nhân viên xuất CSV để phân tích trên máy cục bộ hoặc dịch vụ cộng tác.
6. Công cụ hỗ trợ tạo ảnh chụp màn hình, tệp đính kèm hoặc snapshot.
7. Restore khôi phục bản ghi đã được xóa ở hệ thống hoạt động.

Những điểm này cần được ghi lên bản đồ khi chúng thực sự tồn tại, kèm người vận hành và biện pháp bảo vệ. **Không suy đoán rằng mọi hệ thống đều có điểm xử lý ẩn giống nhau**; cần kiểm chứng bằng cấu hình, quan sát hoặc trao đổi với đội quản lý.

## 9. Cách khảo sát và lập bản đồ điểm xử lý thực tế

### Bước 1: Chọn một phạm vi và mục đích khảo sát

Bắt đầu từ một **use case**, chẳng hạn “xử lý giao hàng”. Xác định dữ liệu đầu vào, đầu ra mong đợi và các hệ thống trong phạm vi. Phạm vi có thể mở rộng dần; đừng chỉ chọn database vì đó là nơi dễ tìm nhất.

### Bước 2: Lần theo đường đi từ lúc tạo tới lúc kết thúc

Tìm điểm nhập dữ liệu, API/service, DB, queue, batch job, report, đối tác, log, test và backup. Phỏng vấn owner nghiệp vụ, steward, kỹ sư phát triển, vận hành và bảo mật khi cần. Với mỗi đường truyền, xác định **trường được gửi và bên nhận thật**.

### Bước 3: Ghi input → operation → output cho từng điểm

Không chỉ viết “dịch vụ A dùng dữ liệu khách hàng”. Cần biết dịch vụ A **đọc những trường nào**, xử lý **những bản ghi nào**, có biến đổi hay kết hợp không, kết quả đến đâu. Nếu thông tin chưa xác minh, ghi trạng thái “chưa kiểm chứng” và đầu mối cần xác nhận.

### Bước 4: Gắn owner, nhãn và quyết định xử lý

Data owner xác nhận mục đích, nhãn và giới hạn chia sẻ theo thẩm quyền; custodian chỉ rõ cách thực thi, nơi lưu và bản sao. Dữ liệu cá nhân hoặc các trường hợp vượt thẩm quyền phải được đánh giá theo chính sách và nghĩa vụ áp dụng.

### Bước 5: Đánh dấu control và khoảng trống

Tại từng điểm, ghi **biện pháp yêu cầu**, **cơ chế đang thực hiện** và **bằng chứng**. Ví dụ: “Log không được ghi địa chỉ” là yêu cầu; “logger chỉ nhận allowlist trường” là cơ chế; “kiểm tra thực tế bằng dữ liệu giả không thấy địa chỉ” là bằng chứng.

### Bước 6: Xác minh và quản lý thay đổi

So sánh sơ đồ với API contract, schema, quy tắc queue, pipeline, cấu hình log, backup và mẫu dữ liệu thử. Đặt trigger rà soát khi thêm trường, đổi mục đích, thêm consumer, đối tác, job, hệ thống lưu hoặc lịch retention.

## 10. Đầu ra của một data map có thể đánh giá được

Một bản đồ có thể lưu thành hình vẽ và một bảng metadata có liên kết. **Hình vẽ cho biết quan hệ; bảng giúp kiểm tra từng điểm và đường truyền**. Ví dụ bảng tối giản:

| Point ID | Hành động | Mục đích | Đầu vào → đầu ra | Owner / bên nhận | Control / trạng thái |
| --- | --- | --- | --- | --- | --- |
| P1 | Thu nhận và kiểm tra | Tạo đơn | Form → request hợp lệ | Order operations | Schema allowlist; cần kiểm tra log lỗi. |
| P3 | Chọn trường cho event | Kích hoạt giao vận | Order DB → queue | Integration team | Payload tối thiểu; đã có hợp đồng message. |
| P4 | Chuyển dữ liệu | Giao đơn | Queue → đối tác | Order operations / hãng vận chuyển | Giới hạn đơn và trường; cần xác minh điều kiện chia sẻ tiếp. |
| P5 | Tổng hợp | Báo cáo theo tỉnh | Order DB → bảng thống kê | Analytics owner | Bỏ định danh; cần kiểm tra nhóm nhỏ. |
| P7 | Xử lý hết hạn | Thực thi retention | DB/bản sao → xóa hoặc xử lý theo chính sách | Data owner và custodian | Có lịch; cần đối soát cache và restore. |

Các trạng thái “cần kiểm tra” là những **khoảng trống quản trị thực tế** cần giao người và xử lý, không nên tự ghi “đã bảo vệ” nếu chưa có bằng chứng.

### Kiểm tra chất lượng bản đồ

Một data map đáng tin cậy nên trả lời được các câu hỏi:

1. Có tìm được nơi **đầu tiên** tiếp nhận dữ liệu nhạy cảm và nơi **cuối cùng** giữ dữ liệu không?
2. Các điểm tạo dữ liệu dẫn xuất, gửi ra ngoài và tạo bản sao có hiển thị không?
3. Từng điểm có đầu vào, thao tác, đầu ra, mục đích và người chịu trách nhiệm không?
4. Nhãn phân loại có đi cùng dữ liệu tới nơi nhận; đầu ra có được đánh giá lại khi cần không?
5. Có lý do rõ cho mỗi trường, bản ghi, khoảng thời gian và bên nhận không?
6. Có xác định đường đi của log, backup, dữ liệu kiểm thử, file export và cache không?
7. Có control và bằng chứng thực thi ở các ranh giới quan trọng không?
8. Có biết thời điểm dữ liệu hết hạn và điểm nào chịu trách nhiệm xóa hoặc xử lý bản sao không?
9. Khi thêm API, consumer hoặc đối tác, có người cập nhật bản đồ và rà soát policy không?

## 11. Sai lầm thường gặp

| Sai lầm | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Chỉ vẽ database và các máy chủ. | Không thấy dữ liệu được dùng, biến đổi hay chia sẻ thế nào. | Thêm điểm xử lý và nhãn thao tác trên luồng. |
| Mọi bước trong một service được coi như nhau. | Bỏ qua sự khác biệt giữa đọc nội bộ và export ra đối tác. | Tách tại thay đổi mục đích, quyền, người nhận hoặc control. |
| Vẽ mọi hàm nhỏ nhất thành một nút. | Bản đồ quá phức tạp, khó sử dụng để ra quyết định. | Nhóm các thao tác có cùng mục đích và điều kiện bảo vệ. |
| Không thể hiện log và bản sao. | Tưởng đã xóa/bảo vệ đầy đủ dù dữ liệu còn ở kênh phụ. | Kiểm kê cả observability, cache, backup, test và file xuất. |
| Giữ nhãn dữ liệu nguồn cho mọi đầu ra mà không đánh giá. | Bỏ sót nguy cơ nhạy cảm tăng do join hoặc suy ra thông tin từ thống kê. | Đánh giá output trong ngữ cảnh thực tế. |
| Coi masking UI là loại bỏ dữ liệu. | API và kho trung gian vẫn chứa giá trị đầy đủ. | Thực thi lọc trường/bản ghi ở tầng phù hợp, kiểm tra quyền. |
| Ghi control ở tài liệu nhưng không kiểm chứng. | Sơ đồ và hệ thống thực tế khác nhau. | Ghi cơ chế, chủ trách nhiệm và bằng chứng kỹ thuật. |
| Không cập nhật sau thay đổi sản phẩm. | Bản đồ lỗi thời, bỏ sót điểm nhận mới. | Gắn rà soát data map vào quy trình thay đổi schema/tích hợp. |

## 12. Bài tập thực hành: xác định điểm xử lý còn thiếu

**Tình huống.** Nhóm xây dựng data map cho ứng dụng đặt lịch hẹn. Bản đồ hiện tại chỉ có các nút “Mobile app”, “Appointment API”, “Database” và “SMS provider”. Người dùng nhập tên, số điện thoại, nội dung yêu cầu và lịch hẹn. Nhóm phát triển còn có dashboard, log ứng dụng, backup hằng ngày và môi trường staging phục vụ kiểm thử.

Hãy thực hiện:

1. Liệt kê ít nhất tám điểm xử lý hoặc điểm tạo bản sao cần khảo sát, kể cả các kênh phụ.
2. Với từng điểm, xác định input → operation → output, mục đích, người vận hành và người nhận.
3. Đề xuất trường nào cần cho chức năng gửi tin nhắn nhắc lịch; trường nào có thể không cần chuyển cho SMS provider.
4. Đánh dấu ranh giới tin cậy và nơi phải kiểm tra phân quyền, masking, log, dữ liệu staging và retention.
5. Nêu ba bằng chứng kỹ thuật dùng để xác minh data map phản ánh đúng hệ thống thực.

### Gợi ý phân tích

Các điểm cần khảo sát có thể gồm: form thu thập; API kiểm tra schema; dịch vụ lưu lịch; dịch vụ tạo message nhắc lịch; adapter gửi SMS; trang dashboard đọc lịch; logger/tracer; công việc sao lưu; pipeline chuẩn bị dữ liệu staging; và job hết hạn lịch. Tùy kiến trúc thực tế, một số điểm có thể nằm cùng service hoặc một số không tồn tại.

Với luồng nhắc lịch, thường chỉ cần thông tin liên hệ và nội dung nhắc tối thiểu gắn với đúng lịch hẹn. Không nên mặc định gửi toàn bộ nội dung yêu cầu hay lịch sử người dùng đến SMS provider. Nếu nội dung yêu cầu có thông tin nhạy cảm, cần xác định mục đích và phạm vi hiển thị, log, dữ liệu kiểm thử và lịch xóa. Đối với staging, ưu tiên dữ liệu giả hoặc đã khử định danh được đánh giá phù hợp; với backup, ghi rõ thời hạn giữ và cách xử lý sau phục hồi.

**Ví dụ bằng chứng:** kiểm tra hợp đồng API và mẫu payload với dữ liệu giả, kiểm tra log/tracing bằng giá trị đánh dấu, kiểm thử quyền bằng tài khoản không liên quan đến lịch hẹn, soát cấu hình backup và kết quả tác vụ retention.

## 13. Ghi nhớ

**Điểm xử lý là đơn vị giúp data map chuyển từ sơ đồ “dữ liệu nằm ở đâu” thành bản đồ “dữ liệu được làm gì, vì sao và ai được nhận”.** Khi từng điểm có đầu vào, thao tác, đầu ra, owner, nhãn nhạy cảm, mục đích và control rõ ràng, người học có thể tìm chỗ cần giảm thu thập, lọc trường, masking, giới hạn chia sẻ, bảo vệ log và bản sao, áp dụng retention hoặc xóa. Một data map tốt phải được kiểm chứng bằng dữ liệu luồng thực tế và được cập nhật khi các điểm xử lý hoặc điều kiện sử dụng thay đổi.
