# Xây dựng nền tảng tự phục vụ có giới hạn và kiểm soát phù hợp

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tự phục vụ với việc cấp quyền quản trị rộng cho mọi nhóm dữ liệu.
- Thiết kế các đường đi chuẩn để tạo pipeline, biến đổi dữ liệu và công bố sản phẩm dữ liệu.
- Đặt giới hạn về quyền truy cập, chất lượng, tài nguyên và chi phí ở đúng nơi thực thi.
- Tổ chức quy trình ngoại lệ, vận hành, thu hồi và đánh giá hiệu quả của nền tảng.

Trong kỹ thuật dữ liệu, nền tảng tự phục vụ giúp các nhóm miền chủ động xây dựng luồng thu thập theo lô hoặc thời gian thực, chạy biến đổi bằng dbt hoặc Spark, và cung cấp dữ liệu cho người dùng khác. Nhóm nền tảng chịu trách nhiệm biến hạ tầng cùng các yêu cầu quản trị thành những khả năng dễ dùng, có thể kiểm chứng và vận hành ổn định.

## 1. Tự phục vụ cần một ranh giới rõ ràng

Một nền tảng có thể cho người dùng tự tạo môi trường phát triển, khai báo nguồn dữ liệu, sinh pipeline từ mẫu, xem chất lượng và yêu cầu quyền truy cập. Điều đó không đồng nghĩa người dùng được tự quyết mọi loại nguồn, quyền, vùng lưu trữ hoặc mức tài nguyên.

Ví dụ, nhóm bán hàng muốn công bố bảng doanh thu hằng ngày. Thay vì gửi nhiều phiếu hỗ trợ để xin kho lưu trữ, tài khoản chạy tác vụ và lịch điều phối, nhóm chọn mẫu pipeline theo lô, khai báo nguồn đã được chấp thuận, chọn kích thước thực thi và gửi hợp đồng dữ liệu. Nền tảng tạo các thành phần cần thiết trong phạm vi quyền của nhóm.

Ba vấn đề phải được giải quyết đồng thời:

1. **Tự chủ:** nhóm miền không phải chờ người khác thực hiện mọi thao tác thông thường.
2. **An toàn:** nhóm chỉ được thao tác trên dữ liệu và tài nguyên phù hợp với trách nhiệm.
3. **Khả năng vận hành:** mỗi tài nguyên có chủ sở hữu, dấu vết thay đổi, giới hạn sử dụng và cách xử lý sự cố.

Nếu mọi yêu cầu đều phải được duyệt thủ công, nền tảng chỉ chuyển hàng đợi hỗ trợ sang một giao diện đẹp hơn. Nếu mọi yêu cầu đều được thực hiện ngay, nền tảng dễ tạo ra đặc quyền dư thừa, dữ liệu không rõ nguồn gốc và chi phí khó kiểm soát.

### 1.1. Xác định đơn vị tự phục vụ

Đừng bắt đầu bằng câu hỏi “cần xây cổng giao diện nào?”. Hãy xác định người dùng cần hoàn thành công việc gì và đầu ra nào thể hiện việc đó đã thành công.

| Khả năng | Đầu vào người dùng cung cấp | Đầu ra được kiểm chứng |
|---|---|---|
| Tạo không gian phát triển | Nhóm, mục đích, thời hạn | Không gian cô lập, quyền đúng phạm vi, thời điểm hết hạn |
| Tạo pipeline theo lô | Nguồn đã duyệt, lịch, hợp đồng đầu ra | Luồng điều phối, danh tính chạy, kiểm thử, nhật ký |
| Tạo luồng thời gian thực | Luồng nguồn, yêu cầu độ trễ, quy tắc xử lý | Tác vụ, vị trí checkpoint, giám sát độ trễ và lỗi |
| Công bố sản phẩm dữ liệu | Chủ sở hữu, phiên bản, mô tả, SLO | Điểm truy cập đã kiểm tra, mục lục dữ liệu, kênh hỗ trợ |
| Xin quyền tiêu thụ | Sản phẩm, mục đích, thời hạn | Quyền có phạm vi, có ngày hết hạn và có bản ghi quyết định |

Một sản phẩm dữ liệu ở đây bao gồm dữ liệu cùng hợp đồng, thông tin sở hữu, chất lượng, cách truy cập và cam kết vận hành. Chỉ tạo được một bảng chưa đủ để coi là đã công bố một sản phẩm.

## 2. Thiết kế đường đi chuẩn và phân tầng rủi ro

**Đường đi chuẩn** là tập hợp mẫu, lựa chọn mặc định và bước kiểm tra đã được nhóm nền tảng duy trì. Người dùng có thể hoàn thành tác vụ phổ biến mà không cần hiểu mọi chi tiết hạ tầng.

Ví dụ đường đi chuẩn cho biến đổi dữ liệu:

1. Chọn mẫu dự án dbt hoặc Spark được hỗ trợ.
2. Chọn nguồn từ mục lục mà danh tính hiện tại có thể yêu cầu sử dụng.
3. Khai báo mô hình, kiểm thử, lịch chạy và chủ sở hữu.
4. Xem bản kế hoạch: tài nguyên nào được tạo, quyền nào được cấp, giới hạn nào áp dụng.
5. Vượt qua kiểm tra tự động và phê duyệt nếu loại yêu cầu cần phê duyệt.
6. Triển khai, chạy thử, kiểm tra kết quả trước khi mở cho người tiêu thụ.

