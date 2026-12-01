# Xóa dữ liệu sai: Bảo đảm tính chính xác, xử lý sai lệch và kiểm soát xóa xuyên vòng đời

> **Chương:** Accuracy và chất lượng  
> **Chủ đề:** Xóa dữ liệu sai  
> **Bối cảnh:** Hệ thống phân loại và tối thiểu hóa dữ liệu phải bảo đảm thông tin được dùng đúng người, đúng mục đích, đúng thời điểm. Khi dữ liệu sai, việc sửa, hạn chế sử dụng hoặc xóa phải phối hợp với nhãn nhạy cảm, masking, phân quyền, retention, bản sao, log, backup và dữ liệu kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dữ liệu sai**, **dữ liệu cũ**, **dữ liệu không còn cần**, **dữ liệu gắn nhầm chủ thể**, **bản ghi trùng** và **dữ liệu đang bị tranh chấp**.
2. Chọn biện pháp thích hợp giữa **sửa (rectify)**, **bổ sung**, **đánh dấu nghi vấn**, **hạn chế sử dụng**, **xóa khỏi luồng hoạt động**, **xóa vật lý** và **giữ bằng chứng riêng có kiểm soát**.
3. Thiết kế quy trình phát hiện, xác minh, phê duyệt, thực thi, thông báo và kiểm chứng việc xử lý dữ liệu sai, không phá hủy bằng chứng hoặc làm giảm an toàn hệ thống.
4. Xác định **source of truth**, nguồn phát sinh lỗi, quan hệ người–bản ghi, các dẫn xuất và bản sao cần được khắc phục.
5. Áp dụng cơ chế **versioning, optimistic locking, outbox/tombstone, idempotency, reconcile và chống tái tạo dữ liệu sai**.
6. Phân biệt **xóa logic**, **xóa vật lý**, **ẩn khỏi kết quả**, **thu hồi quyền**, **ngừng chia sẻ** và **hết hạn retention**; hiểu giới hạn của từng cơ chế.
7. Xử lý sai lệch ở database, API, cache, search index, event, warehouse, file export, log, backup, môi trường test và đối tác.
8. Viết policy-as-code, giả mã luồng xử lý, bộ test Given–When–Then và metric để chứng minh dữ liệu sai không còn ảnh hưởng tới tác vụ được phép.

## 1. Vì sao phải quan tâm đến dữ liệu sai?

**Dữ liệu sai** là thông tin không phản ánh đúng thực tế, sai nguồn/đối tượng, sai ngữ cảnh hoặc không còn đủ tin cậy cho **mục đích xử lý đã xác định**. Tính chính xác không chỉ là lỗi chính tả: một số điện thoại đúng định dạng nhưng thuộc người khác vẫn sai; một địa chỉ từng đúng có thể đã lỗi thời; một kết quả OCR trích đúng ký tự nhưng bị gán sang hồ sơ khác vẫn là sai lệch nghiêm trọng.

Ví dụ nền tảng giao hàng ghi nhầm số điện thoại của người A vào đơn của người B. Nếu hệ thống chỉ sửa số trên màn hình mà không cập nhật export, event, cache và ứng dụng đối tác, người A vẫn có thể nhận liên hệ không mong muốn, còn B không nhận được hàng. Nếu xóa mọi dấu vết mà không xem xét nghĩa vụ hoặc bằng chứng xử lý sự cố, hệ thống có thể mất khả năng giải thích sự kiện đã xảy ra.

**Xóa dữ liệu sai** là một lựa chọn quan trọng để ngăn dữ liệu không đúng tiếp tục được sử dụng. Tuy nhiên, **không phải dữ liệu sai nào cũng nên xóa ngay hoặc xóa hoàn toàn**. Đôi khi cần sửa tại nguồn, giữ bản gốc như chứng cứ trong kho hạn chế truy cập, hoặc đánh dấu chưa xác minh trước khi quyết định.

### 1.1. Ba nguyên tắc định hướng

- **Đúng cho mục đích:** đánh giá dữ liệu theo thực tế và tác vụ đang dùng; một bản ghi lịch sử phản ánh “giá trị từng được khai” không giống dữ liệu hiện tại.
- **Giảm tác hại trước:** dữ liệu sai có thể gây sai quyết định, lộ thông tin hoặc tác động an toàn. Hạn chế sử dụng/chia sẻ khi cần trong thời gian điều tra.
- **Xử lý có kiểm chứng:** phải biết bản nào đã sửa/xóa, bản nào còn ở backup/đối tác và khả năng tái xuất hiện của giá trị sai.

## 2. Phân biệt accuracy, completeness, consistency và timeliness

Một hệ thống có chất lượng dữ liệu tốt cần nhiều chiều:

| Chiều chất lượng | Câu hỏi | Ví dụ sai lệch |
| --- | --- | --- |
| **Accuracy** | Giá trị phản ánh đúng sự việc/chủ thể theo mục đích không? | Số điện thoại được gán nhầm người |
| **Completeness** | Đủ dữ liệu thiết yếu cho tác vụ không? | Thiếu điểm giao tại đơn phải giao tận nơi |
| **Consistency** | Các hệ thống có biểu diễn đồng nhất một thông tin không? | Profile đã sửa nhưng event cũ vẫn cập nhật lại |
| **Timeliness/Freshness** | Thông tin còn đủ mới cho quyết định không? | Địa chỉ giao đã đổi trước khi bắt đầu giao |
| **Validity** | Đúng kiểu, miền giá trị, format, constraint không? | Ngày không hợp lệ hoặc mã vùng không tồn tại |
| **Uniqueness** | Có trùng đối tượng/bản ghi không? | Hai profile cho cùng một tài khoản |
| **Integrity/Lineage** | Liên kết và nguồn dữ liệu có đúng không? | Hồ sơ người A nối với chứng từ của B |
| **Fitness for purpose** | Độ chính xác/chi tiết có đủ cho nhiệm vụ không? | Báo cáo cần mã vùng nhưng giữ vị trí GPS chính xác |

**Dữ liệu có định dạng hợp lệ chưa chắc chính xác**. Một số có đủ chữ số chưa chứng minh thuộc đúng người. **Dữ liệu không đầy đủ chưa chắc cần thu thêm**: nếu một field không cần cho nhiệm vụ, việc bỏ trống có thể hoàn toàn đúng nguyên tắc tối thiểu hóa.

### 2.1. Xóa sai khác với sửa lỗi nhập liệu đơn giản

Một giá trị sai có thể đã được đưa vào **phân quyền, đánh giá rủi ro, quyết định tự động, báo cáo, file tải và đối tác**. Vì thế xóa hoặc sửa ở cột nguồn là **điểm bắt đầu**, không phải luôn là kết thúc.

## 3. Phân loại tình huống dữ liệu sai

Các tình huống thường gặp:

| Loại | Ví dụ | Hướng đánh giá đầu tiên |
| --- | --- | --- |
| **Sai giá trị** | Ngày giao bị nhập nhầm | Sửa đúng, đối soát bản sao |
| **Sai chủ thể/quan hệ** | Giấy tờ của A gắn vào profile B | Cô lập ngay đường truy cập, xác minh quan hệ, sửa/xóa liên kết |
| **Sai nguồn** | Nhận cập nhật từ webhook chưa tin cậy | Đánh giá nguồn và quyền, không dùng cập nhật đó |
| **Đã lỗi thời** | Địa chỉ liên hệ cũ | Chấm dứt dùng như giá trị hiện hành; giữ lịch sử chỉ khi cần |
| **Trùng lặp** | Hai record cùng người với dữ liệu khác nhau | Phân giải danh tính và merge cẩn thận |
| **Dẫn xuất sai** | OCR nhầm ký tự hoặc mô hình dự đoán sai | Sửa/thu hồi kết quả dẫn xuất, xem có cần giữ nguồn |
| **Sai vì ngữ cảnh** | Một địa chỉ đúng cho thanh toán nhưng được dùng làm địa chỉ giao | Sửa mục đích/quan hệ, không mặc nhiên xóa địa chỉ |
| **Thu thập ngoài mục đích** | Lưu ngày sinh chỉ để “dùng sau” | Review necessity; có thể chấm dứt thu/xử lý và xóa theo policy |
| **Bị tranh chấp** | Hai bên đưa thông tin mâu thuẫn, chưa thể xác minh | Đánh dấu, giới hạn sử dụng và chuyển review |
| **Dữ liệu bị can thiệp** | Kẻ tấn công sửa tài khoản nhận tiền | Điều tra toàn vẹn, bảo toàn chứng cứ, khóa đường sử dụng |

### 3.1. Không suy ra “sai” từ bất đồng đơn thuần

Hai nguồn có thể đưa hai giá trị khác nhau vì được ghi ở **thời điểm hoặc mục đích khác nhau**. Ví dụ địa chỉ cư trú và địa chỉ giao không giống nhau không tự tạo lỗi. Cần kiểm tra **field semantics, thời gian hiệu lực và nguồn có thẩm quyền** trước khi xóa một trong hai.

### 3.2. Trường hợp quan trọng: Sai gắn nhầm người

Gắn dữ liệu người A vào B vừa là **lỗi chất lượng**, vừa có thể tạo **tiết lộ dữ liệu của A cho người xem hồ sơ B**. Ưu tiên chặn đường xem/chia sẻ sai, đánh giá tác động, rồi xử lý mapping và bản sao. Không chỉ thay tên hiển thị mà giữ attachment của A trong profile B.

## 4. Xóa, sửa, bổ sung, hạn chế và lưu lịch sử: Không thay thế nhau

