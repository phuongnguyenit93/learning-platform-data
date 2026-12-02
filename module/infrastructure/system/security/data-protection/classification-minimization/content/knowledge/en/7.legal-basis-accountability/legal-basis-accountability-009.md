# Security owner review: Rà soát bảo mật có trách nhiệm đối với dữ liệu

Một hệ thống có thể đã gắn nhãn dữ liệu nhạy cảm, khai báo mục đích thu thập và có chính sách xóa, nhưng nếu không ai xác minh rằng **các quy tắc này thật sự được thực thi** thì tài liệu chính sách có thể không phản ánh rủi ro thực tế. Ví dụ, dịch vụ tài khoản chỉ cần email để thông báo, song log vẫn ghi request body, kho phân tích giữ email gốc, còn bản sao dữ liệu được chuyển vào môi trường test mà chưa có giới hạn truy cập. Rà soát của **security owner** là một bước kiểm soát giúp phát hiện các khoảng trống đó trước và sau khi đưa hệ thống vào vận hành.

Bài học thuộc chương **Cơ sở và trách nhiệm** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong suốt vòng đời.

Sau bài học, người học có thể giải thích mục tiêu và ranh giới của security owner review; lập danh sách bằng chứng cần kiểm tra; phân biệt trách nhiệm bảo mật, chủ sở hữu dữ liệu và người phê duyệt cơ sở xử lý; đánh giá rủi ro còn lại, ghi quyết định và ngoại lệ; thiết lập điểm kiểm soát trước phát hành; đồng thời biết khi nào phải rà soát lại khi dữ liệu hoặc hệ thống thay đổi.

## 1. Security owner review là gì?

**Security owner review** là hoạt động rà soát có người chịu trách nhiệm được chỉ định, nhằm xác định liệu một luồng hoặc tài sản dữ liệu đã nhận diện và xử lý phù hợp các **rủi ro an ninh thông tin**, yêu cầu bảo vệ và chính sách liên quan hay chưa. Người rà soát cần kiểm tra **bằng chứng thực thi**, chỉ rõ thiếu sót, đưa ra điều kiện và ghi nhận quyết định có thể truy vết.

Trong một tổ chức, *security owner* có thể là người chịu trách nhiệm an ninh của một sản phẩm, kiến trúc sư bảo mật, trưởng nhóm an ninh hoặc một vai trò được ủy quyền. Tên chức danh khác nhau giữa các tổ chức; điều quan trọng là **thẩm quyền, phạm vi trách nhiệm, quyền yêu cầu sửa và cơ chế chuyển cấp** phải rõ ràng.

Một review tốt trả lời được:

1. **Đối tượng được rà soát là gì?** Asset, API, pipeline, export, bản sao, bên nhận, thay đổi chính sách hoặc hệ thống mới?
2. **Dữ liệu và mục đích nào liên quan?** Phân loại ra sao, có trường nhạy cảm nào, có mục đích đã phê duyệt không?
3. **Rủi ro ở đâu?** Thu thập thừa, mất nhãn, lộ qua log, chia sẻ rộng, giữ quá lâu, thiếu xác minh khi xóa?
4. **Biện pháp bảo vệ nào đang hoạt động?** Phân quyền, mã hóa, masking, giới hạn luồng, logging an toàn, retention, xóa?
5. **Đã kiểm chứng bằng gì?** Cấu hình, kết quả kiểm thử, bằng chứng từ data map, truy vấn, log đã giảm dữ liệu hoặc quy trình vận hành?
6. **Kết quả và trách nhiệm là gì?** Được chấp thuận trong phạm vi nào, phải sửa gì, ai sửa, khi nào kiểm tra lại?

Security owner review là một **cơ chế ra quyết định và xác minh**. Bản thân việc có chữ ký duyệt không chứng minh rằng dữ liệu đã an toàn.

### 1.1. Vị trí của review trong quản trị dữ liệu

```mermaid
flowchart TD
    A["Yêu cầu thu thập / xử lý / chia sẻ dữ liệu"] --> B["Data owner xác định nhu cầu và phạm vi"]
    B --> C["Privacy / legal kiểm tra điều kiện áp dụng"]
    C --> D["Nhóm kỹ thuật thiết kế kiểm soát"]
    D --> E["Security owner rà soát rủi ro và bằng chứng"]
    E --> F{"Đạt yêu cầu bảo mật?"}
    F -- "Có" --> G["Ghi phê duyệt có phạm vi, triển khai"]
    F -- "Cần sửa" --> H["Khắc phục / kiểm thử lại"]
    H --> E
    F -- "Rủi ro chưa thể chấp nhận" --> I["Dừng hoặc chuyển cấp"]
    G --> J["Giám sát, rà soát lại khi thay đổi"]
```

Sơ đồ mô tả một mô hình tổ chức khả thi, không phải quy trình bắt buộc cho mọi nơi. Những vai trò có thể tham gia song song. Một cá nhân có thể kiêm nhiệm nhưng nên kiểm soát xung đột lợi ích, đặc biệt khi người tạo thay đổi cũng muốn tự chấp thuận rủi ro còn lại.

## 2. Phân biệt security owner với các vai trò khác

Security owner không mặc nhiên có quyền quyết định rằng mọi hình thức xử lý dữ liệu đều hợp lệ. Cần tách **quyết định về mục đích và căn cứ**, **quyết định về rủi ro bảo mật** và **quyền chấp nhận rủi ro kinh doanh còn lại**.