Đường đi chuẩn nên có ít lựa chọn hợp lý thay vì hàng chục tùy chọn hạ tầng tự do. Chẳng hạn, cho phép chọn ba cấu hình thực thi đã định nghĩa thay vì nhập một số worker bất kỳ. Người dùng vẫn có lối đề nghị cấu hình đặc biệt.

### 2.1. Tự động hóa theo mức rủi ro

| Tình huống | Cách xử lý đề xuất | Điều kiện quan trọng |
|---|---|---|
| Tạo sandbox ngắn hạn từ dữ liệu tổng hợp | Tự động | Có hạn mức và tự hết hạn |
| Triển khai pipeline dùng nguồn nội bộ đã duyệt | Tự động sau kiểm tra | Danh tính, môi trường, hợp đồng và quyền đều hợp lệ |
| Cấp quyền dữ liệu nhạy cảm | Cần chủ dữ liệu duyệt | Có mục đích, thời hạn, phạm vi và hạn chế đầu ra |
| Tăng mạnh tài nguyên hoặc chạy backfill lớn | Cần duyệt ngoại lệ | Có dự toán, cửa sổ chạy và cách dừng |
| Xuất dữ liệu sang đích chưa được chấp thuận | Chặn | Không cho phép vượt qua chỉ bằng một trường cấu hình |
| Đọc chéo miền hoặc thay đổi hợp đồng gây mất tương thích | Xem xét tác động | Có chủ sở hữu liên quan và kế hoạch chuyển đổi |

Các mức trên là ví dụ thiết kế, không phải quy định chung cho mọi tổ chức. Cần điều chỉnh theo loại dữ liệu, nghĩa vụ thực tế và năng lực vận hành.

Một ngoại lệ được chấp thuận phải có phạm vi và thời hạn. Phê duyệt tăng tài nguyên cho một lần backfill không trở thành quyền tăng tài nguyên vĩnh viễn cho mọi tác vụ của nhóm.

## 3. Kiến trúc tham chiếu: trải nghiệm thống nhất, thực thi nhiều lớp

Có thể chia nền tảng thành ba mặt phẳng:

- **Mặt phẳng trải nghiệm:** cổng tự phục vụ, API hoặc CLI. Thu thập đầu vào và giải thích kết quả.
- **Mặt phẳng điều khiển:** xác thực, phân quyền, kiểm tra chính sách, quản lý trạng thái, điều phối cấp phát, lưu dấu vết.
- **Mặt phẳng dữ liệu:** kho dữ liệu hoặc lakehouse, bộ máy SQL, Spark, hệ thống thu thập và xử lý luồng, công cụ biến đổi và điều phối.

```mermaid
flowchart TD
    U[Nhóm sản xuất hoặc tiêu thụ dữ liệu] --> E[Cổng / API / CLI]
    E --> A[Xác thực và phân quyền]
    A --> P[Kiểm tra chính sách và hạn mức]
    P --> W[Quy trình cấp phát và quản lý trạng thái]
    W --> B[Pipeline theo lô / dbt / Spark]
    W --> S[Pipeline thời gian thực]
    B --> D[Kho dữ liệu / Lakehouse]
    S --> D
    D --> C[Điểm truy cập sản phẩm dữ liệu]
    W --> M[Metadata và nhật ký kiểm toán]
    B --> O[Chất lượng, lineage và quan sát]
    S --> O
    O --> M
```

Sơ đồ không ngụ ý rằng mọi lưu lượng dữ liệu phải đi qua cổng. Cổng có thể chỉ quản lý yêu cầu; truy vấn thực tế chạy trực tiếp tại bộ máy dữ liệu bằng danh tính đã được cấp quyền.

Đây là lý do kiểm soát ở giao diện chưa đủ. Nếu API, tài khoản chạy pipeline hoặc bộ máy dữ liệu bỏ qua cùng ràng buộc, người dùng có thể vượt giới hạn dù giao diện chỉ hiển thị các lựa chọn an toàn.

### 3.1. Điểm kiểm soát và điểm thực thi

**Điểm quyết định chính sách** đánh giá ai được làm gì, với tài nguyên nào và trong điều kiện nào. **Điểm thực thi** áp dụng quyết định đó, chẳng hạn từ chối truy vấn, giới hạn tài nguyên hoặc không tạo tác vụ.

Một quyết định chỉ hữu ích khi:

- Dựa trên thuộc tính từ nguồn đáng tin cậy.
- Được gắn với đúng danh tính, tài nguyên, môi trường và hành động.
- Không thể bị thay đổi bằng cách gửi trực tiếp một yêu cầu khác.
- Được kiểm tra lại khi điều kiện quan trọng đã thay đổi.

Ví dụ, cổng có thể xác nhận nhóm được đọc một nguồn hôm nay. Nếu quyền bị thu hồi trước lúc tác vụ được chạy vào ngày mai, trình thực thi phải sử dụng trạng thái quyền còn hiệu lực, không dùng mãi quyết định cũ.

## 4. Biến yêu cầu quản trị thành guardrail kiểm chứng được

**Guardrail** là ràng buộc giúp người dùng tự làm việc trong một phạm vi được chấp thuận. Một dòng hướng dẫn trong tài liệu chưa phải guardrail nếu không có cách phát hiện hoặc ngăn vi phạm.

### 4.1. Ba loại kiểm soát