| Hành động | Mục tiêu | Điều chưa giải quyết |
| --- | --- | --- |
| **Rectification / sửa** | Thay giá trị sai bằng giá trị đã xác minh | Bản sao cũ có thể vẫn tồn tại |
| **Supplement / bổ sung** | Thêm ngữ cảnh thiếu để tránh hiểu sai | Dữ liệu cũ vẫn có thể bị dùng ngoài ngữ cảnh |
| **Mark disputed** | Đánh dấu cần review khi chưa đủ chứng cứ | Không tự xác định giá trị nào đúng |
| **Restrict / quarantine** | Tạm ngừng dùng, công bố hoặc ra quyết định | Không đồng nghĩa xóa nội dung |
| **Unlink** | Xóa liên kết sai giữa chủ thể và tài sản | Bản gốc có thể cần giữ cho chủ thể đúng |
| **Logical delete / tombstone** | Ngăn bản ghi được dùng như dữ liệu đang hoạt động | Giá trị có thể vẫn tồn tại trong storage |
| **Physical delete** | Loại dữ liệu khỏi nơi lưu cụ thể | Backup, cache, file, log và bên nhận chưa chắc được xử lý |
| **Revoke access** | Ngăn truy cập mới qua một kênh | Không thu hồi file đã tải |
| **Expire/retire** | Kết thúc vòng đời theo policy | Phải xem bản nào chịu ngoại lệ giữ |
| **Retain restricted evidence** | Bảo toàn chứng cứ tối thiểu có kiểm soát | Cần quyền, mục đích và thời hạn riêng |

Một yêu cầu “xóa dữ liệu sai” phải được chuyển thành **quyết định có phạm vi**: xóa **giá trị**, xóa **liên kết**, xóa **bản sao**, ngừng **dùng trong tác vụ**, hay sửa **trường gốc**.

### 4.1. Phân biệt ẩn khỏi UI và xóa thật

Gắn cờ hidden=true hoặc không render một field chỉ chặn một số đường hiển thị. Database, search index, API khác, export, log, provider hoặc backup vẫn có thể giữ và phục vụ dữ liệu. **Không tuyên bố đã xóa toàn bộ chỉ vì màn hình không còn hiện giá trị**.

## 5. Tác động bảo mật và an toàn của dữ liệu sai

Dữ liệu sai có thể ảnh hưởng đồng thời ba thuộc tính bảo mật:

- **Confidentiality:** dữ liệu A gắn nhầm sang B làm lộ thông tin khi B truy cập.
- **Integrity:** dữ liệu không đúng dẫn tới sai thanh toán, sai danh tính hoặc sai quyết định.
- **Availability:** xóa nhầm dữ liệu cần cho điều trị, an toàn hoặc khôi phục làm mất khả năng thực hiện tác vụ.

Một số tình huống có thể gây hại **trực tiếp tới con người**: thông tin dị ứng sai, người liên hệ khẩn cấp gán nhầm, vị trí cần được giữ kín bị chia sẻ, lịch đón trẻ sai hoặc hồ sơ xác minh sai dẫn tới từ chối dịch vụ thiết yếu.

| Cấp ảnh hưởng minh họa | Ví dụ | Phản ứng tham khảo |
| --- | --- | --- |
| Thấp | Mô tả hiển thị sai không ảnh hưởng quyết định | Sửa có ghi nhận nguồn |
| Trung bình | Địa chỉ liên hệ lỗi thời gây giao dịch thất bại | Chặn dùng giá trị cũ, sửa và cập nhật downstream |
| Cao | Tài liệu người A xuất hiện trong hồ sơ B | Hạn chế truy cập, xử lý khẩn, rà soát nơi đã chia sẻ |
| Rất cao | Dữ liệu sai ảnh hưởng quy trình an toàn hoặc quyền thiết yếu | Kích hoạt tuyến sự cố có thẩm quyền, bảo vệ người liên quan, giữ evidence cần thiết |

Các mức trên là **mô hình tham khảo**, không phải chuẩn phân loại bắt buộc. Phải xét **khả năng xảy ra, phạm vi tác động, người dễ bị ảnh hưởng, khả năng đảo ngược và thời gian tới khi có tác hại**.

## 6. Nguồn sự thật và nguồn chứng cứ: Ai có quyền xác nhận đúng/sai?

**System of record / source of truth** là nguồn được giao trách nhiệm quản lý trạng thái hợp lệ của một thuộc tính trong ngữ cảnh nhất định. Không phải tất cả thông tin về một người đều có cùng một nguồn.

Ví dụ:

| Thuộc tính | Nguồn tham khảo có thể có | Lưu ý |
| --- | --- | --- |
| Trạng thái giao hàng | Hệ thống thực thi chuyến giao | Có thể khác trạng thái khách nhìn do độ trễ |
| Email liên hệ | Giá trị hiện hành được chủ thể xác minh | Không suy từ email trong một bản export cũ |
| Địa chỉ giao cho đơn X | Checkout hoặc cập nhật hợp lệ của đơn X | Không tự dùng địa chỉ thường trú của profile |
| Trạng thái xác minh tài liệu | Quy trình xác minh có thẩm quyền | Kết quả OCR thô không tự là sự thật |
| Nhãn classification | Catalog/owner được phê duyệt | Scanner proposal không thay quyết định cuối |
| Thời điểm chứng từ được phát | Hệ thống ghi nhận sự kiện/chứng từ | Một bản ghi lịch sử có thể cần giữ nguyên |

### 6.1. Provenance phải trả lời được

- Giá trị đến từ actor/source nào?
- Được ghi khi nào, hiệu lực từ lúc nào?
- Được xác minh bằng quy trình nào?
- Có version hoặc bản ghi thay thế không?
- Có các phép biến đổi nào: normalize, OCR, merge, inference?
- Được dùng trong quyết định và chia sẻ nào?
- Owner nào chịu trách nhiệm chấp thuận sửa/xóa?

**Không sao chép giấy tờ nhạy cảm vào ticket hoặc audit rộng quyền chỉ để làm bằng chứng**. Dùng tham chiếu có quyền, trạng thái xác minh và hồ sơ review phù hợp.

## 7. Tín hiệu phát hiện dữ liệu sai

Nguồn phát hiện gồm:

1. Người liên quan yêu cầu sửa/xóa một thông tin không đúng.
2. Nhân viên phát hiện mâu thuẫn khi thực hiện một nhiệm vụ.
3. Validation, uniqueness hoặc referential integrity thất bại.
4. So sánh dữ liệu giữa hệ thống nguồn và consumer.
5. OCR confidence thấp hoặc kết quả trích xuất không khớp.
6. Event tới không đúng thứ tự hoặc cập nhật từ snapshot quá cũ.
7. Audit phát hiện actor/service sửa field ngoài quyền.
8. Khiếu nại rằng người khác nhận thông báo, tài liệu hoặc truy cập nhầm.
9. Incident response phát hiện dữ liệu bị can thiệp.
10. Data quality monitoring phát hiện tăng đột biến số record thiếu/mismatch.

### 7.1. Mismatch không tự xác nhận lỗi

Ví dụ consumer lưu trạng thái PENDING còn nguồn đã DELIVERED vì event chưa tới. Đây có thể là **độ trễ đồng bộ**, không phải record bị giả mạo. Cần xem thời điểm, version, thứ tự event, TTL và đặc tính consistency trước khi ra lệnh delete.

### 7.2. Không dùng heuristic xóa tự động khi rủi ro cao

Phát hiện hai người có cùng tên hoặc địa chỉ **không đủ để merge/xóa một người**. Quy tắc matching có false positive và false negative; các hành động không thể đảo ngược cần mức chứng cứ tương xứng.

## 8. Quy trình xử lý chuẩn

Một vòng đời từ phát hiện đến xác minh:

~~~mermaid
flowchart TD
    A[Phát hiện hoặc nhận yêu cầu dữ liệu sai] --> B[Định danh asset, người, purpose, nơi đã dùng]
    B --> C{Có nguy cơ tác hại tức thời?}
    C -->|Có| D[Hạn chế truy cập/sử dụng/chia sẻ phù hợp]
    C -->|Không| E[Thu thập chứng cứ tối thiểu]
    D --> E
    E --> F[Xác minh nguồn, version, thẩm quyền và tranh chấp]
    F --> G{Quyết định được phép}
    G -->|Rectify| H[Sửa giá trị/quan hệ ở nguồn]
    G -->|Delete| I[Xóa dữ liệu hoặc phạm vi xác định]
    G -->|Retain restricted| J[Giữ evidence tối thiểu có mục đích riêng]
    G -->|Disputed| K[Chờ review, không dùng cho quyết định rủi ro]
    H --> L[Thông báo downstream và cập nhật bản sao]
    I --> L
    J --> L
    K --> M[Recheck và đóng/mở lại khi có chứng cứ]
    L --> N[Verify API, DB, event, cache, file, provider]
    N --> O[Reconcile backup/restore và audit trạng thái]
    O --> P[Đóng case có bằng chứng và giới hạn rõ]
~~~

### 8.1. Những câu hỏi trước khi xử lý

- Đây có phải **đúng hồ sơ và đúng chủ thể** không?
- Lỗi đã được chứng minh hay dữ liệu đang bị tranh chấp?
- Mục đích nào đang dùng giá trị sai?
- Có quyết định tự động/quyền truy cập dựa trên giá trị đó không?
- Nơi nào đã nhận dữ liệu?
- Có tài liệu/chứng từ cần giữ nguyên vì tính toàn vẹn hoặc nghĩa vụ riêng?
- Xóa liên kết sai có ảnh hưởng hồ sơ của người khác không?
- Sau sửa/xóa, giá trị cũ có thể quay lại từ event, import hoặc backup không?
- Ai được phép phê duyệt và khi nào kiểm chứng xong?

## 9. Xác thực yêu cầu sửa hoặc xóa dữ liệu sai

Một request từ người dùng có thể đúng hoặc có thể bị giả mạo. Không cho một người chưa được xác thực xóa tài liệu thuộc hồ sơ người khác chỉ bằng cách biết số điện thoại hoặc mã đơn.

Các bước:

1. Xác minh actor và session từ nguồn đáng tin.
2. Đối chiếu quyền/quan hệ với record, tenant, asset và field.
3. Xác định request là yêu cầu cập nhật thông tin hiện hành, sửa lỗi lịch sử hay xóa một phần.
4. Thu thập **bằng chứng ít dữ liệu nhất đủ xác minh**; không mặc định yêu cầu ảnh giấy tờ cho mọi lỗi nhỏ.
5. Phân biệt actor tự sửa thông tin của mình với người xử lý thay mặt có thẩm quyền.
6. Với yêu cầu ảnh hưởng người khác, xác minh phạm vi và tránh tiết lộ việc hồ sơ tồn tại qua error response.
7. Thông báo trạng thái qua kênh phù hợp mà không gửi lại giá trị nhạy cảm.
8. Đưa tình huống cần chuyên môn/ngoại lệ sang review có kiểm soát.

### 9.1. Giao diện cho người yêu cầu

Một form có thể hỏi **fieldRef, loại sai lệch, giá trị đề nghị thay thế nếu thực sự cần và mô tả tối thiểu**. Không buộc người dùng tải toàn bộ tài liệu không cần thiết; không ghi nội dung tranh chấp vào analytics hoặc crash logs.

### 9.2. Yêu cầu xóa và quyền riêng tư

Các quyền và nghĩa vụ về sửa, hạn chế hoặc xóa dữ liệu **phụ thuộc khuôn khổ áp dụng, tư cách các bên, loại hồ sơ và điều kiện cụ thể**. Không thể suy một yêu cầu xóa luôn phải chấp nhận hoàn toàn, cũng không thể từ chối mọi yêu cầu chỉ vì hệ thống có backup. Cần đánh giá theo chính sách và nguồn nghĩa vụ được xác minh.

## 10. Ma trận quyết định: Khi nào xóa, khi nào sửa?

| Tình huống | Hành động ở nguồn đang hoạt động | Bản cần giữ/điều kiện |
| --- | --- | --- |
| Địa chỉ liên hệ hiện tại sai, đã xác minh địa chỉ mới | Thay giá trị hiện hành, ngừng dùng bản cũ | Lịch sử chỉ nếu có nhu cầu/nguồn nghĩa vụ riêng |
| Tài liệu A bị gắn vào hồ sơ B | Ngăn truy cập, unlink khỏi B; liên kết đúng nếu có thẩm quyền | Evidence điều tra tối thiểu được kiểm soát |
| Dữ liệu OCR sai, bản gốc đúng | Sửa dẫn xuất, đánh dấu version cũ không hiệu lực | Ảnh gốc theo lifecycle độc lập |
| Hai record là trùng thật | Merge theo rule có kiểm tra, retire một record | Giữ mapping tối thiểu để chống trùng và giải thích |
| Hai record có vẻ trùng nhưng chưa chắc | Mark disputed, không auto-delete | Review bằng nguồn tin cậy |
| Event cũ ghi đè giá trị mới | Khôi phục version mới, chặn replay cũ | Event historical theo retention/event policy |
| Ghi chú không còn mục đích | Dừng thu, xử lý/xóa khỏi active stores | Kiểm tra retention/ngoại lệ từng bản sao |
| Chứng từ bất biến chứa thông tin từng được khai sai | Không sửa nội dung gốc một cách âm thầm | Có thể thêm đính chính/revision và hạn chế quyền |
| Log chứa raw dữ liệu sai | Ngừng thu thập, đánh giá xử lý bản log đã có | Audit an ninh/điều tra có thể có yêu cầu riêng |
| Backup chứa bản ghi cũ | Không phục vụ giá trị cũ sau restore | Lifecycle backup và deletion manifest/reconciliation |

**Không nên chọn xóa vật lý chỉ vì một trường có cờ “invalid”**. Trước tiên xác định đúng mục đích, bản ghi, nguồn chứng cứ và tác động của hành động.

## 11. Bảo vệ tính toàn vẹn của lịch sử và chứng từ

Một số hệ thống cần ghi lại **điều gì đã xảy ra**, kể cả khi dữ liệu từng sai. Ví dụ:

- Chứng từ giao dịch đã phát có thể cần giữ nội dung lịch sử, kèm phiên bản đính chính.
- Một sự kiện an ninh cần evidence để xác định nguồn can thiệp.
- Lịch sử quyết định có thể cần thông tin về phiên bản policy hoặc dữ liệu đã được dùng.
- Các cơ chế append-only có thể không cho sửa record gốc mà phải tạo correction event.

### 11.1. “Không dùng dữ liệu sai như dữ liệu hiện hành” khác “xóa mọi chứng cứ”

Có thể giữ một bản ghi **historical/voided/replaced** trong kho hạn chế quyền với mục đích và retention rõ, trong khi loại giá trị đó khỏi API active, notification, báo cáo và mô hình ra quyết định. Cách làm này tránh hai cực đoan:

- Giữ dữ liệu sai vô hạn và tiếp tục sử dụng như đúng.
- Xóa mù quáng chứng từ cần cho tính toàn vẹn, điều tra hoặc nghĩa vụ được duyệt.

### 11.2. Tính chính xác theo thời điểm

Ví dụ số điện thoại hiện tại là B nhưng ngày trước là A. Một chứng từ lịch sử ghi A ở thời điểm lập **có thể chính xác về mặt lịch sử** dù A không còn là contact hiện hành. Data model nên phân biệt **valid_at**, **recorded_at**, **effective_from/to** và **current status** khi phù hợp.

Không sửa tất cả lịch sử thành B chỉ để mọi giá trị trông đồng nhất.

## 12. Xác định phạm vi xóa: Không chỉ một cột trong DB

Một field có thể đi qua chuỗi:

~~~mermaid
flowchart LR
    A[Người dùng / nguồn nhập] --> B[(Primary DB)]
    B --> C[Cache / search index]
    B --> D[Event broker / DLQ]
    B --> E[Data warehouse]
    B --> F[File export / PDF]
    D --> G[Consumer / đối tác]
    F --> H[Email / thiết bị]
    B --> I[Backup / restore]
    C --> J[API / UI]
    E --> K[Analytics / AI]
~~~

Một **deletion scope** nên mô tả:

| Dimension | Câu hỏi |
| --- | --- |
| Subject | Hồ sơ thuộc ai, có bị gắn sai người không? |
| Asset/field | Xóa field, bản ghi, quan hệ hay toàn tài sản? |
| Purpose | Ngừng dùng cho hoạt động nào? |
| Version | Phiên bản sai nào, version mới nào thay thế? |
| Data category/classification | Có dữ liệu nhạy cảm, attachment hoặc dẫn xuất không? |
| Lineage | Những hệ thống, cache, event, file, model feature nào đã nhận? |
| Recipient | Bên nào đã được chia sẻ và cần thông báo? |
| Retention | Bản nào phải xóa, bản nào còn nghĩa vụ giữ có kiểm soát? |
| Operational state | Có job/queue/import/replay nào có thể tạo lại giá trị không? |
| Verification | Bằng chứng nào chứng minh đã sửa/xóa trong từng phạm vi? |

**Không xóa hồ sơ người A vì nó bị gắn nhầm vào người B**. Trong tình huống đó, mục tiêu ban đầu có thể là **unlink khỏi B** và khôi phục quan hệ đúng, không xóa tài sản hợp lệ của A.

## 13. Chống lỗi gán nhầm danh tính và tenant

Một số lỗi khó phát hiện vì khóa và format đều hợp lệ:

- API cho phép client tự gửi tenantId rồi query theo giá trị đó.
- Một job import dùng email thay ID ổn định để join.
- Hai người cùng tên bị merge.
- OCR gán tài liệu theo thứ tự file thay vì documentRef.
- Event consumer dùng orderRef không có namespace tenant.
- Một mapping từ CRM tới warehouse đổi khóa do schema migration.

### 13.1. Ràng buộc kỹ thuật

- Xác minh định danh/tenant từ nguồn server-side đáng tin.
- Dùng khóa ổn định và composite constraints khi phù hợp.
- Kiểm tra quan hệ **actor–record–tenant** ở mọi đường đọc và sửa.
- Rà soát thuật toán entity resolution, không merge tự động theo một field yếu.
- Giữ provenance của liên kết và version của từng mapping.
- Thử cross-tenant, same-name, stale mapping, duplicate external IDs.
- Khi phát hiện misattribution, ưu tiên chặn disclosure và sửa graph liên kết.

### 13.2. Referential integrity hỗ trợ nhưng không đủ

Foreign key bảo đảm khóa tham chiếu tồn tại; nó **không bảo đảm người A thật sự là chủ thể của tài liệu X**. Cần business validation, evidence về quan hệ và audit.

## 14. Database: Sửa và xóa nhất quán trong một transaction

Một phương án xử lý có thể gồm **đánh dấu case**, cập nhật record hiện hành và tạo outbox event trong **cùng giao dịch**, để consumer sau đó nhận lệnh invalidation/correction. Tuy nhiên, xóa ở hệ thống phân tán cần các bước bổ sung ngoài transaction của database nguồn.

### 14.1. Ví dụ optimistic locking

~~~sql
-- Ví dụ SQL mô tả ý tưởng, không phải migration sản xuất.
-- Quyền trên record, tenant và field đã được xác minh trước đó.

UPDATE customer_contacts
SET contact_value = :verified_new_value,
    version = version + 1,
    verified_at = CURRENT_TIMESTAMP
WHERE contact_ref = :approved_contact_ref
  AND tenant_id = :trusted_tenant_id
  AND version = :expected_version
  AND review_state = 'CORRECTION_APPROVED';

-- 0 rows updated: version đã đổi, record không còn đúng scope
-- hoặc điều kiện review không đạt; cần đọc lại và xử lý conflict.
~~~

**Optimistic locking** giúp tránh người xử lý dùng dữ liệu cũ ghi đè sửa đổi mới. Không được coi **0 rows updated** là thành công rồi phát sự kiện xóa; phải xác minh nguyên nhân trước khi tiếp tục.

### 14.2. Transactional outbox

Một transaction có thể:

1. Xác minh trạng thái hồ sơ và permission.
2. Sửa hoặc đánh dấu loại bỏ giá trị hiện hành.
3. Thay đổi các bảng cùng transaction theo ràng buộc.
4. Tạo **outbox record** chỉ mang assetRef, version, action và scope cần thiết.
5. Commit; worker riêng phát event từ outbox, có retry và audit.

Nếu sửa DB rồi publish event độc lập ngoài transaction, một sự cố ở giữa có thể khiến nguồn đã sửa nhưng consumer tiếp tục dùng dữ liệu cũ. Outbox giảm khoảng trống này nhưng **không bảo đảm tất cả consumer đã áp dụng**; vẫn cần idempotency và reconcile.

## 15. Logical delete, hard delete, tombstone và unlink

### 15.1. Logical delete

Một record có thể được đánh dấu:

~~~text
record_id = C-DEMO-001
lifecycle_state = INVALIDATED
invalidated_at = timestamp
replacement_ref = C-DEMO-002
~~~

Đây là dữ liệu minh họa. **Logical delete** không tự loại giá trị khỏi ổ đĩa; các ứng dụng đọc trực tiếp bảng hoặc dùng bản export có thể vẫn thấy. Nó đòi kiểm tra ở mọi đường truy vấn và lifecycle cuối cùng.

### 15.2. Hard delete

**Physical/hard delete** là loại bản ghi hoặc field khỏi storage cụ thể. Cần xem:

- khóa ngoại và dữ liệu phụ thuộc;
- index, materialized views, search snapshots;
- transaction và rollback phù hợp;
- replication, transaction logs và backup;
- nghĩa vụ giữ bản chứng cứ;
- hoạt động của consumer dùng ID cũ.

**Hard delete ở primary DB không có nghĩa đã loại mọi bản copy**.

### 15.3. Tombstone

Một **tombstone** là tín hiệu “giá trị/đối tượng này đã bị loại hoặc không còn hiệu lực”, thường dùng trong hệ thống phân tán để ngăn consumer tiếp tục phục vụ hoặc tái tạo dữ liệu cũ.

Ví dụ event:

~~~json
{
  "eventType": "ContactInvalidated",
  "assetRef": "CONTACT-DEMO-042",
  "subjectRef": "SUBJECT-DEMO-007",
  "recordVersion": 12,
  "reasonCode": "WRONG_SUBJECT_ASSOCIATION",
  "eventRef": "EVENT-DEMO-301"
}
~~~

Event ví dụ dùng mã tham chiếu, **không mang giá trị liên hệ gốc**. Tombstone có thể vẫn là metadata liên kết được với cá nhân, cần quyền và thời hạn phù hợp.

### 15.4. Unlink là thao tác riêng

Nếu attachment của A bị nối sai vào B, **xóa liên kết B–attachment** chứ không mặc nhiên xóa chính attachment (vốn có thể là tài sản hợp lệ của A). Khi xóa quan hệ, phải loại đường hiển thị sai và cập nhật search index, permission cache, export và consumer liên quan.

## 16. Event ordering và chống tái tạo dữ liệu sai

Trong hệ thống bất đồng bộ, một event cũ có thể đến **sau** event sửa/xóa. Nếu consumer áp dụng theo thứ tự nhận, dữ liệu sai có thể sống lại.

~~~text
T1: ContactUpdated(version=5, value=sai)
T2: ContactCorrected(version=6, value=đúng)
T3: ContactInvalidated(version=7)

Delivery order ở consumer có thể là:
  version=6 -> version=7 -> version=5

Consumer không được áp version=5 sau khi đã thấy version=7.
~~~

### 16.1. Quy tắc consumer cơ bản

~~~text
function applyContactEvent(event):
    currentVersion = lookupCurrentVersion(event.assetRef)

    if event.version <= currentVersion:
        acknowledgeDuplicateOrStale(event)
        return

    if event.action == INVALIDATE:
        removeFromActiveReadModel(event.assetRef)
        recordMinimalTombstone(event.assetRef, event.version)
        return

    if event.action == CORRECT:
        applyApprovedProjection(event)
        storeVersion(event.version)
        return

    markNeedsReview(event)

# Cần xử lý gaps, mất event, out-of-order, partition key,
# source-of-truth và policy của mỗi loại read model.
~~~

Không mặc định **version lớn hơn** hợp lệ nếu actor hoặc source phát event không có thẩm quyền. Version chỉ giúp order sau khi đã xác minh event.

### 16.2. Replay/backfill

Khi rebuild read model từ event lịch sử, cần **loại hoặc áp các correction/tombstone theo thứ tự logic và version**, tránh tái xuất bản ghi đã bị xóa. Nếu stream có retention khiến tombstone bị xóa trước snapshot cũ, cơ chế rebuild phải có registry trạng thái hiện hành hoặc cách reconcile khác phù hợp.

## 17. Saga xóa xuyên nhiều dịch vụ

Một yêu cầu xóa/sửa có thể đi qua database nguồn, cache, search, reporting, file export, partner và backup. Không thể có một ACID transaction bao toàn bộ những hệ thống đó.

### 17.1. Các trạng thái minh họa

~~~text
RECEIVED
 -> IDENTIFIED
 -> EVIDENCE_REVIEWED
 -> APPROVED_FOR_ACTION
 -> SOURCE_UPDATED
 -> DOWNSTREAM_PENDING
 -> RECONCILING
 -> VERIFIED_COMPLETE

Nhánh khác:
RECEIVED -> DISPUTED -> PENDING_REVIEW
RECEIVED -> DENIED_WITH_REASON
DOWNSTREAM_PENDING -> PARTIAL_FAILURE -> RETRY_OR_ESCALATE
~~~

**VERIFIED_COMPLETE** phải được hiểu theo **phạm vi được kiểm chứng**. Nếu đối tác chưa phản hồi hoặc backup chưa đến cuối vòng đời, báo cáo phải thể hiện trạng thái còn mở, thay vì kết luận toàn bộ dữ liệu đã biến mất.

### 17.2. Idempotency

Retry cùng một yêu cầu không được tạo nhiều bản ghi lỗi hoặc xóa nhầm tài sản mới:

- Dùng **caseRef/requestRef** và asset/version đã được xác minh.
- Phân biệt retry của cùng lệnh với yêu cầu mới.
- Cập nhật trạng thái dựa trên precondition thay vì chỉ “xóa nếu tồn tại”.
- Xử lý sự kiện trùng ở consumer theo eventRef/version.
- Lưu kết quả có đủ metadata mà không giữ raw giá trị sai.
- Kiểm tra trước khi xóa để không áp lệnh cũ lên record đã được liên kết hợp lệ lại.

### 17.3. Compensation không phải lúc nào cũng có

Có thể rollback một cập nhật DB, nhưng **không thể thu hồi hoàn toàn** một email/file đã được recipient tải. Vì vậy **giảm tác động, hạn chế chia sẻ sớm và đánh giá an toàn trước khi phát** là một phần thiết yếu của thiết kế.

## 18. Cô lập dữ liệu sai trong khi điều tra

Khi chưa biết giá trị nào đúng nhưng việc tiếp tục sử dụng có thể gây hại, có thể áp dụng **quarantine hoặc restriction**.

Ví dụ:

~~~json
{
  "assetRef": "PROFILE-DEMO-040",
  "fieldRef": "emergencyContact",
  "qualityState": "DISPUTED",
  "effectiveUse": "RESTRICTED_UNTIL_REVIEW",
  "reviewCaseRef": "REVIEW-DEMO-018"
}
~~~

Không cần đưa thông tin liên hệ gốc vào event/trạng thái audit. Những consumer có thể chỉ cần biết **không được dùng thông tin này cho quyết định hiện tại**.

### 18.1. Restriction cần nghĩa vụ cho từng consumer

- API trả lỗi hoặc trạng thái “đang xác minh” phù hợp, không phát raw value.
- Notification không gửi tới contact đang bị nghi gắn nhầm.
- Data warehouse gắn quality flag hoặc loại khỏi tập số liệu quyết định khi cần.
- Search index và cache không tiếp tục trả giá trị active.
- Workflow an toàn có đường xử lý thay thế được duyệt nếu thiếu giá trị.

**Không biến quarantine thành trạng thái giữ dữ liệu vô thời hạn**. Cần owner, mốc review, cách kết thúc và retention.

## 19. API correction/delete: Hợp đồng rõ và an toàn

Một API không nên nhận request mơ hồ kiểu **DELETE /users/{id}** rồi xóa toàn bộ hồ sơ khi người dùng chỉ báo một email gắn nhầm.

Mô hình minh họa:

~~~json
{
  "requestType": "CORRECT_OR_REMOVE_INACCURATE_DATA",
  "assetRef": "CONTACT-DEMO-042",
  "fieldRef": "recipientPhone",
  "issueType": "WRONG_SUBJECT_ASSOCIATION",
  "requestedAction": "UNLINK_AND_REVIEW",
  "evidenceRef": "EVIDENCE-DEMO-003"
}
~~~

Response khởi tạo case:

~~~json
{
  "caseRef": "QUALITY-DEMO-019",
  "status": "RECEIVED",
  "scopeReview": "PENDING"
}
~~~

Không cần gửi **raw số điện thoại sai** trong response. Tài sản, quyền, actor và evidence được xác minh ở server; không tin client tự khai `approved=true` hoặc `tenantId`.

### 19.1. Bảo vệ trước IDOR và lộ tồn tại

Một requester không nên thay assetRef để xóa thông tin của người khác. API phải xác minh actor–tenant–record–field relationship và chỉ trả trạng thái phù hợp, tránh thông báo chi tiết làm lộ một hồ sơ nhạy cảm có tồn tại.

### 19.2. Không dùng lỗi 200/204 làm bằng chứng hoàn tất downstream

Một HTTP response có thể chỉ báo lệnh đã **được nhận hoặc xóa tại nguồn**. Trạng thái xử lý cache, warehouse, provider, export và backup là **các bước khác**, có thể chưa hoàn tất. Contract nên định nghĩa trạng thái rõ.

## 20. Cache, search index và materialized view