| Vai trò | Trách nhiệm thường gặp | Điều không nên tự quyết ngoài thẩm quyền |
|---|---|---|
| **Business/data owner** | Xác định mục đích nghiệp vụ, tập dữ liệu cần thiết, người nhận và retention theo quy trình | Tự tuyên bố kiểm soát kỹ thuật đã hoạt động khi chưa có bằng chứng |
| **Privacy/legal hoặc người phụ trách điều kiện xử lý** | Đánh giá cơ sở, thông báo, quyền dữ liệu và các nghĩa vụ áp dụng | Dùng ý kiến về điều kiện xử lý thay thế kiểm thử bảo mật |
| **Security owner** | Xem xét phân loại, đường đi dữ liệu, kiểm soát truy cập, rò rỉ, masking, log, bản sao, xóa và rủi ro còn lại | Tự tạo cơ sở pháp lý hoặc mở rộng mục đích kinh doanh |
| **Engineering/technical owner** | Thiết kế, triển khai, kiểm thử và vận hành kiểm soát | Tự khẳng định mọi ngoại lệ chính sách đều được phê duyệt |
| **Data steward / catalog owner** | Duy trì metadata, lineage, nhãn và tình trạng inventory | Thay owner quyết định thay đổi mục đích không có thẩm quyền |
| **Risk owner / người được ủy quyền chấp nhận rủi ro** | Quyết định có chấp nhận rủi ro còn lại trong hạn mức và thời gian cho phép | Chấp nhận ngoại lệ cho nghĩa vụ không được phép miễn trừ |

**Ví dụ:** data owner đề xuất lưu nội dung ticket hỗ trợ trong 45 ngày vì mục đích giải quyết khiếu nại; bộ phận phụ trách điều kiện xử lý xác nhận yêu cầu áp dụng; security owner kiểm tra quyền xem ticket, mã hóa tệp đính kèm, log, backup và tác vụ xóa. Nếu rủi ro còn lại vượt thẩm quyền của security owner, phải chuyển đến người có quyền quyết định, không đơn giản đổi trạng thái thành `approved`.

### 2.1. RACI minh họa

Trong bảng dưới, **R** là người thực hiện, **A** là người chịu trách nhiệm cuối cùng cho quyết định cụ thể, **C** là người được tham vấn và **I** là người được thông báo. Đây chỉ là mẫu để điều chỉnh theo cơ cấu tổ chức.

| Hoạt động | Data owner | Security owner | Privacy/legal | Engineering |
|---|---|---|---|---|
| Xác định mục đích và dữ liệu tối thiểu | A/R | C | C | C |
| Xác nhận điều kiện xử lý áp dụng | C | C | A/R | I |
| Phân loại và mô tả asset | A | C | C | R |
| Thiết kế kiểm soát kỹ thuật | C | A/C | C | R |
| Kiểm thử masking, quyền và xóa | I | A/C | C | R |
| Đánh giá phát hiện an ninh | C | A/R | C | R |
| Chấp nhận rủi ro ngoài ngưỡng | A hoặc risk owner được ủy quyền | C | C | I |
| Vận hành job retention/xóa | A về chính sách | C | C | R |

Ở hàng “thiết kế kiểm soát kỹ thuật”, security owner có thể chịu trách nhiệm phê duyệt thiết kế trong phạm vi được giao, trong khi engineering chịu trách nhiệm triển khai. Tổ chức cần xác định rõ **mỗi quyết định chỉ có một chủ thể A phù hợp**, tránh dùng RACI máy móc để tạo nhiều người phê duyệt cuối cùng cho cùng một quyết định.

## 3. Khi nào phải thực hiện security owner review?

Nên có **điểm kích hoạt được công bố** thay vì chờ đến khi xảy ra sự cố.

- **Thêm nguồn thu thập:** form mới, SDK analytics, webhook, import từ đối tác hoặc thiết bị thu dữ liệu tự động.
- **Thêm dữ liệu nhạy cảm:** định danh cá nhân, vị trí chính xác, dữ liệu tài chính, nội dung tự do hoặc thuộc tính suy luận.
- **Thay đổi mục đích:** sử dụng lại dữ liệu cho phân tích, AI/ML, marketing hoặc một tác vụ mới khác mục đích ban đầu.
- **Mở rộng chia sẻ:** thêm vendor, xuất CSV, tạo API công khai, chia sẻ dữ liệu cho nhóm có quyền khác.
- **Thay đổi luồng/hạ tầng:** pipeline ETL, message queue, data warehouse, replication, chuyển vùng lưu hoặc công cụ observability.
- **Thay đổi bảo vệ:** bỏ masking, sửa phân quyền, thay cấu hình mã hóa, tăng thời hạn log, thay lịch backup.
- **Thay đổi retention/xóa:** đổi quy tắc xóa, soft delete, legal hold, cơ chế restore hoặc yêu cầu xóa dữ liệu.
- **Xảy ra sự cố hay phát hiện thiếu sót:** log lộ payload, xuất dữ liệu ngoài phạm vi, metadata phân loại sai, task xóa thất bại kéo dài.
- **Đến kỳ rà soát:** tài sản có rủi ro cao cần kiểm tra lại ngay cả khi chưa có thay đổi được khai báo.