| Loại | Vai trò | Ví dụ |
|---|---|---|
| Phòng ngừa | Ngăn hành động không hợp lệ | Chặn đích xuất ngoài danh sách cho phép; không cấp quyền ghi vào vùng nguồn |
| Phát hiện | Nhận biết vấn đề đã xảy ra hoặc đang hình thành | Cảnh báo chất lượng, chi phí bất thường, quyền không còn chủ sở hữu |
| Khắc phục | Đưa hệ thống về trạng thái chấp nhận được | Thu hồi quyền hết hạn, cách ly đầu ra lỗi, tạm ngừng tác vụ |

Không nên lấy cảnh báo thay cho biện pháp phòng ngừa ở rủi ro cần chặn trước. Ví dụ, gửi email sau khi xuất dữ liệu nhạy cảm không thay thế được kiểm soát quyền xuất.

### 4.2. Một bảng kiểm soát mẫu

| Rủi ro | Trước khi triển khai | Khi chạy | Khi kết thúc hoặc hết hạn |
|---|---|---|---|
| Quyền quá rộng | Chỉ sinh quyền tối thiểu từ nguồn đã duyệt | Xác thực tại kho dữ liệu, kiểm tra chính sách hàng/cột | Thu hồi quyền và rà soát phụ thuộc |
| Dữ liệu lỗi | Kiểm tra schema và hợp đồng | Kiểm thử chất lượng, cách ly bản ghi hoặc phiên bản lỗi | Ghi nhận tác động, sửa và phát hành lại |
| Vượt tài nguyên | Chọn cấu hình chuẩn, giữ chỗ hạn mức | Giới hạn đồng thời, thời gian chạy, tài nguyên | Giải phóng phần giữ chỗ, tổng hợp sử dụng |
| Không rõ nguồn gốc | Bắt buộc khai báo đầu vào và chủ sở hữu | Thu lineage thực tế và phiên bản mã | Đối chiếu khoảng trống metadata |
| Rò rỉ bí mật | Không nhận mật khẩu trong manifest | Cấp thông tin xác thực ngắn hạn qua cơ chế bí mật | Hết hạn hoặc thu hồi thông tin xác thực |
| Tài nguyên bị bỏ quên | Bắt buộc thời hạn hoặc quy trình gia hạn | Theo dõi hoạt động và chủ sở hữu | Vô hiệu hóa theo chính sách, xóa theo quy trình lưu giữ |

Thiết kế kiểm soát phải ghi rõ bằng chứng nào chứng minh nó hoạt động. “Có RBAC” quá mơ hồ; “danh tính của nhóm A không thể đọc bảng nguồn của nhóm B qua cả SQL và Spark” là điều có thể kiểm thử.

## 5. Danh tính, quyền truy cập và cô lập

### 5.1. Tách người yêu cầu khỏi danh tính thực thi

Một pipeline không nên chạy bằng tài khoản cá nhân của người tạo hoặc bằng tài khoản quản trị dùng chung.

Nên có:

- Danh tính người dùng để truy nguyên ai yêu cầu và phê duyệt.
- Danh tính tác vụ với quyền tối thiểu để đọc nguồn và ghi đúng đích.
- Danh tính cấp phát riêng cho các thao tác quản lý tài nguyên.
- Danh tính hỗ trợ có phạm vi hẹp; quyền khẩn cấp được cấp ngắn hạn và ghi nhận riêng.

Quyền cấp phát thường mạnh hơn quyền chạy pipeline. Không đưa thông tin xác thực cấp phát vào container hoặc notebook của người dùng.

### 5.2. Kết hợp vai trò và thuộc tính

Quyền theo vai trò phù hợp cho các nhóm như người tạo pipeline, người tiêu thụ, chủ dữ liệu và người vận hành. Khi cần xét thêm miền, môi trường, độ nhạy cảm hoặc thời hạn, có thể kết hợp chính sách theo thuộc tính.

Ví dụ quyết định đọc một sản phẩm có thể cần đồng thời:

- Người yêu cầu đang thuộc nhóm được chấp thuận.
- Mục đích sử dụng phù hợp với chính sách của sản phẩm.
- Quyền chưa hết hạn.
- Môi trường thực thi và đích xuất nằm trong phạm vi cho phép.
- Những cột nhạy cảm được che hoặc bị loại bỏ theo quyền thực tế.

Thuộc tính “thuộc nhóm tài chính” phải đến từ hệ thống danh tính, không đến từ trường người dùng tự nhập. Tương tự, mức phân loại của nguồn phải đến từ metadata đã được quản trị, không chỉ từ khai báo của người muốn đọc nguồn đó.

### 5.3. Cô lập theo nhiều chiều

Cần xem xét riêng:

- **Dữ liệu:** namespace, catalog, bảng, vùng lưu trữ và khóa truy cập.
- **Tính toán:** hàng đợi, nhóm tài nguyên, hạn mức đồng thời, quyền chạy mã.
- **Môi trường:** phát triển, kiểm thử và sản xuất.
- **Mạng và đầu ra:** nguồn có thể kết nối, đích được phép ghi hoặc tải xuống.
- **Bí mật:** cơ chế cấp và phạm vi truy cập thông tin xác thực.

Namespace khác nhau không tự tạo ra cô lập bảo mật. Phải kiểm chứng quyền tại các lớp thực tế, kể cả đường truy cập trực tiếp vào lưu trữ. Với Spark chạy mã tùy ý, quyền đọc của danh tính tác vụ và khả năng kết nối ra ngoài đặc biệt quan trọng.

Dữ liệu nhạy cảm được sao chép sang môi trường phát triển vẫn là dữ liệu nhạy cảm. Giải pháp ưu tiên có thể là dữ liệu tổng hợp hoặc dữ liệu đã giảm nhạy cảm được kiểm chứng, thay vì cấp bản sao sản xuất rộng rãi.