Sửa dữ liệu ở primary DB mà không làm mới cache có thể khiến người dùng tiếp tục thấy thông tin sai.

| Thành phần | Rủi ro | Biện pháp |
| --- | --- | --- |
| Redis/application cache | Giá trị sai còn tới khi TTL | Invalidate theo asset/version, cân nhắc TTL |
| CDN/page cache | Response đã render còn được phục vụ | Purge theo phạm vi/URL đúng, không lộ qua cache key |
| Search index | Bản dẫn xuất chưa được reindex | Delete/update document và kiểm chứng query |
| Materialized view | Snapshot chưa refresh | Refresh hoặc corrective update theo policy |
| Client local/offline cache | Thiết bị dùng bản cũ khi offline | TTL, version, sync/invalidation sau kết nối |
| Browser cache | Người dùng xem giá trị cũ | Chính sách cache phù hợp loại dữ liệu |
| Feature store | Model sử dụng field lỗi | Correction/rebuild theo lineage và purpose |

### 20.1. Đừng chỉ chờ TTL khi có tác hại ngay

Với email gắn nhầm hoặc thông tin an toàn sai, chờ cache hết hạn có thể không phù hợp. Cần đánh giá **cơ chế invalidation chủ động**, đường fallback và khả năng thực thi ở từng consumer.

### 20.2. Kiểm chứng ở đường đọc thực tế

Không chỉ kiểm tra database đã thay. Hãy gọi API, search, UI và những read model được phê duyệt bằng dữ liệu giả/fixture để xác nhận **giá trị sai không còn được phục vụ như dữ liệu hiện hành**.

## 21. Data warehouse, analytics và dữ liệu dẫn xuất

Một giá trị sai có thể đã đi vào báo cáo, bảng tổng hợp, mô hình phân tích hoặc profile được xây từ nhiều nguồn.

Ví dụ địa chỉ người A gắn nhầm B làm:

- số đơn theo vùng bị tính sai;
- báo cáo đối soát ghi nhận sai tenant;
- một risk score được tính từ lịch sử bị gán nhầm;
- dashboard chứa các bản snapshot chưa sửa;
- một file CSV đã gửi ra ngoài.

### 21.1. Không chỉ xóa một row warehouse

Cần xác định **data lineage**:

~~~text
Source field -> ETL mapping -> Warehouse column
             -> Derived metric -> Dashboard
             -> Export snapshot -> Recipient
~~~

Sau correction, có thể phải **recompute aggregate, invalidate feature, sửa mapping và phát thông báo về báo cáo đã sai**. Không mặc định mọi chỉ số lịch sử phải bị thay: báo cáo ghi nhận “dữ liệu đã biết tại thời điểm đó” có thể cần version/ghi chú thay vì lặng lẽ sửa quá khứ.

### 21.2. Không tạo thêm dữ liệu thừa khi đối soát

Quy trình reconcile có thể dùng **assetRef, row count, version, checksum phù hợp và metadata**. Nếu cần xem giá trị gốc để phân giải, dùng viewer có quyền hạn chế; không dump toàn bộ raw table vào ticket, log hoặc bảng đối soát công khai.

### 21.3. Dữ liệu dẫn xuất có thể vẫn nhạy cảm

Hash, token, embedding, feature vector hoặc aggregate có thể liên kết đến cá nhân. Xóa/sửa ở nguồn không tự khiến dẫn xuất hết rủi ro. Xác định liệu dẫn xuất có còn **chứa/suy ra giá trị sai** và cơ chế cập nhật phù hợp.

## 22. Event, export, PDF, ảnh và file đã phát

Một file hoặc ảnh có thể còn ở:

- object storage, file server;
- email attachment, helpdesk ticket;
- signed URL hoặc download cache;
- laptop, thiết bị đối tác;
- bản PDF có text layer, annotations;
- ảnh gốc, thumbnail, bản crop và OCR text;
- message broker, DLQ, replay topic.

### 22.1. File export không tự cập nhật khi nguồn thay đổi

Sửa số điện thoại trong database không sửa các CSV/XLSX đã tải. Nếu một bản export cũ được phân phối vì mục đích còn hiệu lực, cần **đánh giá cách thông báo đính chính hoặc thay thế file** cho những recipient phù hợp. Không hứa thu hồi mọi file đã tải nếu không có khả năng kỹ thuật/quy trình.

### 22.2. PDF và chứng từ

Nếu lỗi nằm trong một chứng từ đã phát, có thể cần quy trình **đính chính, thu hồi phiên bản, phát lại bản mới và đánh dấu bản cũ không còn dùng**, tùy đặc tính tài liệu. Không dùng thao tác redaction đơn giản để sửa một chứng từ lịch sử mà không có dấu vết phù hợp. Khi loại nội dung nhạy cảm khỏi PDF phát hành, phải kiểm chứng **text layer, file nhúng, annotation và metadata**.

### 22.3. Signed URL và quyền tải

Thu hồi quyền tải hoặc để link hết hạn có thể ngăn truy cập mới, nhưng không xóa các file đã được recipient lưu. Xem **lifecycle của bản gốc và bản phát hành** là hai vấn đề riêng.

## 23. Log, audit và bằng chứng: Tránh giữ lại giá trị sai

Một lỗi phổ biến là xóa field sai khỏi DB nhưng **logger đã ghi full request/response**, khiến giá trị sai tiếp tục tồn tại ở APM, search logs hoặc ticket hỗ trợ.

### 23.1. Mẫu audit metadata

~~~json
{
  "event": "data_quality.correction.applied",
  "caseRef": "QUALITY-DEMO-019",
  "assetRef": "CONTACT-DEMO-042",
  "fieldRef": "recipientPhone",
  "action": "UNLINK",
  "reasonCode": "WRONG_SUBJECT_ASSOCIATION",
  "sourceVersion": 11,
  "resultVersion": 12,
  "policyRef": "accuracy-remediation-v2",
  "downstreamState": "RECONCILIATION_PENDING"
}
~~~

Không chép số điện thoại sai vào audit, nhất là nếu nó thuộc người khác. **AssetRef và caseRef cũng có khả năng liên kết dữ liệu cá nhân**, nên cần quyền, retention và mục đích riêng.

### 23.2. Nếu log đã chứa dữ liệu sai?

- Ngừng ghi raw payload ở logger/gateway/APM.
- Xác định nơi lưu và những hệ thống đã index/replicate.
- Đánh giá xử lý theo chính sách retention, yêu cầu điều tra và khả năng xóa/giảm dữ liệu.
- Tách evidence cần giữ khỏi log vận hành thông thường nếu cần.
- Đảm bảo ticket, alert, dashboard và bản export log không còn mở rộng phạm vi.
- Ghi **phạm vi đã xử lý và phần chưa thể xóa tức thời**.

Không xóa mù quáng bằng chứng phục vụ điều tra đang diễn ra; cũng không lấy “cần audit” làm lý do giữ mọi raw value vô thời hạn.

## 24. Backup, restore và dữ liệu đã xóa

Backup tồn tại để khôi phục hệ thống. Một giá trị sai có thể được ghi trong snapshot cũ ngay cả sau khi primary DB đã được sửa/xóa.

### 24.1. Không đồng nhất “đã xóa active” và “đã xóa backup”

- **Active source:** không phục vụ sai lệch, có cập nhật chính xác.
- **Backup:** có thể là bản bất biến được bảo vệ tới khi hết vòng đời.
- **Restore:** có thể hồi sinh giá trị sai vào môi trường đang hoạt động nếu không reconcile.
- **Deletion registry/manifest:** cung cấp danh sách tham chiếu/version và hành động phải áp sau phục hồi, nếu cần trong kiến trúc.
- **Operational evidence:** ghi rõ những bản sao nào đã được xử lý, bản nào có lịch riêng và biện pháp bảo vệ tạm.

### 24.2. Quy trình restore an toàn

~~~text
restore backup -> đặt trong vùng kiểm soát
               -> áp các correction/deletion/tombstone còn hiệu lực
               -> cập nhật nhãn và policy phiên bản mới
               -> tái dựng index/cache/read model
               -> xác minh bản ghi sai không còn được phục vụ
               -> chỉ sau đó mới mở lưu lượng theo kế hoạch
~~~

Không dùng backup như một đường lách để khôi phục hồ sơ đã hết quyền xử lý. Nhưng cũng không tự xóa dữ liệu sao lưu cần cho nhiệm vụ khôi phục mà không đánh giá nghĩa vụ và an toàn vận hành.

## 25. Dữ liệu kiểm thử và môi trường phi sản xuất

Một lỗi dữ liệu có thể lan sang staging hoặc CI nếu QA copy production để tái hiện vấn đề. Điều này nhân bản thông tin sai và có thể lộ dữ liệu cá nhân trong môi trường ít kiểm soát.

Thực hành:

1. Mặc định tạo **synthetic fixtures** mô phỏng lỗi.
2. Dùng mã tham chiếu và giá trị giả có mẫu nhận diện rõ.
3. Nếu tình huống ngoại lệ phải dùng dữ liệu thật, cần review purpose, scope, masking, quyền, thời hạn và cleanup.
4. Không đính kèm database dump production vào bug report rộng quyền.
5. Đảm bảo test data không bị đẩy sang analytics provider, APM hoặc snapshot dài hạn.
6. Khi sửa sai, kiểm tra ETL/export job không tự dùng lại sample lỗi làm dữ liệu sản xuất.
7. Sử dụng test cho tính đúng của xóa/sửa ở API, event, cache, report và restore.

**Một nhãn test_only không khiến dữ liệu thật trở thành dữ liệu giả.** Đánh giá từ nguồn, nội dung và khả năng liên kết.

## 26. AI/OCR và dữ liệu sai do trích xuất/suy luận

AI hoặc OCR có thể tạo thông tin sai mà format hoàn toàn hợp lệ:

- OCR đọc nhầm một ký tự của mã định danh.
- Mô hình gán thông tin của người A cho người B.
- Trích xuất sai trường từ hai trang tài liệu.
- Tóm tắt bỏ ngữ cảnh, biến nhận định chưa xác minh thành sự thật.
- Embedding/feature store còn chứa biểu diễn cũ sau correction.