Có thể áp dụng **mức độ rà soát tỷ lệ với rủi ro**: thay đổi nhỏ, không chạm dữ liệu nhạy cảm có thể qua review rút gọn; thay đổi liên quan dữ liệu hạn chế hoặc bên nhận mới đòi hỏi chứng cứ sâu hơn. Tiêu chí chọn mức rà soát phải được định nghĩa rõ để nhóm phát triển không tự hạ mức cho thay đổi của mình.

## 4. Hồ sơ đầu vào cần có trước khi review

Security owner không thể đánh giá đáng tin nếu yêu cầu chỉ ghi “tính năng đã xong” hoặc “dùng dữ liệu khách hàng”. Một **review package** tối thiểu cần liên kết tới:

| Đầu vào | Nội dung phải làm rõ | Rủi ro nếu thiếu |
|---|---|---|
| Phạm vi hệ thống | Tên dịch vụ, môi trường, kiến trúc, điểm vào/ra | Bỏ sót ranh giới tin cậy |
| Data inventory | Asset ID, schema, owner, dữ liệu nhạy cảm | Không biết tài sản cần bảo vệ |
| Classification | Nhãn tài sản/trường, nguồn và người phê duyệt | Dùng nhầm chính sách ít nghiêm ngặt |
| Collection map | Form, API, SDK, webhook, import và dữ liệu dẫn xuất | Không phát hiện nguồn thu thập thừa |
| Purpose và điều kiện xử lý | Mục đích đã duyệt, căn cứ/điều kiện cần kiểm tra, trường tối thiểu | Dữ liệu bị dùng ngoài phạm vi |
| Data flow và recipient | Producer, consumer, ranh giới, nơi lưu và nơi chia sẻ | Bỏ sót bên nhận hoặc bản sao |
| Thiết kế kiểm soát | Phân quyền, masking, mã hóa, validation, log | Chỉ có chính sách trên giấy |
| Retention/deletion | Mốc hết hạn, job, backup, xử lý sau restore | Dữ liệu tồn tại quá hạn |
| Evidence | Kết quả thử nghiệm, cấu hình, audit metadata | Không chứng minh được hiệu lực bảo vệ |
| Owner và thay đổi | Ai triển khai, ai phê duyệt, phiên bản và ngày phát hành | Không truy trách nhiệm khi có vấn đề |

Nếu một thành phần bắt buộc đang `unknown`, kết quả phù hợp thường là **yêu cầu bổ sung thông tin**. Không được suy từ việc “chưa thấy dữ liệu nhạy cảm” thành kết luận “không có dữ liệu nhạy cảm”.

### 4.1. Chất lượng bằng chứng

Bằng chứng có thể bao gồm: cấu hình policy có phiên bản, sơ đồ data flow đã xác minh, kết quả thử quyền bị từ chối, test che dữ liệu, kết quả purge tại search index, chính sách vòng đời object storage và quy trình xóa sau phục hồi backup.

Không cần đưa dữ liệu thật vào hồ sơ review. Dùng ID tài sản, dữ liệu thử giả lập, kết quả đã giảm định danh và link tới báo cáo được phân quyền. Các bằng chứng có thể chứa sơ đồ nội bộ hoặc thông tin bảo mật nhạy cảm cũng phải được bảo vệ và có retention riêng.

## 5. Những nội dung security owner phải kiểm tra

### 5.1. Kiểm kê và phân loại dữ liệu

Security owner cần xác định các **asset, trường nhạy cảm và nơi lưu dữ liệu** đã được kiểm kê đủ. Các trường trong payload API có thể khác mô tả trên form; các sự kiện tự động, request body bị ghi log và bản CSV export có thể không nằm trong sơ đồ nghiệp vụ.

Câu hỏi kiểm tra:

- Asset có ID, owner và phân loại được phê duyệt không?
- Các trường tự do có thể chứa dữ liệu nhạy cảm ngoài dự kiến không?
- Độ nhạy cảm có tiếp tục được bảo toàn qua sao chép, tổng hợp và xuất dữ liệu không?
- Nhãn mất, sai phiên bản hoặc không xác minh được có dẫn đến chặn hoặc rà soát không?

Nhãn phân loại là đầu vào của chính sách; **gắn nhãn không tự thay thế quyền truy cập và mã hóa**.

### 5.2. Thu thập và mục đích sử dụng

Xem xét từng `field + purpose`: dữ liệu có thật sự cần, có lựa chọn ít chi tiết hơn, endpoint có chặn trường không thuộc schema, SDK có tự động ghi thêm thuộc tính, và mọi mục đích xử lý tiếp đã được đánh giá chưa.

Security owner nên kiểm tra **các điều kiện xử lý đã được người có thẩm quyền xác nhận** và thử khả năng ngăn các truy cập sai mục đích. Việc quyết định căn cứ pháp lý thuộc vai trò có thẩm quyền tương ứng, không phải nội dung security owner tự phán định.

### 5.3. Truy cập và chia sẻ

Xác minh quyền theo tài khoản/dịch vụ/vai trò, giới hạn phạm vi bản ghi và trường, cơ chế xác thực, điều kiện mục đích và bên nhận. Một tài khoản có thể được phép vận hành database nhưng không đương nhiên được xuất email khách hàng để phân tích hoặc tiếp thị.

Kiểm tra cả các lối đi phụ: export CSV, BI, notebook, debug shell, backup console, tài khoản vendor, dashboard vận hành và bảng trung gian. Những nơi cho phép tạo bản sao hàng loạt có thể có rủi ro cao hơn một API trả về từng bản ghi.

### 5.4. Masking, dữ liệu kiểm thử và log