## 6. Đặt hợp đồng tự phục vụ ổn định

Manifest giúp biểu diễn yêu cầu dưới dạng có phiên bản và có thể kiểm tra tự động. Ví dụ sau chỉ là định dạng minh họa, không phải cấu hình của một dịch vụ cụ thể:

```yaml
apiVersion: data-platform.example/v1
kind: DataProductRequest
metadata:
  name: daily-sales
spec:
  ownerTeam: commerce-analytics
  environment: development
  template:
    name: batch-transform
    version: "2"
  sourceRefs:
    - governed-orders-v1
  output:
    productName: sales-daily
    contractVersion: "1"
  execution:
    engine: dbt
    sizeClass: small
    schedule: daily
  lifecycle:
    expiresAfterDays: 14
  quality:
    requiredChecks:
      - order_id_not_null
      - order_id_unique
      - revenue_non_negative
  support:
    teamRef: commerce-data-oncall
```

Những trường này thể hiện mong muốn, chưa phải sự thật đã được xác thực. Máy chủ phải:

1. Kiểm tra phiên bản schema và từ chối trường không hỗ trợ.
2. Xác minh người yêu cầu được đại diện cho `ownerTeam`.
3. Tra nguồn từ danh mục tin cậy và xác định phân loại dữ liệu.
4. Tính phân loại đầu ra theo chính sách; không cho tự hạ phân loại bằng manifest.
5. Ánh xạ `sizeClass` sang giới hạn thực, không cho người dùng ghi đè phía dưới.
6. Xác minh nhóm hỗ trợ tồn tại và có trách nhiệm nhận cảnh báo.
7. Sinh cấu hình thực thi, quyền và metadata từ mẫu đã kiểm soát.

Một manifest đã qua kiểm tra cú pháp vẫn có thể không hợp lệ về quyền hoặc nghiệp vụ. Ví dụ, `sourceRefs` đúng định dạng không chứng minh nhóm được phép đọc nguồn.

### 6.1. Kế hoạch trước khi áp dụng

Trước khi cấp phát, nên trả về bản kế hoạch dễ đọc:

- Tài nguyên sẽ tạo hoặc thay đổi.
- Nguồn được đọc và đích được ghi.
- Quyền được cấp cho từng danh tính.
- Hạn mức, thời hạn và cơ chế thu hồi.
- Kiểm tra bắt buộc và phê duyệt còn thiếu.
- Ước lượng chi phí kèm giả định, không trình bày như hóa đơn chắc chắn.

Nếu bản kế hoạch thay đổi sau phê duyệt, cần đánh giá lại theo chính sách. Không dùng phê duyệt cho nguồn A để thực hiện một yêu cầu đã bị sửa thành nguồn B.

## 7. Luồng xử lý phải chịu được lỗi và yêu cầu lặp

Cấp phát thường gồm nhiều bước: tạo namespace, tạo danh tính, gắn quyền, đăng ký lịch, thiết lập kiểm thử và ghi metadata. Một bước thất bại có thể để lại tài nguyên dở dang.

Một vòng đời đơn giản:

```text
DRAFT -> VALIDATED -> PENDING_APPROVAL -> APPROVED
                 \-> APPROVED                |
                                              v
                                        PROVISIONING
                                          /       \
                                       READY     FAILED
                                         |
                                      SUSPENDED
                                         |
                                      ARCHIVED
```

Nhánh không cần phê duyệt có thể đi từ `VALIDATED` sang `APPROVED` theo chính sách. `APPROVED` không có nghĩa là bỏ qua kiểm tra quyền còn hiệu lực trước cấp phát hoặc chạy tác vụ.

- `READY` chỉ được ghi khi kiểm tra hậu cấp phát đã đạt.
- `FAILED` cần thông tin phần nào đã hoàn thành, phần nào cần bù trừ hoặc thử lại.
- `SUSPENDED` ngăn sử dụng theo chính sách nhưng không đồng nghĩa xóa dữ liệu.
- `ARCHIVED` lưu metadata cần thiết và kết thúc vòng đời hoạt động.

### 7.1. Idempotency và hạn mức

Người dùng có thể bấm gửi hai lần hoặc ứng dụng có thể gửi lại sau khi hết thời gian chờ. Nền tảng cần khóa idempotency gắn với danh tính, môi trường và nội dung chuẩn hóa của yêu cầu.

- Cùng khóa và cùng nội dung: trả lại kết quả hoặc trạng thái của yêu cầu cũ.
- Cùng khóa nhưng nội dung khác: báo xung đột.
- Hai yêu cầu đồng thời: không được tạo hai bộ tài nguyên ngoài ý muốn.

Kiểm tra hạn mức rồi cấp phát ở hai bước rời rạc dễ tạo lỗi cạnh tranh. Hai yêu cầu có thể cùng nhìn thấy phần hạn mức còn trống. Cần giữ chỗ hạn mức một cách nguyên tử, sau đó cấp phát và đối soát. Nếu cấp phát thất bại, phần giữ chỗ phải được giải phóng an toàn.

Mã giả dưới đây diễn tả logic, không phải chương trình triển khai:

```text
handle(request, authenticated_identity):
    input = validate_and_normalize(request)
    context = resolve_trusted_context(authenticated_identity, input)

    previous = find_idempotent_request(context, input)
    if previous exists:
        return previous or conflict_if_payload_changed

    decision = evaluate_policy(context, input)
    if decision is not ALLOW:
        return explicit_denial_or_pending_approval(decision)

    atomically:
        recheck_relevant_policy_version_and_quota()
        reserve_quota()
        record_request_and_durable_provisioning_job()

    return request_id_and_status_endpoint()
```