### 26.1. Phân biệt nguồn và kết quả dẫn xuất

Khi OCR sai nhưng ảnh nguồn đúng, thường cần **sửa/invalidating bản OCR**, không xóa ảnh gốc chỉ vì text bị nhầm. Tuy nhiên, nếu ảnh vốn được thu thập vượt nhu cầu, cũng phải xem xét retention và quyền của ảnh riêng.

### 26.2. Không để giá trị chưa kiểm chứng làm nguồn sự thật

Một kết quả từ mô hình nên có provenance, confidence nếu phù hợp, version và trạng thái review. Với quyết định có tác động cao, cần kiểm soát thích hợp để **không tự hành động trên dữ liệu chưa xác minh**. Confidence cao không chứng minh độ chính xác tuyệt đối.

### 26.3. Cập nhật dẫn xuất và giới hạn của machine learning

Nếu dữ liệu sai đã được dùng để tạo feature, embedding hoặc huấn luyện mô hình, việc xóa một row nguồn **không tự bảo đảm ảnh hưởng của nó biến mất khỏi mọi artifact**. Cần đánh giá lineage, khả năng rebuild/retrain hoặc các biện pháp phù hợp với loại mô hình, quyền, tác động và yêu cầu áp dụng; **không hứa “unlearning hoàn toàn” nếu chưa có bằng chứng kỹ thuật**.

## 27. Dữ liệu sai đã chia sẻ tới đối tác

Sau khi dữ liệu rời tổ chức, việc sửa/xóa phụ thuộc **danh sách recipient, quyền, hợp đồng/điều kiện chia sẻ, kênh kỹ thuật và phản hồi thực tế**.

### 27.1. Notification tối thiểu

Một thông điệp correction/deletion có thể chứa:

~~~json
{
  "eventType": "SharedDataCorrectionNotice",
  "shareRef": "SHARE-DEMO-021",
  "assetRef": "CONTACT-DEMO-042",
  "action": "INVALIDATE_PREVIOUS_VALUE",
  "effectiveVersion": 12,
  "scopeRef": "ACTIVE_DELIVERY_ONLY",
  "reasonCode": "ACCURACY_REMEDIATION"
}
~~~

Không cần đính kèm giá trị sai trong thông báo. Nếu recipient cần giá trị đúng, họ có thể tra cứu lại **qua đường được phân quyền và mục đích xác định**, tránh phát raw contact đến mọi người nhận.

### 27.2. Theo dõi xác nhận

| Trạng thái recipient | Ý nghĩa |
| --- | --- |
| NOTIFIED | Đã phát yêu cầu xử lý |
| ACKNOWLEDGED | Đối tác ghi nhận yêu cầu |
| APPLIED | Đối tác báo đã xử lý |
| VERIFIED | Có bằng chứng ở phạm vi phù hợp |
| REJECTED_WITH_REASON | Đối tác nêu điều kiện/ngoại lệ chưa thể xử lý |
| UNREACHABLE/PENDING | Chưa xác minh, phải tiếp tục theo dõi |

**ACKNOWLEDGED khác VERIFIED.** Một HTTP 200 từ webhook chỉ chứng minh endpoint trả phản hồi, không xác nhận mọi bản sao downstream đã được cập nhật hoặc xóa.

### 27.3. Tránh gửi bản sửa tới recipient không còn quyền

Không tự gửi dữ liệu đúng nguyên bản cho mọi recipient từng thấy dữ liệu sai. Có thể một partner đã kết thúc nhiệm vụ hoặc không còn quyền nhận trường đó. Notification về invalidation có thể đủ; dữ liệu mới cần đánh giá quyền riêng.

## 28. Policy-as-code cho xử lý dữ liệu sai

Pseudo YAML dưới đây mô tả nguyên tắc, **không phải một policy engine chạy trực tiếp**:

~~~yaml
policy_id: inaccurate_data_remediation
version: 2
taxonomy_ref: company-classification-v2

defaults:
  unknown_owner_or_subject: review_required
  uncertain_accuracy: restrict_high_impact_use
  unapproved_destructive_action: deny
  reuse_invalidated_value: forbidden
  raw_personal_data_in_operational_log: forbidden

cases:
  - issue_type: WRONG_VALUE
    permitted_actions:
      - verify_source
      - rectify
      - invalidate_old_read_models
    require:
      - trusted_actor_and_record_relationship
      - evidence_review
      - version_precondition

  - issue_type: WRONG_SUBJECT_ASSOCIATION
    permitted_actions:
      - temporarily_restrict_access
      - unlink_wrong_relationship
      - correct_lineage
      - notify_approved_recipients
    require:
      - subject_mapping_review
      - tenant_scope_verification
      - downstream_reconciliation

  - issue_type: UNNECESSARY_STALE_VALUE
    permitted_actions:
      - stop_new_collection
      - retire_active_value
      - delete_eligible_copies
    require:
      - purpose_and_retention_review
      - copy_inventory

  - issue_type: HISTORICAL_IMMUTABLE_RECORD
    permitted_actions:
      - add_correction_annotation
      - restrict_active_use
      - create_superseding_record
    require:
      - evidence_and_integrity_review

execution:
  use_idempotency_key: true
  use_versioned_correction_events: true
  never_publish_unverified_raw_values: true
  track_copy_level_status: true
  reconcile_after_restore: true
  avoid_unapproved_delete_of_other_subjects: true

audit:
  capture_case_and_policy_refs: true
  capture_action_scope_and_result: true
  do_not_duplicate_inaccurate_raw_values: true
~~~

Các policy tham chiếu phải kết nối với **owner, source-of-truth, data classification, recipient, retention và evidence**. Không cho client tự đặt `verified=true` rồi vượt bước review.

### 28.1. Không dùng một quyết định DELETE cho mọi loại sai

Một enum **WRONG_VALUE** và **WRONG_SUBJECT_ASSOCIATION** cần action khác nhau. Policy phải phản ánh tác động của hành động đối với **người thực sự sở hữu dữ liệu** và đối với khả năng phục hồi/chứng cứ.

## 29. Giả mã orchestration an toàn

~~~text
function processInaccurateDataCase(actorToken, request):
    actor = verifyIdentityAndAuthorization(actorToken)
    asset = resolveTrustedAssetRef(request.assetRef)
    scope = verifyTenantSubjectAndFieldScope(actor, asset, request)

    if actor invalid or scope invalid:
        return SAFE_REJECTION

    case = createOrLoadIdempotentCase(
        request.caseRef, asset.ref, request.issueType
    )

    evidence = collectMinimalAuthorizedEvidence(case)
    decision = reviewAccuracyAndApplicableRetention(
        case, asset, evidence, sourceOfTruth(asset)
    )

    if decision == DISPUTED or decision == INSUFFICIENT:
        restrictHighRiskUseWhenAppropriate(asset, case)
        return REVIEW_PENDING

    plan = buildScopedRemediationPlan(
        decision.action,
        currentAssetVersion(asset),
        affectedRelationships(asset),
        approvedRecipients(asset),
        eligibleCopiesAndExceptions(asset)
    )

    authorizeDestructiveOrCorrectiveAction(actor, plan)

    transaction:
        verifyExpectedVersionAndState(plan)
        applyCorrectionUnlinkOrEligibleDeletion(plan.sourceChanges)
        persistMinimalDecisionMetadata(case, plan)
        appendVersionedOutboxEvents(plan)
    commit

    for target in plan.downstreamTargets:
        dispatchIdempotentRemediation(target, plan)
        trackAppliedAndVerifiedStatus(target)

    reconcileCachesIndexesExportsAndReadModels(plan)
    scheduleBackupRestoreReconciliation(plan)

    if allRequiredControlsVerified(plan):
        markCaseCompleteWithExplicitScope(plan)
    else:
        markCasePartiallyCompleteWithOutstandingTargets(plan)

    return caseStatusWithoutRawSensitiveValues(case)

# Thiết kế minh họa. Cần chuẩn hóa transaction,
# concurrency, nguồn chứng cứ, retry, timeout,
# tác vụ an toàn, xử lý lỗi và quyền cho từng target.
~~~

### 29.1. Tách yêu cầu, kế hoạch và execution

- **Request**: người dùng báo lỗi, không tự là lệnh DELETE có toàn quyền.
- **Decision**: owner/quy trình đáng tin chọn xử lý sau xác minh.
- **Plan**: chỉ rõ asset/field/version, nguồn, bản sao, exception, người nhận.
- **Execution**: worker thực thi, có idempotency và quan sát trạng thái.
- **Verification**: kiểm tra hành vi thực tế, không chỉ job báo SUCCESS.

### 29.2. Failure mode phải dự đoán trước

- Worker crash sau khi cập nhật nguồn nhưng trước thông báo downstream.
- Event trùng hoặc out-of-order.
- Cập nhật đồng thời làm source version thay đổi.
- Cache invalidation thành công nhưng search index thất bại.
- Provider nhận request rồi timeout không biết đã áp hay chưa.
- File export đã rời hệ thống nên không thể xóa từ xa.
- Backup phục hồi phiên bản cũ.
- Chứng cứ mới khiến kết luận ban đầu phải thay đổi.

Kết quả đúng là **trạng thái có thể reconcile và kiểm chứng**, không phải cố biến mọi hệ thống thành một transaction toàn cục.

## 30. Kiểm thử end-to-end cho xóa dữ liệu sai