Cần phân biệt **che khi hiển thị** với **loại bỏ dữ liệu khỏi nơi không cần**. Nếu API đã masking email nhưng log còn nguyên request body, biện pháp che ở API chưa giải quyết được rủi ro.

Các kiểm tra quan trọng:

- Log không chứa mật khẩu, token, nội dung bí mật hoặc dữ liệu nhạy cảm không cần cho mục đích chẩn đoán.
- Traces và error reports không tự động sao chép payload chứa thông tin cá nhân.
- Môi trường dev/test ưu tiên dữ liệu giả lập; nếu phải dùng dữ liệu xuất từ production thì có quyền, mục đích, biến đổi, thời hạn và quy trình xóa được duyệt.
- Đầu ra tổng hợp hoặc pseudonymized được đánh giá nguy cơ tái nhận diện trước khi hạ mức phân loại.
- Người xem dashboard có quyền phù hợp; tính năng tải file không làm vô hiệu hóa masking.

### 5.5. Retention, xóa và bản sao

Một policy ghi “xóa sau 30 ngày” chưa đủ nếu không biết 30 ngày từ sự kiện nào, tác vụ nào thực hiện và dữ liệu còn trong những bản sao nào.

Cần xác minh ít nhất:

1. **Nguồn và mốc retention:** tạo bản ghi, đóng ticket, kết thúc hợp đồng, hết phiên hay sự kiện cụ thể.
2. **Cách xóa:** hard delete, purge, lifecycle rule, anonymization được kiểm chứng hoặc cơ chế khác có căn cứ.
3. **Tính đầy đủ:** database, cache, search index, data warehouse, object storage, queue/DLQ, bản export, log, backup và test data.
4. **Khả năng khôi phục:** sau restore, dữ liệu đã xóa trước đó không được đưa vào sử dụng trở lại ngoài chính sách.
5. **Ngoại lệ:** nghĩa vụ lưu giữ và legal hold có phạm vi, người duyệt, thời hạn và cơ chế rà soát.
6. **Bằng chứng hoàn tất:** trạng thái task, thời điểm, vị trí đã xử lý, lỗi cần retry và người chịu trách nhiệm.

Backup có thể có chu kỳ luân chuyển và cơ chế xóa khác hệ thống chính. Security owner phải yêu cầu mô tả rõ **khoảng tồn tại, bảo vệ và xử lý khi restore**, thay vì chấp nhận phát biểu “đã xóa hoàn toàn” không có căn cứ.

### 5.6. Giám sát và ứng phó

Rà soát cả khả năng **phát hiện vấn đề trong vận hành**:

- Có cảnh báo khi export bị từ chối hàng loạt, truy cập sai mục đích, thiếu nhãn hoặc tăng bất thường lượng dữ liệu thu thập không?
- Tác vụ xóa có theo dõi backlog, lỗi và thời gian hoàn tất?
- Có thể đối chiếu thay đổi policy với phiên bản ứng dụng và thời điểm áp dụng?
- Audit có đủ thông tin xác định actor, asset, hành động và quyết định mà không ghi payload nhạy cảm?
- Khi xuất hiện sự cố, ai tạm dừng luồng xử lý và kích hoạt quy trình phản ứng?

## 6. Quy trình review có thể thực hiện được

Một quy trình rõ ràng giúp đội phát triển biết cần chuẩn bị gì, còn người phê duyệt có căn cứ để quyết định.

```mermaid
flowchart TD
    A["Tạo yêu cầu review có ID và phạm vi"] --> B["Kiểm tra đủ hồ sơ, owner và asset"]
    B --> C{"Đủ bằng chứng bắt buộc?"}
    C -- "Không" --> D["REQUEST_CHANGES: bổ sung bằng chứng"]
    D --> B
    C -- "Có" --> E["Đánh giá đe dọa, dữ liệu nhạy cảm và luồng"]
    E --> F["Kiểm tra controls và kết quả thử nghiệm"]
    F --> G["Lập phát hiện, mức độ rủi ro, người xử lý"]
    G --> H{"Tất cả điều kiện bảo mật đã đạt?"}
    H -- "Đạt" --> I["APPROVED với phạm vi/phiên bản"]
    H -- "Cần sửa" --> J["REMEDIATION_REQUIRED"]
    J --> F
    H -- "Ngoại lệ/rủi ro vượt quyền" --> K["ESCALATE / BLOCK"]
    I --> L["Triển khai, giám sát và rà soát khi thay đổi"]
```

### Bước 1. Xác định phạm vi và thời điểm ra quyết định

Review phải ghi **change ID**, hệ thống, phiên bản, môi trường và những thay đổi cụ thể. Ví dụ: “Thêm endpoint xuất báo cáo đơn hàng theo tháng cho đối tác X”, không ghi chung “review bảo mật ứng dụng”.

Nên đặt điểm kiểm tra **trước khi dữ liệu được thu thập, gửi tới bên nhận hoặc phát hành tính năng mới**. Với luồng đang vận hành, có thể yêu cầu review khắc phục theo mức độ rủi ro, kèm hành động hạn chế ngay nếu phát hiện vấn đề nghiêm trọng.

### Bước 2. Kiểm tra phạm vi dữ liệu và điều kiện

Đối chiếu các nguồn, tài sản, classification, purpose, quyền, địa điểm lưu, downstream, retention. Nếu mục đích chưa được xác định hoặc căn cứ chưa có xác nhận của vai trò liên quan, review phải ghi **dependency chưa đạt** và không cấp kết luận chấp thuận xử lý vượt phạm vi.