Worker cấp phát lấy công việc bền vững, kiểm tra lại điều kiện còn hiệu lực và thực hiện từng bước có khả năng thử lại. Nên có tiến trình đối soát giữa trạng thái mong muốn với tài nguyên thực tế để phát hiện tài nguyên mồ côi, quyền thừa và trạng thái bị lệch.

Không đánh dấu thành công chỉ vì API tạo tài nguyên trả về thành công. Cần kiểm tra tài nguyên sẵn sàng, quyền đúng và điểm truy cập hoạt động trước khi công bố.

## 8. Gắn chất lượng và nguồn gốc vào đường đi chuẩn

Nếu người dùng chỉ có thể tạo pipeline nhanh nhưng không thể biết dữ liệu có đáng tin hay không, nền tảng mới giải quyết được một phần công việc.

### 8.1. Chốt chất lượng theo giai đoạn

- **Trước khi gộp thay đổi:** kiểm tra schema, cấu hình, mã, phụ thuộc và hợp đồng.
- **Trước khi triển khai:** kiểm tra quyền, môi trường, tài nguyên, thay đổi phá vỡ tương thích.
- **Sau khi chạy:** kiểm tra dữ liệu thực, mức độ đầy đủ, trùng lặp và quy tắc nghiệp vụ.
- **Trước khi công bố:** xác nhận chủ sở hữu, tài liệu, quyền tiêu thụ, SLO và phương án hỗ trợ.

Với dbt, đường đi chuẩn có thể tạo sẵn cấu trúc mô hình, kiểm thử không rỗng, duy nhất và quan hệ. Các quy tắc như doanh thu không âm hoặc cân bằng tổng cần được mô tả theo nghĩa nghiệp vụ của bộ dữ liệu. Với Spark, nên bổ sung kiểm tra schema, sai lệch phân phối, bản ghi lỗi và tính đúng đắn của kết quả ghi.

Không áp dụng cùng một ngưỡng cho mọi cột. Trường tùy chọn có thể được phép thiếu; khóa định danh bắt buộc có thể không được thiếu. Mỗi kiểm tra cần chủ sở hữu, ngưỡng, hành động khi vi phạm và cách ghi nhận ngoại lệ.

### 8.2. Công bố nguyên tử hoặc có kiểm soát

Nếu dữ liệu mới không đạt kiểm tra, không nên ghi đè ngay đầu ra tốt đang phục vụ người dùng. Một mẫu phổ biến là:

1. Ghi vào vùng hoặc phiên bản ứng viên.
2. Chạy kiểm tra bắt buộc.
3. Nếu đạt, chuyển điểm truy cập sang phiên bản mới bằng cơ chế phù hợp với hệ thống.
4. Nếu không đạt, giữ đầu ra tốt gần nhất, cách ly ứng viên và báo trạng thái chất lượng.

Phải cho người tiêu thụ biết dữ liệu đang cũ hơn cam kết nếu phát hành bị chặn. Giữ phiên bản cũ giúp hạn chế dữ liệu lỗi nhưng không có nghĩa SLO độ mới vẫn được đáp ứng.

### 8.3. Lineage có đủ ngữ cảnh

Nên ghi nhận tối thiểu nguồn đầu vào, đầu ra, phiên bản mã, phiên bản mẫu, lần chạy, thời điểm và chủ sở hữu. Phân biệt:

- Lineage dự kiến từ manifest hoặc đồ thị biến đổi.
- Lineage quan sát từ lần chạy thực tế.
- Các đoạn chưa thu thập được.

Một notebook gọi nguồn ngoài không được ghi nhận có thể tạo ra khoảng trống lineage. Mục lục đẹp không thay thế được việc phát hiện đường đọc và ghi thực tế.

## 9. Guardrail riêng cho xử lý theo lô và thời gian thực

### 9.1. Pipeline theo lô

Các giới hạn hữu ích gồm:

- Thời gian chạy tối đa và số lần chạy đồng thời.
- Phạm vi phân vùng được xử lý trong một lần chạy.
- Số lần thử lại và khoảng chờ để tránh bão tác vụ.
- Quy tắc ghi lặp an toàn cho cùng kỳ dữ liệu.
- Hạn mức và phê duyệt riêng cho backfill.

Một lần chạy lại dữ liệu hôm qua không nên tự động tạo bản ghi trùng. Cách bảo đảm phụ thuộc vào mô hình ghi, khóa nghiệp vụ và khả năng giao dịch của hệ thống, không chỉ vào tùy chọn retry của bộ điều phối.

### 9.2. Pipeline thời gian thực

Ngoài quyền và tài nguyên, cần định nghĩa:

- Độ trễ được đo theo thời gian sự kiện hay thời gian xử lý.
- Chính sách dữ liệu đến muộn và giới hạn trạng thái.
- Vị trí, quyền truy cập và vòng đời checkpoint.
- Cách xử lý bản ghi lỗi và tăng trưởng backlog.
- Ngưỡng mở rộng, giới hạn song song và hành động khi chạm trần.

Khi dừng một luồng để kiểm soát chi phí, backlog có thể tăng và độ trễ có thể vượt SLO. Khi khởi động lại, không được tùy tiện xóa checkpoint để “chạy lại cho sạch”. Việc phát lại có thể gây trùng dữ liệu hoặc mất tính liên tục, tùy cơ chế đọc và ghi.