| Test case | Kết quả kỳ vọng |
| --- | --- |
| Email hiện hành sai, đã xác minh giá trị mới | Nguồn hiện hành sửa đúng, old value không được dùng tiếp |
| Email sai thuộc người khác | Không làm lộ/đưa email sai vào audit hoặc notification |
| Attachment của A gắn nhầm B | Gỡ liên kết và quyền xem từ B; không xóa nhầm tài sản A |
| Hai người cùng tên | Không auto-merge/xóa dựa một thuộc tính yếu |
| Chỉ có nghi vấn chưa xác minh | Mark disputed/restrict theo policy, không sửa mù |
| Event version 5 tới sau tombstone version 7 | Consumer không tái áp giá trị cũ |
| Sửa đồng thời trên cùng field | Optimistic lock phát hiện conflict |
| API user khác gửi assetRef | Authorization từ chối, tránh lộ tồn tại |
| Correction case gửi lặp | Idempotent, không tạo nhiều lần xử lý sai |
| Worker thất bại giữa chừng | Reconcile pending targets, không báo hoàn tất |
| Search và cache còn giá trị cũ | Invalidation/reindex, test API thực tế |
| Warehouse có aggregate sai | Recompute/annotation theo mục đích và lineage |
| Raw request trong log lỗi | Không ghi thêm, xử lý bản log đã phát theo policy |
| Export CSV cũ chứa sai | Có kế hoạch thông báo/thay file trong phạm vi có thể |
| Signed URL đã bị revoke | Không tải mới, không tuyên bố xóa file đã tải |
| Backup restore từ trước correction | Không phục vụ dữ liệu sai sau reconcile |
| Ảnh/OCR sai | Sửa bản dẫn xuất, không tự xóa ảnh gốc hợp lệ |
| Provider trả 200 cho webhook delete | Chưa coi VERIFIED nếu chỉ ACK |
| Consumer mới replay stream cũ | Không tái tạo giá trị invalidated |
| Sự kiện tác động an toàn | Có đường phản ứng ưu tiên, giảm tác hại và giữ evidence |
| Yêu cầu thuộc ngoại lệ giữ hồ sơ | Không xóa mù, hạn chế dùng và ghi nguồn quyết định |
| Unit test tạo hồ sơ giả | Không phải dùng dữ liệu production |
| Hệ thống không xác định được owner | Dừng hành động phá hủy, chuyển review |
| Correction cần thay nhãn dữ liệu | Giữ version/provenance và kiểm soát phân quyền |

### 30.1. Given–When–Then

~~~text
Given:
  - tài liệu thuộc chủ thể A
  - do lỗi mapping tài liệu hiển thị ở hồ sơ B
  - B không có quyền xem tài liệu của A
When:
  - hệ thống xác nhận WRONG_SUBJECT_ASSOCIATION
Then:
  - đường đọc từ hồ sơ B bị chặn trước
  - liên kết sai bị loại hoặc sửa trong giao dịch phù hợp
  - search, cache, export và consumer được rà soát
  - tài liệu hợp lệ của A không bị xóa nhầm
  - audit chỉ ghi metadata tối thiểu

Given:
  - contact version 7 đã bị invalidated
  - một event ContactUpdated version 5 bị replay
When:
  - consumer xử lý event cũ
Then:
  - consumer không phục hồi raw value
  - version/tombstone hiện hành vẫn được giữ
  - theo dõi replay nếu có dấu hiệu bất thường

Given:
  - nguồn đã xóa thông tin sai
  - backup chứa snapshot trước ngày sửa
When:
  - operator phục hồi hệ thống
Then:
  - apply deletion/correction registry trước khi mở read model
  - stale index/cache được tái dựng đúng
  - record sai không xuất hiện ở API có quyền
~~~

Kiểm thử phải gồm **nguồn, event broker, database, API, search/cache, warehouse, file, đối tác và restore**, cả đường lỗi, retry, timeout, race condition. Unit test cho hàm xóa một row chưa đủ.

## 31. Chỉ số đo chất lượng và hiệu lực xóa

| Chỉ số | Câu hỏi quản trị | Giới hạn diễn giải |
| --- | --- | --- |
| Số case dữ liệu sai theo loại | Loại lỗi nào thường xảy ra? | Có thể tăng vì phát hiện tốt hơn |
| Tỷ lệ case có owner/source-of-truth | Quyết định được quản trị không? | Có owner chưa chứng minh dữ liệu đúng |
| Thời gian tới khi chặn sử dụng sai | Có giảm tác hại kịp thời không? | Phải phân theo tác động |
| Thời gian xác minh nguồn/chủ thể | Chậm ở evidence hay workflow? | Không nên tối ưu bằng cắt bước kiểm chứng |
| Tỷ lệ sửa/xóa đúng version | Có tránh overwrite/race không? | Phải kiểm tra logic nghiệp vụ |
| Số copy downstream còn pending | Đã xử lý đủ các bản sao được biết chưa? | Không thể bao quát mọi bản sao ngoài tổ chức |
| Tỷ lệ event replay tái tạo lỗi | Có kiểm soát tombstone/version không? | Cần test điều kiện rebuild |
| Số hồ sơ xóa nhầm hoặc unlink sai | Có gây hại trong remediation không? | Những lỗi hiếm vẫn rất nghiêm trọng |
| Tỷ lệ báo cáo/aggregate đã reconcile | Dữ liệu dẫn xuất có được cập nhật? | Không đồng nghĩa model AI đã được xử lý |
| Số exception retention có owner | Có lý do giữ và mốc review không? | Không cho phép giữ raw vô thời hạn |
| Số raw values trong log/test phát hiện | Có kiểm soát secondary copy không? | Độ bao phủ scanner có thể thiếu |
| Tỷ lệ case VERIFIED theo phạm vi | Có evidence runtime không? | Không được coi ACK như VERIFIED |
| Số lần xóa/sửa bị đảo lại từ backup | Quy trình restore có bảo vệ lifecycle không? | Cần diễn tập restore định kỳ theo kế hoạch |

Một dashboard có **0 case sai** có thể chỉ là hệ thống không phát hiện hoặc người dùng không có kênh báo lỗi. Đo cả **coverage, false positives/negatives, khiếu nại, tác động và độ tin cậy của chứng cứ**.

### 31.1. Metric phải tuân cùng chính sách bảo vệ dữ liệu

Không đưa raw số điện thoại sai, tài liệu nhạy cảm hoặc tên người vào nhãn metrics. Dùng caseRef và số liệu tổng hợp có phạm vi phù hợp; các tham chiếu vẫn cần quyền và retention.

## 32. Quy trình ứng phó khi dữ liệu sai đã gây sự cố

Nếu dữ liệu sai làm lộ thông tin hoặc gây tác hại an toàn, không chỉ mở ticket data quality thông thường. Một luồng xử lý có thể:

1. **Ngăn tác hại tiếp tục**: khóa đường chia sẻ sai, hạn chế truy cập hoặc dùng fallback được duyệt.
2. **Xác định phạm vi**: ai bị ảnh hưởng, dữ liệu nào, từ khi nào, recipient nào đã nhận.
3. **Bảo vệ bằng chứng tối thiểu**: đủ cho điều tra, tách khỏi log công khai.
4. **Xác minh nguồn và quyền**: tránh sửa/xóa khiến mất dấu hoặc xóa nhầm người.
5. **Thực thi correction/delete/unlink** theo kế hoạch có người chịu trách nhiệm.
6. **Thông báo người/bên liên quan** theo quy trình và điều kiện áp dụng.
7. **Xử lý bản sao**: event, log, file, cache, đối tác, backup/restore.
8. **Rà soát nguyên nhân gốc**: mapping, ownership, concurrency, schema, OCR, authorization.
9. **Kiểm thử phòng tái diễn**: replay, import, change schema, race conditions.
10. **Đóng incident có phạm vi xác minh rõ** và ghi follow-up cho mục chưa xử lý được.

### 32.1. Phân tách data quality và security incident

Một sai lệch chưa chắc là sự cố an ninh. Nhưng **gán nhầm hồ sơ người A sang B**, dữ liệu bị sửa bởi actor không có quyền hoặc sai lệch ảnh hưởng an toàn có thể cần xử lý theo cả quy trình security/privacy/safety. Chủ trách nhiệm phải đánh giá theo tác động, không chỉ theo tên lỗi trong hệ thống.

## 33. Sai lầm thường gặp

**Sai lầm 1 — “Sai thì DELETE ngay.”**  
Có thể mất chứng cứ, xóa nhầm dữ liệu người khác, hoặc làm hỏng tính toàn vẹn lịch sử.

**Sai lầm 2 — “Sửa DB chính là đủ.”**  
API cache, index, event, warehouse, file, log và đối tác có thể còn dữ liệu cũ.

**Sai lầm 3 — “Trùng tên nghĩa là trùng người.”**  
Merge sai có thể làm lộ và gắn nhầm nhiều dữ liệu hơn trước.

**Sai lầm 4 — “Không hiển thị nữa nghĩa là đã xóa.”**  
Hide/soft delete không loại khỏi storage hoặc mọi đường đọc.

**Sai lầm 5 — “Tombstone có rồi, replay an toàn.”**  
Consumer vẫn có thể áp stale event nếu không kiểm soát version, ordering và rebuild.

**Sai lầm 6 — “HTTP 200 từ đối tác chứng minh đã xóa.”**  
ACK không đồng nghĩa đã áp lệnh lên mọi kho/bản sao downstream.

**Sai lầm 7 — “Giữ toàn bộ raw values để audit.”**  
Audit bản thân có thể trở thành bản sao nhạy cảm mới, cần tối thiểu hóa.

**Sai lầm 8 — “Backup giữ dữ liệu cũ không ảnh hưởng.”**  
Restore có thể tái tạo giá trị sai nếu không reconcile trước khi phục vụ.

**Sai lầm 9 — “OCR đúng định dạng nghĩa là thông tin đúng.”**  
Kết quả có thể sai ký tự, sai trang hoặc gắn sai hồ sơ.

**Sai lầm 10 — “Một TTL chung giải quyết mọi bản sao.”**  
Nguồn, chứng từ, cache, log, export, provider và backup có mục đích khác nhau.

**Sai lầm 11 — “Version lớn nhất luôn đáng tin.”**  
Một event không có thẩm quyền vẫn có thể mang version lớn; phải xác minh nguồn.