### Bước 3. Đánh giá kịch bản rủi ro

Thay cho một nhận xét chung “có nguy cơ lộ dữ liệu”, mô tả **đường tấn công hoặc sai sót và hậu quả**:

> “Nhân viên có quyền đọc bảng báo cáo có thể dùng chức năng export để lấy email nguyên bản; file tải về không có kiểm soát retention, khiến thông tin cá nhân tồn tại ngoài hệ thống nguồn.”

Một phát hiện tốt liên hệ được **tài sản, đường truy cập, dữ liệu ảnh hưởng, điều kiện khai thác, mức rủi ro và biện pháp cần sửa**.

### Bước 4. Yêu cầu kiểm chứng kỹ thuật

Kiểm tra một số tình huống dương tính và âm tính: người được phép truy cập đúng trường, người không được phép bị từ chối; luồng hợp lệ giữ metadata cần thiết; không ghi payload vào log khi lỗi; task xóa được thử trên dữ liệu giả lập và có theo dõi đến tất cả nơi liên quan.

### Bước 5. Ghi phát hiện và xử lý

Với mỗi phát hiện, ghi severity theo quy ước tổ chức, chứng cứ, owner khắc phục, ngày cần hoàn tất, phương án sửa và tiêu chí nghiệm thu. Rủi ro không thể xử lý trong phạm vi review cần chuyển cấp đúng thẩm quyền. **Không dùng trạng thái “approved” để che những phát hiện chưa được giải quyết.**

### Bước 6. Quyết định có phạm vi và theo dõi sau duyệt

Một review đã duyệt nên gắn với **phiên bản thiết kế và policy cụ thể**. Nếu sau đó thêm trường nhạy cảm, mở rộng bên nhận hoặc đổi retention, phê duyệt cũ có thể không còn bao phủ thay đổi. Tổ chức cần xác định tác nhân kích hoạt rà soát lại và quy trình thu hồi/đóng phê duyệt cũ.

## 7. Các trạng thái review và quản lý ngoại lệ

Có thể dùng bộ trạng thái vận hành sau:

| Trạng thái | Ý nghĩa |
|---|---|
| `DRAFT` | Yêu cầu mới tạo, chưa đủ hồ sơ |
| `IN_REVIEW` | Đang kiểm tra rủi ro và bằng chứng |
| `REQUEST_CHANGES` | Thiếu chứng cứ hoặc cần sửa trước quyết định |
| `APPROVED` | Các điều kiện bảo mật trong phạm vi đã đánh giá đạt yêu cầu |
| `APPROVED_WITH_CONDITIONS` | Chỉ được triển khai khi các điều kiện xác định đã được đáp ứng và xác minh theo quy trình |
| `ESCALATED` | Có quyết định hoặc chấp nhận rủi ro cần cấp có thẩm quyền |
| `REJECTED` | Đề xuất không được chấp thuận trong phạm vi hiện tại |
| `EXPIRED` | Bản review hết hiệu lực hoặc thay đổi vượt phạm vi đã phê duyệt |

Nếu dùng `APPROVED_WITH_CONDITIONS`, phải xác định các điều kiện **cần hoàn tất trước phát hành** và điều kiện **theo dõi sau phát hành**. Không cho phép tự động triển khai khi vẫn thiếu điều kiện an toàn bắt buộc.

### 7.1. Risk acceptance khác với approval kỹ thuật

**Risk acceptance** là việc người có thẩm quyền quyết định chấp nhận rủi ro còn lại trong **phạm vi, thời hạn và điều kiện cụ thể**, với trách nhiệm theo dõi. Security owner có thể đề xuất cách giảm rủi ro hoặc báo mức rủi ro nhưng không mặc định là người có quyền chấp nhận mọi rủi ro.

Ví dụ, hệ thống cũ chưa hỗ trợ xóa một nhóm snapshot ngay lập tức. Có thể cần phương án tạm thời gồm mã hóa, hạn chế quyền, chu kỳ hết hạn, quy trình restore và mốc khắc phục. Việc chấp nhận giải pháp tạm phải có owner và thẩm quyền phù hợp; không được dùng ngoại lệ để miễn trừ nghĩa vụ bắt buộc hoặc che phạm vi dữ liệu không thể kiểm soát.

Mỗi ngoại lệ nên ghi: tài sản, lý do, rủi ro, biện pháp thay thế, người chấp nhận, thời hạn hết hiệu lực, điều kiện theo dõi, kế hoạch khắc phục và trigger đánh giá lại.

## 8. Mẫu hồ sơ security owner review

Ví dụ YAML sau minh họa một review cho luồng xuất báo cáo. Những giá trị là **giả định phục vụ học tập**, không thể dùng như bằng chứng phê duyệt thực tế.