Cam kết xử lý không trùng lặp ở toàn bộ luồng phải xét cả nguồn, trạng thái, điểm ghi và tác động ngoài hệ thống. Không suy ra bảo đảm đầu cuối chỉ từ một cấu hình của bộ máy xử lý.

## 10. Kiểm soát chi phí mà không gây bất ngờ

Một dashboard chi phí giúp quan sát nhưng không tự ngăn vượt chi. Nên kết hợp:

- Cấu hình thực thi chuẩn và trần tài nguyên.
- Hạn mức đồng thời theo nhóm và theo môi trường.
- Giới hạn thời gian chạy, truy vấn hoặc phạm vi quét khi hệ thống hỗ trợ.
- Tự tắt tài nguyên nhàn rỗi.
- Cảnh báo sớm và quy trình tăng hạn mức.
- Gắn chi phí với chủ sở hữu và sản phẩm, kể cả phần dùng chung theo quy tắc rõ ràng.

Phân biệt ba khái niệm:

1. **Dự toán:** ước tính dựa trên giả định về khối lượng và cách chạy.
2. **Ngân sách:** mức chi mong muốn cho một giai đoạn.
3. **Giới hạn thực thi:** ràng buộc mà bộ máy hoặc lớp điều khiển thực sự áp dụng.

Cảnh báo ngân sách thường có độ trễ, và tác vụ đang chạy có thể tiếp tục phát sinh chi phí. Vì vậy, không hứa “không bao giờ vượt ngân sách” nếu chỉ có cảnh báo hoặc lệnh dừng sau khi tổng hợp chi phí.

Khi đến ngưỡng giới hạn, giao diện phải nói rõ điều gì xảy ra: yêu cầu mới bị xếp hàng, tác vụ mới bị chặn, hay tác vụ đang chạy sẽ bị ngừng theo chính sách. Với dữ liệu sản xuất, quyết định dừng cần cân bằng chi phí, độ mới dữ liệu và khả năng khôi phục.

## 11. Nhật ký, ngoại lệ và thu hồi

### 11.1. Nhật ký kiểm toán cần phục vụ điều tra

Một bản ghi quyết định nên chứa:

- Ai yêu cầu, ai phê duyệt và danh tính nào thực thi.
- Hành động, tài nguyên, môi trường và mục đích đã khai báo.
- Kết quả cho phép, từ chối hoặc chờ duyệt.
- Phiên bản chính sách, mẫu triển khai và nội dung yêu cầu được liên kết an toàn.
- Mã tương quan để nối yêu cầu, lần cấp phát và lần chạy.
- Thời điểm, thay đổi quyền và thời điểm hết hạn.

Không ghi mật khẩu, token, chuỗi kết nối có bí mật hoặc mẫu dữ liệu nhạy cảm vào nhật ký. Nhật ký cũng cần phân quyền, chính sách lưu giữ và bảo vệ khỏi sửa đổi trái phép. Không phải mọi người có quyền dùng cổng đều được đọc toàn bộ lịch sử truy cập của tổ chức.

### 11.2. Ngoại lệ phải có đường quay lại

Một yêu cầu ngoại lệ tốt gồm lý do, phạm vi, rủi ro, người chịu trách nhiệm, thời hạn, biện pháp bù và kế hoạch trở về đường đi chuẩn.

Ví dụ: cho phép cấu hình Spark lớn hơn trong bốn giờ để chạy một lần backfill đã xác định phạm vi. Sau đó nền tảng trả cấu hình về chuẩn và thu hồi quyền tạm thời. Không xóa dữ liệu của lần chạy chỉ vì thời hạn tăng tài nguyên đã hết.

Cơ chế khẩn cấp cần dễ sử dụng khi thực sự có sự cố, nhưng không trở thành lối quản trị hằng ngày. Ghi nhận người sử dụng, giới hạn thời gian, cảnh báo người có trách nhiệm và rà soát sau sự cố.

### 11.3. Thu hồi là một quy trình có phụ thuộc

Khi người dùng chuyển nhóm, sản phẩm hết hạn hoặc quyền nguồn bị thu hồi, nền tảng cần rà soát:

- Quyền truy vấn trực tiếp.
- Danh tính tác vụ, lịch điều phối và phiên đang hoạt động.
- Thông tin xác thực đã cấp, cache và kết quả truy vấn có lưu lại.
- Bản sao và sản phẩm dẫn xuất thuộc phạm vi quản lý.
- Nghĩa vụ lưu giữ và khả năng cần giữ dữ liệu cho điều tra.

Thu hồi quyền ở một bảng không bảo đảm mọi bản sao đã biến mất. Đừng tuyên bố xóa hoặc thu hồi toàn diện nếu chưa xác minh các đường dẫn liên quan.

Cũng không tự động xóa dữ liệu chỉ vì tài nguyên không còn hoạt động. Vô hiệu hóa truy cập, lưu trữ và xóa vĩnh viễn là những hành động khác nhau, cần chính sách và quyền tương ứng.

## 12. Trải nghiệm từ chối cũng là một phần của sản phẩm

Một thông báo như “Policy denied” khiến người dùng quay lại gửi phiếu hỗ trợ. Thông báo tốt cần nêu:

- Ràng buộc nào không đạt ở mức phù hợp để công khai.
- Người dùng có thể sửa điều gì.
- Đường đi thay thế hoặc cách xin ngoại lệ.
- Mã yêu cầu để người hỗ trợ tra cứu.

Ví dụ:

> Yêu cầu chưa được tạo vì cấu hình medium vượt hạn mức còn lại của môi trường phát triển. Bạn có thể chọn small hoặc gửi yêu cầu tăng hạn mức cho nhóm. Mã yêu cầu: REQ-DEMO-042.

Với lỗi liên quan đến dữ liệu không được phép biết là tồn tại, thông báo cần tránh tiết lộ tên bảng, schema hoặc thông tin về nhóm khác.

Cổng nên hiển thị trạng thái dài hạn như đang giữ chỗ, đang cấp phát, chờ phê duyệt và thất bại từng phần. Người dùng không nên phải đoán việc đóng trình duyệt có hủy yêu cầu hay không.

## 13. Phân công trách nhiệm và vận hành nền tảng như sản phẩm

Tự phục vụ không loại bỏ trách nhiệm của con người. Nó chuyển thao tác lặp lại sang nền tảng và làm rõ ai chịu trách nhiệm cho từng quyết định.

| Vai trò | Trách nhiệm chính |
|---|---|
| Nhóm nền tảng | API, mẫu, cơ chế thực thi, nâng cấp, quan sát và độ tin cậy của nền tảng |
| Nhóm miền sản xuất dữ liệu | Ý nghĩa nghiệp vụ, mô hình, chất lượng, hợp đồng và hỗ trợ sản phẩm |
| Chủ dữ liệu | Phê duyệt mục đích và phạm vi sử dụng theo chính sách |
| Nhóm bảo mật hoặc quản trị | Xây dựng yêu cầu kiểm soát, giám sát và rà soát ngoại lệ |
| Người tiêu thụ | Dùng đúng mục đích, quản lý sản phẩm dẫn xuất và báo vấn đề |
| Người vận hành sự cố | Phối hợp khôi phục trong phạm vi quyền và quy trình đã định |

Tách sự cố nền tảng khỏi sự cố sản phẩm. Nếu bộ điều phối không cấp phát được tác vụ cho nhiều nhóm, nhóm nền tảng cần xử lý. Nếu nguồn nghiệp vụ của một miền gửi dữ liệu sai, chủ sản phẩm dữ liệu cần chịu trách nhiệm về chất lượng và thông báo cho người tiêu thụ.

### 13.1. Mẫu cũng có vòng đời

Mẫu triển khai cần phiên bản, kiểm thử, ghi chú thay đổi và chính sách ngừng hỗ trợ. Người dùng cần biết phiên bản nào đang chạy, nâng cấp thay đổi gì và có thể quay về đâu.

Không sửa âm thầm mẫu dùng chung rồi giả định tất cả sản phẩm vẫn hoạt động. Nên thử trên môi trường kiểm thử, triển khai theo nhóm nhỏ, kiểm tra tương thích và có phương án khôi phục. Những thay đổi bảo mật khẩn cấp vẫn cần quy trình xử lý tác động rõ ràng.

## 14. Lộ trình triển khai và cách đo hiệu quả

### 14.1. Bắt đầu bằng một đường đi có nhu cầu thật

Một lộ trình thực dụng:

1. Chọn một công việc thường xuyên, chẳng hạn tạo pipeline theo lô cho dữ liệu nội bộ.
2. Phỏng vấn vài nhóm sử dụng và đo thời gian chờ hiện tại.
3. Chuẩn hóa mẫu tối thiểu, quyền, metadata và kiểm thử bắt buộc.
4. Thí điểm với một số nhóm, quan sát các bước họ phải nhờ hỗ trợ.
5. Kiểm thử cả đường thành công, từ chối, thử lại, thu hồi và lỗi từng phần.
6. Mở rộng sang sản xuất, dữ liệu nhạy cảm hoặc thời gian thực khi đã có năng lực kiểm soát tương ứng.

Không cần triển khai ngay mọi công cụ trong hệ sinh thái. Một đường đi theo lô ổn định có thể mang lại nhiều giá trị hơn một cổng hỗ trợ mười công cụ nhưng không bảo đảm quyền và phục hồi.

### 14.2. Đo cả tốc độ lẫn độ an toàn

| Chỉ số | Ý nghĩa và cách dùng |
|---|---|
| Thời gian đến lần chạy đầu tiên thành công | Đo từ yêu cầu hợp lệ đến đầu ra đã vượt kiểm tra; tách thời gian chờ phê duyệt |
| Tỷ lệ hoàn thành không cần hỗ trợ thủ công | Số yêu cầu đủ điều kiện hoàn thành tự phục vụ chia cho tổng yêu cầu đủ điều kiện |
| Tỷ lệ lỗi cấp phát | Phân loại lỗi người dùng, lỗi chính sách và lỗi nền tảng |
| Mức bao phủ chủ sở hữu và lineage | Đo cả metadata khai báo lẫn bằng chứng quan sát |
| Tỷ lệ quyền hết hạn được thu hồi đúng hạn | Kiểm tra kết quả thực, không chỉ lịch đã được đặt |
| Tỷ lệ đạt SLO sản phẩm | Phân biệt độ mới, tính sẵn sàng và chất lượng |
| Chi phí trên đơn vị công việc | Theo lần chạy thành công hoặc khối lượng chuẩn hóa; so sánh trên tải tương đương |
| Tần suất và tuổi của ngoại lệ | Ngoại lệ kéo dài có thể cho thấy đường đi chuẩn chưa phù hợp |

Đừng tối ưu chỉ số bằng cách loại mọi yêu cầu khó khỏi mẫu số. Cần công bố tiêu chí “đủ điều kiện” và theo dõi cả số yêu cầu nằm ngoài đường đi chuẩn.