**Sai lầm 12 — “Chỉ cần xóa dữ liệu thô, các dẫn xuất chắc vô hại.”**  
Feature, token, aggregate hoặc model artifact có thể vẫn phản ánh giá trị sai.

**Sai lầm 13 — “Càng nhiều xóa càng chứng tỏ chất lượng.”**  
Mục tiêu là dữ liệu **đúng, đủ, cần thiết và được dùng hợp lệ**, không xóa nhiều nhất.

## 34. Tình huống xuyên suốt: Sai contact và attachment trong hệ thống giao vận

Một nền tảng giao vận lưu:

~~~text
orders(
  order_ref,
  tenant_id,
  customer_ref,
  recipient_phone,
  delivery_address,
  status,
  updated_at,
  version
)

order_documents(
  document_ref,
  order_ref,
  subject_ref,
  object_storage_ref,
  extraction_ref,
  review_state
)
~~~

Một job đồng bộ CRM dùng **externalCustomerCode** không có namespace tenant để ghép hồ sơ. Hai khách hàng ở hai tenant có cùng mã ngoài. Kết quả:

- Đơn của khách A bị gán số điện thoại khách B.
- Một attachment giấy tờ của B xuất hiện trên hồ sơ A.
- Notification Service gửi trạng thái tới số B.
- Search index và shipping cache giữ phone sai.
- Một event cũ tiếp tục được replay sau khi đội hỗ trợ sửa phone.
- Warehouse đã xuất báo cáo theo vùng từ địa chỉ nhầm.
- File CSV đối soát và log lỗi chứa giá trị cũ.
- QA copy snapshot production trước khi lỗi được phát hiện.
- Backup chứa trạng thái cũ; một đối tác đã tải chứng từ.

### 34.1. Phân tích nguyên nhân và tác động

| Thành phần | Vấn đề | Ưu tiên |
| --- | --- | --- |
| CRM mapping | Khóa ngoài không phân biệt tenant | Sửa thuật toán ghép và dữ liệu tham chiếu |
| Order source | Phone sai chủ thể | Ngừng dùng, xác minh contact đúng, sửa đúng version |
| Document link | Attachment của B nhìn thấy từ A | Chặn disclosure, unlink và khôi phục quyền |
| Notification | Người B nhận nhầm thông báo | Dừng gửi sai, đánh giá các thông báo đã phát |
| Search/shipping cache | Tiếp tục phục vụ phone cũ | Invalidate/reindex và kiểm tra đường đọc |
| Event consumer | Replay dữ liệu sai | Versioning và tombstone/invalidation |
| Warehouse | Báo cáo có số liệu sai | Recompute hoặc ghi phiên bản đính chính |
| CSV/export | File đã được phát | Thông báo phạm vi phù hợp, xử lý file do hệ thống kiểm soát |
| Logs | Có raw phone | Ngừng logging, xử lý theo chính sách và yêu cầu điều tra |
| QA snapshot | Dữ liệu thật sang nonproduction | Kiểm kê, áp xử lý, thay bằng synthetic |
| Backup | Có snapshot trước correction | Reconcile khi restore, lifecycle backup |
| External partner | Đã nhận tài liệu | Thông báo xử lý và theo dõi ACK/APPLIED/VERIFIED |

### 34.2. Kế hoạch xử lý theo thứ tự an toàn

1. Xác minh vụ việc, actor và các tenant bị ảnh hưởng, không tự gửi dữ liệu nhạy cảm vào ticket chung.
2. Chặn hoặc hạn chế đường hiện đang hiển thị attachment của B ở hồ sơ A.
3. Dừng dùng phone nghi vấn để gửi notification cho tới khi xác minh xong.
4. Kiểm tra source-of-truth của số liên hệ và attachment, tránh xác minh chỉ bằng một mã CRM không duy nhất.
5. Sửa khóa mapping tenant + externalCustomerCode và bổ sung kiểm thử chống collision.
6. Unlink attachment B khỏi hồ sơ A, giữ asset đúng owner nếu hợp lệ.
7. Sửa contact source theo version; tạo outbox correction event không mang raw phone sai.
8. Xác minh các consumer không nhận stale version sau tombstone/correction.
9. Invalidate cache, reindex search và kiểm tra ứng dụng shipping.
10. Đánh giá export, file, email và provider; thông báo recipient liên quan trong phạm vi được phê duyệt.
11. Recompute hoặc annotation báo cáo warehouse bị sai, giữ version cần thiết có giới hạn.
12. Xử lý log, QA snapshot, object versions, backup/restore theo chính sách và nghĩa vụ đã xác minh.
13. Kiểm thử API/error/log/event/restore bằng dữ liệu giả có collision tương tự.
14. Ghi rõ target VERIFIED và target còn PENDING, không coi ACK là hoàn tất.

### 34.3. Bộ acceptance criteria

- Khách A không thể xem attachment hoặc dữ liệu contact của khách B qua bất kỳ API/UI nào đã kiểm tra.
- Tài liệu đúng của B vẫn tồn tại và thuộc đúng hồ sơ, không bị xóa nhầm.
- Dữ liệu hiện hành đã được sửa và version kiểm soát update cạnh tranh.
- Notification không tiếp tục gửi tới phone sai.
- Replay event cũ không khôi phục contact đã invalidated.
- Cache/search/warehouse được xử lý đúng phạm vi.
- File và recipient đã nhận dữ liệu sai có trạng thái xử lý thực tế và phương án còn mở.
- Log/audit không tạo thêm bản sao raw phone để chứng minh remediation.
- Backup restore không làm sống lại mapping sai trước khi mở hệ thống.
- Tenant collision không tái diễn trong test cùng mã external.
- Dữ liệu giả ở staging đủ tái hiện lỗi, không cần copy hồ sơ khách hàng.
- Kết luận của case ghi **đã xác minh ở đâu và chưa thể kiểm chứng ở đâu**.

### 34.4. Câu hỏi thực hành

1. Vì sao sửa số điện thoại mà chưa xử lý attachment vẫn là sự cố?
2. Tại sao trường **externalCustomerCode** không có tenant namespace gây sai?
3. Vì sao không xóa luôn ảnh giấy tờ của B?
4. Khi nào cần chặn sử dụng contact trước khi xác minh?
5. Tại sao một event cũ có thể làm contact sai tái xuất hiện?
6. Một HTTP 200 từ đối tác có đủ cho trạng thái VERIFIED không?
7. Data warehouse nên xử lý aggregate lịch sử sai như thế nào?
8. Vì sao log có raw phone cần vòng xử lý riêng?
9. Cách kiểm soát dữ liệu sau restore backup?
10. Điều kiện nào cho phép đóng case, và điểm nào phải ghi PENDING?

## 35. Checklist triển khai xử lý dữ liệu sai

Trước khi đánh dấu một case **đã xử lý**, kiểm tra:

- **Issue:** Loại sai lệch đã xác định, không đồng nhất missing/old/incorrect/mislinked.
- **Identity:** Actor, tenant, subject và asset được xác minh.
- **Evidence:** Có nguồn và version đủ tin cậy, dữ liệu chứng minh được giảm tối thiểu.
- **Impact:** Đã đánh giá tính toàn vẹn, bí mật, tính sẵn sàng và an toàn con người.
- **Immediate containment:** Có biện pháp hạn chế dùng/chia sẻ sai khi cần.
- **Decision:** Sửa, unlink, invalidate, delete hay giữ evidence được chọn rõ.
- **Authorization:** Người thực thi có quyền đối với action và đúng trường/tài sản.
- **History:** Chứng từ bất biến và phiên bản lịch sử được xử lý đúng.
- **Source update:** Có transaction/version precondition, kiểm tra row count/kết quả.
- **Outbox:** Có sự kiện correction/deletion đúng scope, không raw value thừa.
- **Ordering:** Consumer chặn stale/replayed events.
- **Idempotency:** Retry an toàn và không xóa nhầm dữ liệu mới.
- **Database:** Row/field, quan hệ, index và constraints nhất quán.
- **Cache/search:** Không còn phục vụ giá trị sai.
- **Analytics:** Dữ liệu dẫn xuất và báo cáo đã được xem xét.
- **Recipient:** Các bên đã nhận dữ liệu có trạng thái xử lý rõ.
- **Files:** Export/PDF/ảnh/thumbnails/OCR có plan riêng.
- **Logs:** Không chép lại giá trị sai vào error/audit/ticket.
- **Backup:** Có quy trình không tái phát dữ liệu sai khi restore.
- **Nonproduction:** Dữ liệu test/CI dùng synthetic hoặc ngoại lệ được duyệt.
- **Retention:** Những bản cần giữ có lý do, quyền và lịch riêng.
- **Verification:** Test thật ở runtime và target-level status; không chỉ job success.
- **Prevention:** Đã sửa nguyên nhân gốc, thêm test regression.
- **Transparency:** Báo cáo nêu chính xác phạm vi hoàn tất và giới hạn chưa thể xác minh.

## 36. Tổng kết

**Xóa dữ liệu sai** không phải một lệnh DELETE đơn lẻ. Đó là quá trình **xác minh sai lệch, ngăn tiếp tục sử dụng thông tin không đúng, lựa chọn sửa/xóa/unlink/hạn chế phù hợp, giữ bằng chứng tối thiểu khi cần và khắc phục xuyên các bản sao**.

Chuỗi thực hành là **phát hiện → xác minh chủ thể, nguồn và mục đích → đánh giá tác động → hạn chế sử dụng khi cần → chọn hành động theo từng loại dữ liệu → áp dụng tại source có version và quyền → thông báo bằng outbox/tombstone → reconcile cache/index/event/warehouse/file/partner → kiểm tra log, backup, test và retention → xác minh, ngăn tái diễn**.

Một hệ thống đạt yêu cầu khi **dữ liệu sai không còn được đối xử như thông tin hiện hành trong các tác vụ được phép, dữ liệu đúng của người khác không bị xóa nhầm, chứng cứ cần thiết được bảo vệ theo phạm vi, và kết quả xử lý ở từng bản sao được báo cáo trung thực, có thể kiểm chứng**.