```yaml
review_id: SEC-REVIEW-REPORT-2026-009
change_id: CHANGE-ORDER-EXPORT-042
system: order-platform
environment: production
scope:
  description: Export bao cao doanh thu theo thang cho finance
  source_assets:
    - commerce/orders
  output_asset: analytics/monthly-order-summary
  classification: CONFIDENTIAL
  requested_purpose: monthly_financial_reporting
  recipients:
    - internal-finance
  included_fields:
    - report_month
    - revenue_total
    - order_count
  excluded_fields:
    - customer_email
    - phone_number
    - full_shipping_address

responsibility:
  data_owner: commerce-data-owner
  security_reviewer: security-product-owner
  engineering_owner: reporting-team
  legal_condition_review_ref: CONDITION-REVIEW-042

checks:
  inventory_and_lineage: passed
  classification_review: passed
  purpose_and_field_scope: passed
  authorization_negative_tests: passed
  export_control: passed
  logging_redaction: passed
  retention_and_deletion: pending_evidence
  backup_restore_process: passed

findings:
  - id: SEC-FINDING-117
    severity: medium
    title: Chua co bang chung purge tai output storage
    remediation_owner: reporting-team
    status: open
    acceptance_criteria: Chung minh xoa output theo retention policy

decision:
  status: REQUEST_CHANGES
  reviewer: security-product-owner
  decided_on: "2026-11-30"
  conditions_before_release:
    - Hoan thanh evidence retention_and_deletion
  expires_on_change: true

evidence_refs:
  - TEST-EXPORT-PURPOSE-041
  - TEST-LOG-REDACTION-018
  - DATA-MAP-ORDER-2026-V4
```

Hồ sơ trên cố ý để `retention_and_deletion: pending_evidence` và `status: REQUEST_CHANGES`: có nhiều kiểm tra đã đạt **không đủ** để chấp thuận khi bằng chứng quan trọng vẫn thiếu. Khi sửa xong, reviewer cần xác nhận kết quả, cập nhật trạng thái và lưu lịch sử thay đổi; không xóa phát hiện khỏi audit.

Cách liên kết evidence bằng ID giúp hồ sơ review gọn và hạn chế sao chép dữ liệu nhạy cảm. Đường dẫn tài liệu chứng cứ cần quyền truy cập phù hợp.

## 9. Ví dụ kiểm soát ở cổng chia sẻ dữ liệu

Các hệ thống có thể tích hợp kết quả security review vào quy trình cấp phép chia sẻ hoặc triển khai. Mẫu pseudocode:

```text
authorizeDataExport(request, actor, destination):
    asset = inventory.getVerified(request.assetId)
    purpose = purposeRegistry.getApproved(request.purposeId)

    if asset is missing or purpose is missing:
        deny("Unknown asset or purpose")

    if not authorization.allows(actor, asset, purpose, destination):
        deny("Unauthorized actor, purpose or recipient")

    if not processingConditions.satisfied(asset, purpose, request):
        deny("Processing conditions not satisfied")

    review = securityReviews.findApplicableApprovedReview(
        changeId = request.changeId,
        assetId = asset.id,
        purposeId = purpose.id,
        fields = request.fields,
        recipient = destination,
        policyVersion = currentPolicyVersion()
    )

    if review is missing or review.hasUnmetReleaseConditions:
        deny("Security review does not cover this export")

    fields = minimizeFields(request.fields, purpose, asset)
    output = readAllowedRecordsAndFields(asset, actor, fields)
    protectedOutput = applyRequiredMasking(output, asset, purpose)

    if not receiverCanEnforcePolicies(destination, review):
        deny("Required controls missing at destination")

    registerOutputAssetAndRetention(protectedOutput, review, destination)
    deliverUnderApprovedControls(protectedOutput, destination)
    auditMetadataOnly(actor.id, asset.id, review.id, "export_allowed")
```

Pseudocode mô tả cách **tham chiếu một review có hiệu lực** như một điều kiện trong luồng xuất dữ liệu có rủi ro. Trong hệ thống thật, không phải mọi lần đọc đều phải truy vấn hệ thống quản lý review; có thể phát hành policy đã được phê duyệt xuống các điểm thực thi, kiểm tra phiên bản và thu hồi khi cần.

Những điểm cần nhớ:

- `review_id` hoặc `purpose_id` do client gửi không tự tạo quyền. Backend phải xác minh phạm vi, danh tính và trạng thái chính sách.
- Một review cho báo cáo tổng hợp **không cấp quyền** xuất danh sách email nguyên bản.
- Phê duyệt không thay thế kiểm soát runtime. Quyền đọc, masking, giới hạn bản ghi, người nhận và retention vẫn phải được áp dụng.
- Hệ thống phải xử lý trường hợp review hết hạn, bị thu hồi, thiếu bằng chứng hoặc policy đã đổi: ngăn hành động nằm ngoài phạm vi, đưa về quy trình rà soát.
- Audit ghi metadata về quyết định và định danh, không ghi payload nhạy cảm.

## 10. Tình huống thực tế: xuất dữ liệu hỗ trợ sang môi trường thử nghiệm

**Bối cảnh:** Một dịch vụ hỗ trợ khách hàng lưu ticket, email, tệp đính kèm và ghi chú tự do. Nhóm phát triển muốn sao chép dữ liệu production vào staging để tái hiện lỗi hiếm gặp. Họ đề xuất “ẩn email trên giao diện” và chỉ cho phép một số kỹ sư truy cập.

Security owner cần đánh giá:

1. **Mục đích:** tái hiện lỗi cụ thể có cần dữ liệu production thật không? Có thể tạo dữ liệu giả lập hoặc trích ra thông tin ít hơn không?
2. **Phạm vi:** những trường nào được yêu cầu? Có cần nội dung ghi chú tự do hoặc tệp đính kèm chứa dữ liệu nhạy cảm không?
3. **Nguồn và dòng dữ liệu:** đường export từ production đến staging, nơi tạo file tạm, logs, CI artifacts, snapshot, backup?
4. **Phân loại và masking:** che ở UI có đảm bảo giá trị thô không tồn tại trong DB staging, trace, log, file dump và tài khoản quản trị không?
5. **Quyền và môi trường:** quyền kỹ sư, service account, kết nối outbound, quyền của vendor và chính sách giữ dữ liệu?
6. **Retention:** staging và bản export tạm bị xóa khi nào, ai xác nhận, backup của staging có lưu bản sao không?
7. **Điều kiện xử lý:** sử dụng dữ liệu thật cho mục đích test có phù hợp các điều kiện đã được vai trò có thẩm quyền đánh giá không?

**Kết quả review hợp lý khi chưa đủ bằng chứng:** `REQUEST_CHANGES`. Yêu cầu nhóm kỹ thuật thử dữ liệu giả lập trước; nếu vẫn cần dữ liệu production, cung cấp phương án tạo bộ test đã giảm dữ liệu và masking tại nguồn, giới hạn quyền, không ghi payload, retention ngắn, quy trình xóa và chứng cứ kiểm thử. Chỉ đánh giá phê duyệt khi điều kiện cần thiết được xác minh.

Đây là ví dụ cho thấy một câu “đã masking dữ liệu” không thể thay thế việc rà soát **nơi tạo bản sao, ai có quyền và dữ liệu còn tồn tại bao lâu**.

### 10.1. Tiêu chí nghiệm thu mẫu

| Điều kiện | Kiểm chứng mong đợi |
|---|---|
| Không thu dữ liệu thừa | Export loại bỏ trường không cần để tái hiện lỗi |
| Dữ liệu còn nhạy cảm được bảo vệ | Kiểm tra dữ liệu lưu thực tế và quyền truy cập, không chỉ UI |
| Môi trường test bị cô lập | Quyền, mạng và tài khoản dịch vụ đáp ứng cấu hình đã duyệt |
| Không lộ trong log/trace | Bài test cố ý gây lỗi không đưa dữ liệu nhạy cảm vào observability |
| Có retention và xóa | TTL/job xóa, xóa file tạm, giám sát backup và kết quả hoàn tất |
| Có owner và quyết định | Review ID, evidence, điều kiện, người phụ trách và ngày rà soát |

## 11. Kiểm thử và đo hiệu quả security owner review

Chỉ số “bao nhiêu request đã được duyệt” không phản ánh chất lượng của cơ chế kiểm soát. Nên đo:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ thay đổi nhạy cảm có review trước phát hành | Mức bao phủ checkpoint an ninh |
| Tỷ lệ review có đủ inventory, purpose, lineage và classification | Chất lượng đầu vào |
| Tỷ lệ phát hiện có owner, deadline và acceptance criteria | Khả năng khắc phục có trách nhiệm |
| Số phát hiện quá hạn hoặc bị mở lại | Rủi ro tích tụ và chất lượng xử lý |
| Số ngoại lệ đã hết hạn nhưng vẫn còn hiệu lực | Nguy cơ chấp nhận rủi ro vô thời hạn |
| Tỷ lệ kiểm soát đã được thử nghiệm độc lập | Độ tin cậy của bằng chứng |
| Tỷ lệ thay đổi schema/recipient kích hoạt rà soát lại | Khả năng bám sát hệ thống thật |
| Thời gian từ phát hiện đến khắc phục/xác minh | Hiệu quả vận hành |
| Tỷ lệ dữ liệu quá hạn được xóa ở các kho liên quan | Hiệu lực retention, không chỉ tài liệu |
| Số sự cố lộ dữ liệu qua export/log/test | Phản hồi thực tế về chất lượng kiểm soát |

Các thử nghiệm quan trọng:

- **Thiếu owner:** tạo yêu cầu review không có data owner hoặc security reviewer, bảo đảm không tự chuyển thành `APPROVED`.
- **Thiếu bằng chứng:** bỏ kết quả test xóa hoặc redaction trong gói review và xác nhận phát hiện còn mở.
- **Vượt phạm vi:** dùng review cho báo cáo tổng hợp để export email gốc; hệ thống từ chối.
- **Sai mục đích:** thay `purpose_id` từ thông báo tài khoản sang marketing mà không qua đánh giá; không cấp quyền mới.
- **Thêm bên nhận:** sau phê duyệt thêm vendor mới; review cũ không tự bao phủ luồng đó.
- **Thay đổi schema:** thêm một cột dữ liệu nhạy cảm; bắt buộc đánh giá lại classification và biện pháp bảo vệ.
- **Ngoại lệ hết hạn:** hết ngày phê duyệt rủi ro tạm thời; hệ thống cảnh báo hoặc chặn theo quy trình.
- **Log/test:** gây lỗi có payload giả lập chứa trường nhạy cảm; log/trace không giữ giá trị không cần thiết.
- **Xóa/restore:** thử job xóa và khôi phục backup có bản ghi đã xóa; kiểm tra áp dụng lại quy tắc và ngăn dữ liệu sống lại ngoài chính sách.
- **Thu hồi review:** hủy một phê duyệt; tác vụ chia sẻ mới theo policy đó không còn được thực hiện.

## 12. Sai lầm thường gặp