## 15. Bài thực hành: thiết kế một đường đi tự phục vụ

### Đề bài

Một tổ chức giả định có ba nhóm: thương mại, tài chính và phân tích khách hàng. Họ đang phải gửi phiếu hỗ trợ để tạo pipeline và cấp quyền.

Các dữ kiện:

- Có kho dữ liệu và lakehouse dùng chung, nhưng môi trường phát triển và sản xuất được quản lý riêng.
- Nhóm thương mại cần tạo bảng tổng hợp doanh thu theo ngày từ nguồn đơn hàng đã được quản trị.
- Nguồn đơn hàng chứa cả trường phục vụ tính doanh thu và thông tin liên hệ khách hàng.
- Nhóm tài chính chỉ cần đầu ra tổng hợp được duyệt, không cần thông tin liên hệ.
- Sandbox phát triển có thời hạn 14 ngày.
- Mỗi nhóm có tối đa 3 lần chạy đồng thời trong môi trường phát triển.
- Backfill vượt 30 ngày phải được phê duyệt riêng. Yêu cầu này chỉ quy định ngưỡng duyệt, không mặc nhiên cho phép đọc dữ liệu quá thời hạn lưu giữ.
- Pipeline phải có chủ sở hữu, kiểm tra khóa định danh, kiểm tra doanh thu và bản ghi lineage trước khi được công bố.
- Chưa có quyền xuất dữ liệu ra ngoài các đích nội bộ đã được chấp thuận.

Hãy thiết kế:

1. Manifest tối thiểu và các trường không được tin chỉ dựa trên đầu vào người dùng.
2. Đường đi từ yêu cầu đến công bố, gồm phê duyệt và kiểm tra hậu cấp phát.
3. Kiểm soát quyền, tài nguyên, chất lượng và thời hạn.
4. Cách xử lý hai yêu cầu đồng thời khi nhóm đang dùng 2 trong 3 suất chạy.
5. Cách xử lý khi bản dữ liệu mới không đạt kiểm tra nhưng bản cũ vẫn đang được tiêu thụ.
6. Cách thu hồi sandbox mà không xóa nhầm dữ liệu sản xuất.
7. Ba kiểm thử âm và hai chỉ số đánh giá trải nghiệm.

### Gợi ý tự đối chiếu

Một phương án hợp lý nên có các điểm sau:

- Manifest mô tả sản phẩm, nguồn tham chiếu, mẫu và phiên bản, môi trường, chủ sở hữu, lịch, kích thước và thời hạn. Máy chủ tra tư cách thành viên, quyền nguồn, phân loại, đích hợp lệ và trạng thái phê duyệt từ hệ thống tin cậy.
- Nền tảng chỉ cho danh tính tác vụ đọc những trường cần thiết hoặc một điểm truy cập đã giảm phạm vi, nếu mô hình tính toán cho phép. Đầu ra cho tài chính không chứa thông tin liên hệ và vẫn cần phân loại theo chính sách thực tế.
- Cấp phát không đồng nghĩa công bố. Trước khi công bố phải kiểm tra chất lượng, metadata, quyền truy cập và điểm truy cập thực.
- Yêu cầu backfill trên 30 ngày đi vào nhánh phê duyệt, có phạm vi ngày và hạn mức riêng; thay đổi phạm vi sau duyệt phải được đánh giá lại.
- Khi có hai yêu cầu tranh suất còn lại, giữ chỗ nguyên tử chỉ cho một yêu cầu nhận suất. Yêu cầu còn lại chờ hoặc bị từ chối rõ ràng; không cấp phát cả hai rồi mới phát hiện quá hạn mức.
- Bản ứng viên lỗi bị cách ly. Bản tốt gần nhất tiếp tục được phục vụ nếu chính sách cho phép, đồng thời hiển thị tình trạng chậm cập nhật và cảnh báo chủ sở hữu.
- Sandbox được gắn định danh môi trường rõ ràng. Khi hết 14 ngày, vô hiệu hóa quyền hoặc tác vụ theo chính sách và xử lý dữ liệu theo quy trình lưu giữ; không áp dụng thao tác xóa rộng bằng tên gần giống sản xuất.
- Kiểm thử âm có thể gồm: giả mạo nhóm trong manifest; gọi API trực tiếp với cấu hình ngoài hạn mức; ghi sang đích ngoài danh sách cho phép. Mỗi kiểm thử phải xác nhận thao tác bị chặn tại lớp thực thi, không chỉ bị ẩn trên giao diện.
- Hai chỉ số phù hợp là thời gian đến lần chạy đầu tiên đạt kiểm tra và tỷ lệ yêu cầu hợp lệ hoàn thành không cần hỗ trợ thủ công. Theo dõi thêm lỗi quyền và thu hồi đúng hạn để không đánh đổi an toàn lấy tốc độ.

## Tổng kết

Nền tảng tự phục vụ đáng tin cậy cung cấp những đường đi rõ ràng để các nhóm chủ động xây dựng sản phẩm dữ liệu. Quyền, hạn mức, chất lượng, lineage và trách nhiệm vận hành được tích hợp vào toàn bộ vòng đời, từ yêu cầu đến thu hồi.

Điểm mấu chốt là sự nhất quán giữa lời hứa ở giao diện và hành vi tại nơi dữ liệu được đọc, xử lý, ghi và công bố. Tự động hóa thao tác chỉ tạo ra tốc độ; kiểm soát có thể kiểm chứng mới giúp tốc độ đó bền vững.