1. **Duyệt dựa trên mô tả tính năng mà không xem data flow.** Sẽ bỏ sót log, export, backup, test và bên nhận.
2. **Nhầm review bảo mật với xác nhận toàn bộ điều kiện pháp lý.** Mỗi quyết định cần người có thẩm quyền đúng chức năng.
3. **Chỉ kiểm tra tài liệu, không kiểm thử hành vi.** Metadata ghi “masked” nhưng API/log vẫn trả email thật.
4. **Một lần phê duyệt áp dụng mãi mãi.** Schema, mục đích, người nhận, hạ tầng và retention có thể thay đổi.
5. **Bỏ qua dữ liệu suy diễn và trường tự do.** Có thể tạo ra hoặc vô tình chứa thông tin nhạy cảm cao hơn dự kiến.
6. **Ghi trạng thái approved khi phát hiện bắt buộc còn mở.** Làm mất ý nghĩa của kiểm soát phát hành.
7. **Chấp nhận rủi ro không có hạn.** Thiếu người chịu trách nhiệm, thời gian hết hiệu lực và kế hoạch khắc phục.
8. **Dùng một chữ ký thay cho kiểm soát runtime.** Quản trị phê duyệt chỉ có ý nghĩa khi được nối với policy và enforcement.
9. **Chỉ yêu cầu sửa ở hệ thống chính.** Các bản sao, log, DLQ, data warehouse, export, test và backup tiếp tục lưu dữ liệu.
10. **Đưa payload thật vào bằng chứng.** Hồ sơ review trở thành nơi tập trung bí mật và dữ liệu cá nhân không cần thiết.
11. **Mơ hồ về người chấp nhận rủi ro.** Người review kỹ thuật không nhất thiết có quyền chấp thuận việc vượt ngưỡng rủi ro của tổ chức.
12. **Không có quy trình rà soát lại sau sự cố.** Những kiểm soát từng được duyệt có thể đã thất bại và cần thay đổi.

## 13. Bài tập áp dụng

**Bối cảnh:** Một nền tảng quản lý thành viên thu tên, email, số điện thoại, lịch sử giao dịch và ghi chú hỗ trợ. Đội phát triển muốn tạo dashboard phân tích hành vi thành viên, đồng bộ dữ liệu sang một nhà cung cấp BI, bật log request đầy đủ để debug và sao chép cơ sở dữ liệu production sang test để thử pipeline. Data owner nói rằng việc sử dụng này sẽ “giúp nâng cao dịch vụ”, nhưng chưa có mô tả trường dữ liệu tối thiểu hoặc lịch xóa bản sao.

Hãy đóng vai security owner và thực hiện:

1. Xác định **tài sản, nguồn thu thập, mục đích, bên nhận, trường nhạy cảm và các bản sao** cần có trong review package.
2. Chỉ ra ít nhất sáu rủi ro cụ thể từ luồng BI, log request và dữ liệu test; gắn mỗi rủi ro với một kiểm soát hoặc bằng chứng có thể kiểm tra.
3. Nêu câu hỏi nào thuộc **data owner**, **privacy/legal**, **security owner** và **engineering**, phân biệt người đề xuất xử lý với người chấp nhận rủi ro.
4. Thiết kế dashboard tối thiểu có thể đạt mục đích thống kê mà không cần xuất email, số điện thoại hoặc ghi chú gốc; đánh giá rủi ro nhóm có ít bản ghi.
5. Lập bảng gồm `finding_id`, `severity`, `remediation_owner`, `acceptance_criteria`, `status` cho ít nhất ba phát hiện.
6. Đề xuất quyết định review ban đầu và các điều kiện cần đạt **trước phát hành**. Nếu có yêu cầu ngoại lệ, ghi ai có quyền chấp nhận, phạm vi và ngày hết hiệu lực.
7. Chọn bốn kiểm thử âm tính: tài khoản sai mục đích, export trường ngoài phạm vi, request gây lỗi có dữ liệu nhạy cảm và truy cập bản sao test sau thời hạn.
8. Xác định các thay đổi tương lai nào bắt buộc kích hoạt review lại, kể cả thêm cột nhạy cảm, đổi vendor và tăng thời gian lưu.

**Gợi ý hướng giải:** Với bối cảnh hiện tại, trạng thái phù hợp là `REQUEST_CHANGES` vì mục đích, dữ liệu tối thiểu, quyền chia sẻ và retention chưa được xác định hoặc kiểm chứng đầy đủ. Cần đánh giá tính tương thích của mục đích BI và điều kiện xử lý bởi vai trò có thẩm quyền; nhóm kỹ thuật phải giới hạn dữ liệu export, giảm chi tiết hoặc tổng hợp trước khi chia sẻ, tắt logging payload nhạy cảm, ưu tiên dữ liệu test giả lập và thiết kế purge có chứng cứ. Security owner ghi phát hiện, yêu cầu kiểm thử và phê duyệt trong phạm vi được giao sau khi điều kiện đạt, đồng thời chuyển cấp các rủi ro còn lại vượt thẩm quyền.

**Ghi nhớ:** *Security owner review* giúp biến các yêu cầu phân loại, tối thiểu hóa và trách nhiệm xử lý dữ liệu thành **một quyết định an ninh có bằng chứng và có người chịu trách nhiệm**. Review phải kiểm tra mục đích đã được xác nhận, data asset, luồng chia sẻ, masking, phân quyền, retention, xóa, log, backup và dữ liệu test. Quyết định phải có phạm vi, điều kiện, phiên bản và cơ chế rà soát lại; khi thiếu chứng cứ hoặc rủi ro vượt thẩm quyền, cần yêu cầu khắc phục hoặc chuyển cấp trước khi triển khai.
