# Giữ mô hình và yêu cầu nhất quán khi có thay đổi

Yêu cầu nghiệp vụ, mô hình dữ liệu, mô hình hành vi và bộ test luôn liên hệ với nhau. Khi một quy tắc thay đổi, chỉ sửa câu mô tả trong tài liệu yêu cầu là chưa đủ. Giới hạn dữ liệu, điều kiện chuyển trạng thái, bảng quyết định, dữ liệu kiểm thử, kết quả kỳ vọng và các liên kết truy vết có thể cùng bị ảnh hưởng. Nếu một phần không được cập nhật, nhóm sẽ có nhiều phiên bản sự thật: tài liệu nói một điều, hệ thống làm một điều và test xác nhận một điều khác.

Giữ tính nhất quán (*consistency*) là duy trì mối liên hệ chính xác giữa các hiện vật trong suốt vòng đời sản phẩm. Mỗi thay đổi cần được đánh giá theo phạm vi ảnh hưởng, cập nhật có kiểm soát và xác minh bằng bằng chứng. Bài học này trình bày cách quản lý mối liên hệ đó để test case tiếp tục phản ánh đúng yêu cầu hiện hành.

## 1. Những hiện vật cần nhất quán

Một yêu cầu thường được thể hiện ở nhiều nơi. Các hiện vật chính gồm:

| Hiện vật | Nội dung cần phản ánh | Ví dụ |
|---|---|---|
| Yêu cầu và tiêu chí chấp nhận | Quy tắc nghiệp vụ được phê duyệt | Số khách trong một đặt chỗ tối đa là 12 |
| Mô hình miền dữ liệu | Kiểu, miền giá trị, đơn vị và ràng buộc | `party_size` là số nguyên từ 1 đến 12 |
| Mô hình hành vi | Trạng thái, sự kiện, điều kiện và hành động | Đặt chỗ chỉ được xác nhận khi còn chỗ |
| Bảng quyết định | Tổ hợp điều kiện và kết quả | Khách hợp lệ, còn chỗ và thanh toán thành công |
| Test condition / test case | Điều cần kiểm tra, dữ liệu và kết quả kỳ vọng | Giá trị 12 được chấp nhận; 13 bị từ chối |
| Mã nguồn và cấu hình | Hành vi được triển khai | Validation giới hạn số khách |
| Bằng chứng thực thi | Kết quả của một lần chạy cụ thể | Log, phản hồi API, báo cáo test và defect |

Các hiện vật này không nhất thiết nằm trong cùng một công cụ. Chúng có thể được quản lý trong tài liệu yêu cầu, kho mô hình, hệ thống quản lý test, mã nguồn và hệ thống theo dõi lỗi. Điều quan trọng là định danh và liên kết giữa chúng đủ ổn định để truy ra nguồn gốc của một quy tắc.

### Mô hình là cách diễn giải có cấu trúc của yêu cầu

Yêu cầu thường được viết bằng ngôn ngữ tự nhiên. Mô hình dữ liệu chuyển các câu mô tả thành kiểu, miền giá trị và quan hệ. Mô hình trạng thái chuyển quy trình thành trạng thái, sự kiện và chuyển đổi. Bảng quyết định làm rõ kết quả khi nhiều điều kiện kết hợp.

Ví dụ, yêu cầu “một đặt chỗ có từ 1 đến 12 khách” được diễn giải thành:

\[
1 \le party\_size \le 12
\]

Từ mô hình này, có thể suy ra các lớp dữ liệu, giá trị biên và test case. Nếu yêu cầu đổi thành “từ 1 đến 16 khách”, mô hình miền dữ liệu, test biên, dữ liệu mẫu, thông báo validation và mọi quy tắc khác phụ thuộc giới hạn 12 đều cần được xem xét.

Mô hình không tự tạo ra chính sách nghiệp vụ. Khi câu yêu cầu còn mơ hồ, người thiết kế cần ghi nhận điểm chưa rõ và xác nhận với chủ sở hữu yêu cầu trước khi coi một cách diễn giải là chuẩn.

## 2. Thiết lập đường truy vết hai chiều

Truy vết hai chiều giúp trả lời hai câu hỏi:

- Từ một yêu cầu, những mô hình, test case, thành phần triển khai và bằng chứng nào chịu ảnh hưởng?
- Từ một test case hoặc một mô hình, yêu cầu nào giải thích vì sao hiện vật đó tồn tại?

Một chuỗi truy vết thường có dạng:

```text
Requirement ID
    ↓
Business rule / acceptance criterion
    ↓
Model element / constraint / transition
    ↓
Test condition and test case ID
    ↓
Test run, build, result and evidence
    ↓
Defect or change record (if any)
```

Mỗi loại hiện vật nên có định danh ổn định. Ví dụ:

| ID | Ý nghĩa |
|---|---|
| REQ-BOOK-04 | Yêu cầu giới hạn số khách trong đặt chỗ |
| DM-BOOK-02 | Ràng buộc miền của `party_size` |
| STATE-BOOK-05 | Chuyển đặt chỗ từ Pending sang Confirmed |
| TC-BOOK-DOM-012 | Test giá trị biên của số khách |
| RUN-2026-1208-03 | Lần chạy bộ test trên một build cụ thể |
| BUG-BOOK-91 | Lỗi phát hiện khi validation không áp dụng giới hạn mới |

Định danh trong ví dụ chỉ để minh họa. Dự án cần chọn quy ước riêng và giữ tính duy nhất trong phạm vi quản lý.

Một bảng truy vết có thể có các cột:

| Requirement ID | Model element | Test case ID | Implementation reference | Latest run / evidence |
|---|---|---|---|---|
| REQ-BOOK-04 | DM-BOOK-02 | TC-BOOK-DOM-012 | Booking validation | RUN-2026-1208-03 |
| REQ-BOOK-07 | STATE-BOOK-05 | TC-BOOK-STATE-006 | Booking workflow | RUN-2026-1208-03 |

Không nên chỉ đánh dấu một yêu cầu là “đã có test”. Liên kết cần chỉ ra test case nào kiểm tra phần nào của yêu cầu. Một test tích hợp có thể phục vụ nhiều yêu cầu, nhưng phải giải thích kết quả quan sát nào chứng minh từng yêu cầu.

Truy vết cũng cần thể hiện khoảng trống. Một yêu cầu chưa có test, một test chưa liên kết với yêu cầu hoặc một mô hình chưa được xác nhận đều là thông tin hữu ích để đánh giá rủi ro. Đừng tạo liên kết hình thức chỉ để bảng không còn ô trống.

## 3. Quản lý phiên bản và trạng thái phê duyệt

Khi yêu cầu thay đổi, cần biết phiên bản nào là cơ sở cho mô hình và test đang dùng. Một cách quản lý đơn giản là ghi nhận phiên bản hoặc mã thay đổi cùng với trạng thái của từng hiện vật.

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Draft | Đang soạn hoặc phân tích | Chưa dùng làm chuẩn kiểm thử chính thức |
| In review | Chờ rà soát | Thu thập nhận xét và điểm chưa rõ |
| Approved | Đã được người có thẩm quyền phê duyệt | Có thể làm cơ sở cho triển khai và thiết kế test |
| Superseded | Đã được phiên bản mới thay thế | Giữ để tra cứu lịch sử, không dùng cho test mới nếu không có lý do |
| Retired | Không còn áp dụng | Đánh dấu rõ phạm vi và thời điểm ngừng sử dụng |

Không nên xóa lịch sử của quy tắc cũ ngay khi có quy tắc mới. Lịch sử giúp giải thích vì sao một test case được thay đổi và xác định phiên bản sản phẩm nào từng tuân theo quy tắc nào.

Mỗi lần thay đổi có thể ghi nhận:

- Mã yêu cầu hoặc change request.
- Người đề xuất, người phê duyệt và ngày hiệu lực.
- Nội dung trước và sau thay đổi.
- Lý do và mục tiêu nghiệp vụ.
- Các mô hình, thành phần, test case và dữ liệu bị ảnh hưởng.
- Quyết định tương thích, chuyển đổi dữ liệu và phạm vi kiểm thử hồi quy.

Với hệ thống có nhiều phiên bản đang được hỗ trợ, cần chỉ rõ thay đổi áp dụng từ phiên bản nào. Một test case có thể có kết quả khác nhau theo phiên bản sản phẩm; khi đó phải gắn test run với build và bộ yêu cầu tương ứng.

## 4. Phân loại thay đổi trước khi đánh giá tác động

Không phải mọi thay đổi đều có phạm vi ảnh hưởng giống nhau. Phân loại thay đổi giúp xác định hiện vật cần rà soát.

| Loại thay đổi | Ví dụ | Hiện vật thường bị ảnh hưởng |
|---|---|---|
| Thay đổi miền dữ liệu | Tăng số khách tối đa từ 12 lên 16 | Mô hình miền, validation, lớp tương đương, test biên, dữ liệu mẫu |
| Thay đổi định dạng | Chấp nhận thêm mã có dấu gạch nối | Hợp đồng API, mô hình chuỗi, test định dạng, thông báo lỗi |
| Thay đổi quan hệ | Cho phép email và số điện thoại cùng tồn tại | Ràng buộc liên trường, bảng quyết định, test tổ hợp |
| Thay đổi quy tắc tính toán | Đổi cách làm tròn phí | Công thức, đơn vị, độ chính xác, kết quả kỳ vọng và test hồi quy |
| Thay đổi trạng thái | Bổ sung trạng thái `ON_HOLD` | Mô hình trạng thái, sự kiện, chuyển đổi, quyền thao tác và test workflow |
| Thay đổi ưu tiên quy tắc | Đổi thứ tự thông báo lỗi | Bảng quyết định, thứ tự validation và test kết quả lỗi |
| Thay đổi tích hợp | Dịch vụ ngoài thêm mã phản hồi | Adapter, mô hình lỗi, xử lý retry và test hợp đồng |
| Thay đổi phi chức năng | Rút thời gian phản hồi mục tiêu | Tiêu chí hiệu năng, ngưỡng đo, dữ liệu tải và báo cáo |

Một thay đổi có thể thuộc nhiều loại. Ví dụ thêm trạng thái mới có thể đồng thời ảnh hưởng đến dữ liệu lưu trữ, quyền truy cập, báo cáo, tích hợp và luồng thông báo.

## 5. Phân tích tác động theo phụ thuộc

Phân tích tác động (*impact analysis*) xác định những phần có thể bị ảnh hưởng trực tiếp hoặc gián tiếp bởi một thay đổi. Bắt đầu từ định danh yêu cầu được sửa, sau đó lần theo các liên kết đi ra và đi vào.

### Quy trình phân tích tác động

1. Xác định chính xác yêu cầu, quy tắc hoặc phần tử mô hình thay đổi.
2. So sánh nội dung trước và sau, chỉ ra điều kiện nào được thêm, bỏ hoặc sửa.
3. Lần theo các phần tử mô hình phụ thuộc vào điều kiện đó.
4. Tìm test condition, test case và dữ liệu kiểm thử liên quan.
5. Xác định thành phần triển khai, API, cấu hình, báo cáo và tích hợp có sử dụng quy tắc.
6. Đánh giá rủi ro mới, rủi ro tăng/giảm và phạm vi hồi quy cần chạy.
7. Ghi quyết định cập nhật, người phụ trách và bằng chứng xác minh.

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A[Change request được đề xuất] --> B[So sánh yêu cầu trước và sau]
    B --> C[Xác định phần tử mô hình bị ảnh hưởng]
    C --> D[Truy vết test case và dữ liệu]
    C --> E[Truy vết mã nguồn, API và tích hợp]
    D --> F[Đánh giá rủi ro và khoảng trống]
    E --> F
    F --> G{Thay đổi được phê duyệt?}
    G -- Chưa --> H[Làm rõ hoặc điều chỉnh đề xuất]
    H --> B
    G -- Rồi --> I[Cập nhật yêu cầu, mô hình và test]
    I --> J[Review và thực thi kiểm thử]
    J --> K[Đối chiếu kết quả, lưu bằng chứng]
    K --> L[Phát hành baseline mới]
```

Phân tích tác động không chỉ tìm kiếm theo tên trường hoặc từ khóa. Cần theo cả quan hệ logic. Nếu `party_size` là đầu vào của quy tắc phân bổ phòng, tính phí và kiểm tra sức chứa, thay đổi miền của trường có thể ảnh hưởng đến cả ba quy tắc dù tên trường không xuất hiện trong test case của chúng.

### Ma trận tác động

Ma trận giúp người rà soát nhìn thấy mối liên hệ giữa thay đổi và hiện vật. Ví dụ tăng giới hạn số khách tối đa từ 12 lên 16:

| Hiện vật | Trạng thái cần xử lý | Lý do |
|---|---|---|
| REQ-BOOK-04 | Cập nhật | Sửa giới hạn được phê duyệt |
| DM-BOOK-02 | Cập nhật | Miền dữ liệu thay đổi thành 1–16 |
| API schema | Kiểm tra và cập nhật nếu có `maximum: 12` | Hợp đồng có thể chặn dữ liệu trước tầng nghiệp vụ |
| UI validation | Cập nhật nếu có giới hạn phía máy khách | Tránh giao diện từ chối dữ liệu hợp lệ |
| TC-BOOK-DOM-012 | Cập nhật | Test biên cũ không còn phản ánh ranh giới mới |
| Test sức chứa | Đánh giá | Quy tắc phân bổ có thể dùng giới hạn số khách |
| Dữ liệu mẫu / fixture | Cập nhật | Có thể đang giả định tối đa 12 khách |
| Báo cáo và tích hợp | Đánh giá | Có thể có cột, giới hạn hoặc định dạng phụ thuộc |

Có thể dùng trạng thái như *Update*, *Review*, *No impact* hoặc *Blocked*. Nếu đánh dấu *No impact*, nên ghi lý do để người khác hiểu vì sao hiện vật đã được xem xét và được kết luận không cần sửa.

## 6. Cập nhật mô hình dữ liệu và mô hình hành vi đồng bộ

Một thay đổi thường chạm nhiều loại mô hình. Cần cập nhật chúng theo cùng một quy tắc đã được phê duyệt.

### Miền dữ liệu và ràng buộc

Khi giới hạn thay đổi, cập nhật cả miền, cách biểu diễn và thông báo liên quan. Ví dụ, tăng `party_size` tối đa từ 12 lên 16 có thể yêu cầu:

- Mô hình miền: `1 ≤ party_size ≤ 16`.
- Schema API: cập nhật giới hạn `maximum` nếu được khai báo.
- Giao diện: cập nhật bộ chọn số lượng và validation phía máy khách.
- Dữ liệu mẫu: thêm trường hợp 16 và 17.
- Test biên: kiểm tra 15, 16 và 17.
- Quan hệ: xem lại `child_count ≤ party_size` và các quy tắc sức chứa.

Không nên thay mọi số 12 trong tài liệu một cách máy móc. Một số số 12 có thể là quy tắc khác, chẳng hạn giới hạn giờ, tháng hoặc số phần tử ở một miền độc lập. Hãy dựa trên định danh quy tắc và liên kết truy vết để quyết định.

### Bảng quyết định

Khi một điều kiện mới xuất hiện hoặc thay đổi, cần rà soát các tổ hợp và hành động. Ví dụ, nếu đặt chỗ nhóm lớn từ 13 khách trở lên cần xác nhận thủ công, bảng quyết định cần có điều kiện `party_size ≥ 13` và hành động tương ứng. Test cần bao phủ các giá trị sát điểm phân nhánh, ví dụ 12, 13 và 14, đồng thời giữ các điều kiện khác phù hợp.

### Mô hình trạng thái

Khi thêm trạng thái, không chỉ thêm tên trạng thái vào enum. Cần xác định:

- Sự kiện nào đưa thực thể vào trạng thái mới?
- Những trạng thái nào được phép chuyển sang trạng thái mới?
- Từ trạng thái mới có thể đi đến đâu?
- Những hành động nào bị cấm khi thực thể ở trạng thái đó?
- Vai trò nào được phép kích hoạt chuyển đổi?
- Tác động phụ nào xảy ra: gửi thông báo, giữ tài nguyên, ghi nhận thanh toán hoặc cập nhật hệ thống ngoài?
- Điều gì xảy ra nếu sự kiện lặp, đến sai thứ tự hoặc thất bại giữa chừng?

Ví dụ thêm `ON_HOLD` vào vòng đời đặt chỗ cần rà soát các đường chuyển từ Pending, Confirmed và Cancelled, cùng các thao tác xác nhận, hủy hoặc giải phóng chỗ. Một trạng thái mới nhưng không có quy tắc thoát có thể tạo ra bản ghi bị kẹt.

### Công thức và quy tắc thời gian

Nếu thay đổi công thức, hãy cập nhật nguồn định nghĩa duy nhất, độ chính xác, đơn vị và thứ tự làm tròn. Nếu thay đổi thời hạn, xác định rõ ngày lịch hay thời lượng, múi giờ và cách xử lý đúng tại mốc hết hạn. Những khác biệt nhỏ ở toán tử `<` và `≤` có thể thay đổi kết quả tại ranh giới.

## 7. Cập nhật test case mà vẫn giữ được giá trị lịch sử

Khi mô hình thay đổi, test case có thể rơi vào một trong bốn nhóm:

| Nhóm | Cách xử lý |
|---|---|
| Vẫn đúng | Giữ nguyên và cập nhật liên kết phiên bản nếu cần |
| Cần điều chỉnh | Sửa dữ liệu, tiền điều kiện, bước hoặc kết quả kỳ vọng |
| Không còn phù hợp | Đánh dấu ngừng dùng và ghi lý do |
| Cần bổ sung | Tạo test mới cho quy tắc hoặc rủi ro mới |

Không nên âm thầm xóa test cũ khi nó từng là bằng chứng cho phiên bản đã phát hành. Giữ lịch sử lần chạy và trạng thái test giúp điều tra lỗi hồi quy hoặc sự cố ở phiên bản cũ. Test đã ngừng dùng cần được đánh dấu rõ để tránh vô tình chạy và báo cáo nó như test hiện hành.

### Ví dụ cập nhật test biên

Trước thay đổi:

| Giá trị `party_size` | Kết quả |
|---:|---|
| 11 | Chấp nhận |
| 12 | Chấp nhận |
| 13 | Từ chối |

Sau khi giới hạn tối đa được phê duyệt là 16:

| Giá trị `party_size` | Kết quả |
|---:|---|
| 15 | Chấp nhận |
| 16 | Chấp nhận |
| 17 | Từ chối |

Các test 11 và 12 vẫn có thể hữu ích để xác nhận dữ liệu cũ còn hợp lệ, nhưng không còn đủ để chứng minh ranh giới mới. Test 13 cũng đổi kết quả từ từ chối sang chấp nhận. Vì vậy, cần sửa test cũ theo phiên bản hoặc tạo test mới và đánh dấu rõ phạm vi áp dụng.

### Cập nhật tiền điều kiện và dữ liệu dùng chung

Test có thể phụ thuộc fixture, tài khoản, dữ liệu seed hoặc mock. Nếu mô hình thay đổi, các dữ liệu dùng chung này có thể khiến nhiều test thất bại dù bản thân test case chưa được sửa. Cần tìm những nguồn dữ liệu được tái sử dụng, cập nhật chúng có kiểm soát và kiểm tra tác động đến các test liên quan.

Không nên dùng một fixture mới để làm cho test xanh nếu fixture đó làm mất một điều kiện quan trọng. Ví dụ, tăng số khách mặc định lên 16 có thể khiến test về sức chứa nhỏ không còn kiểm tra đúng trường hợp 12 khách. Dữ liệu nền cần được đặt rõ theo mục tiêu của từng test.

## 8. Chọn phạm vi kiểm thử hồi quy theo tác động và rủi ro

Sau khi cập nhật mô hình và test, cần xác định phạm vi kiểm thử hồi quy (*regression testing*). Không phải lúc nào cũng cần chạy toàn bộ bộ test, nhưng quyết định thu hẹp phải dựa trên bằng chứng về phụ thuộc và rủi ro.

Có thể chia phạm vi thành:

- **Kiểm thử xác nhận thay đổi:** kiểm tra trực tiếp quy tắc mới hoặc đã sửa.
- **Hồi quy gần:** kiểm tra các chức năng dùng chung trường, mô hình hoặc thành phần vừa thay đổi.
- **Hồi quy tích hợp:** kiểm tra hợp đồng và luồng qua các dịch vụ liên quan.
- **Hồi quy rộng:** kiểm tra các luồng đầu cuối có rủi ro cao hoặc phụ thuộc phức tạp.

Khi quyết định test nào cần chạy, hãy xét:

1. Mức độ ảnh hưởng nếu quy tắc sai.
2. Số lượng thành phần và luồng phụ thuộc.
3. Độ phức tạp của thay đổi và khả năng gây lỗi ngoài dự kiến.
4. Lịch sử lỗi của khu vực đó.
5. Mức độ tin cậy của test tự động và bằng chứng hiện có.
6. Khả năng tương thích dữ liệu và phiên bản.

Một ma trận lựa chọn test có thể như sau:

| Mức rủi ro / liên quan | Trực tiếp liên quan | Có phụ thuộc | Không thấy phụ thuộc |
|---|---|---|---|
| Cao | Chạy xác nhận và hồi quy | Chạy hồi quy tích hợp | Đánh giá bổ sung trước khi loại trừ |
| Trung bình | Chạy xác nhận | Chọn test đại diện theo luồng | Có thể loại khỏi phạm vi với lý do |
| Thấp | Chạy kiểm tra phù hợp | Cân nhắc theo chi phí và lịch sử | Có thể không chạy trong vòng này |

Ma trận chỉ hỗ trợ quyết định, không thay thế phân tích kỹ thuật. Một thành phần không có liên kết truy vết có thể vẫn bị ảnh hưởng qua cấu hình, dữ liệu dùng chung hoặc hành vi không được tài liệu hóa. Khi độ tin cậy của bản đồ phụ thuộc thấp, cần mở rộng phạm vi kiểm tra.

## 9. Quản lý thay đổi cấu trúc và dữ liệu đang tồn tại

Thay đổi mô hình dữ liệu có thể ảnh hưởng đến bản ghi đã lưu, không chỉ dữ liệu mới. Khi thêm trường bắt buộc, đổi enum, thay đổi đơn vị hoặc thu hẹp miền, cần xác định cách xử lý dữ liệu cũ.

Ví dụ thêm trường `contact_method` bắt buộc cho đặt chỗ hiện có:

- Bản ghi cũ chưa có trường sẽ được gán giá trị mặc định nào?
- Giá trị mặc định có phản ánh đúng dữ liệu thực tế không?
- Có cần chuyển đổi dữ liệu trước khi bật validation mới không?
- API cũ có tiếp tục gửi payload thiếu trường không?
- Báo cáo và dịch vụ tích hợp có đọc trường mới không?
- Nếu chuyển đổi thất bại giữa chừng, có thể chạy lại an toàn không?

Với thay đổi schema hoặc migration, thiết kế test nên bao gồm dữ liệu trước và sau chuyển đổi, số bản ghi được cập nhật, khả năng giữ nguyên dữ liệu, tính nhất quán của quan hệ và cách khôi phục khi lỗi. Không nên giả định migration thành công chỉ vì schema mới được tạo.

### Tương thích ngược và tương thích xuôi

Tương thích ngược (*backward compatibility*) xem phiên bản mới có tiếp tục hỗ trợ các client hoặc dữ liệu từ phiên bản cũ hay không. Tương thích xuôi (*forward compatibility*) xem thành phần cũ xử lý ra sao khi gặp dữ liệu hoặc thông điệp từ phiên bản mới.

Ví dụ, nếu dịch vụ mới trả về enum `ON_HOLD`, client cũ có thể không nhận diện giá trị này. Cần xác định client phải bỏ qua giá trị chưa biết, hiển thị trạng thái chung hay từ chối phản hồi. Với API, cần xem xét việc thêm trường, đổi kiểu, xóa trường, đổi ý nghĩa trường và thay đổi mã lỗi.

Các test hợp đồng nên kiểm tra payload của phiên bản cũ và mới, trường không biết, trường bị thiếu và cách xử lý enum chưa được nhận diện nếu chính sách yêu cầu hỗ trợ.

## 10. Review tính nhất quán trước khi chốt thay đổi

Một vòng review nên kiểm tra các nhóm câu hỏi sau:

| Nhóm | Câu hỏi rà soát |
|---|---|
| Yêu cầu | Nội dung mới có rõ, có tiêu chí chấp nhận và người phê duyệt không? |
| Mô hình dữ liệu | Kiểu, miền, đơn vị, giá trị mặc định và quan hệ đã đồng bộ chưa? |
| Mô hình hành vi | Trạng thái, sự kiện, chuyển đổi và tác động phụ đã đầy đủ chưa? |
| Bảng quyết định | Các tổ hợp điều kiện mới hoặc thay đổi đã được phản ánh chưa? |
| Test case | Dữ liệu, tiền điều kiện và kết quả kỳ vọng có khớp mô hình mới không? |
| Truy vết | Liên kết hai chiều có còn đúng; có yêu cầu hoặc test mồ côi không? |
| Triển khai | API, giao diện, cấu hình, migration và tích hợp đã được xem xét chưa? |
| Hồi quy | Phạm vi test được chọn có giải thích bằng phụ thuộc và rủi ro không? |
| Lịch sử | Phiên bản cũ, quyết định và lần chạy trước có thể tra cứu không? |

Sau review, cần lưu phiên bản mô hình và bộ test đã được duyệt cùng mã thay đổi. Nếu có phần chưa thể cập nhật vì phụ thuộc hoặc quyết định chưa rõ, hãy ghi thành blocker hoặc rủi ro tồn tại, kèm tác động và người chịu trách nhiệm.

## 11. Ví dụ xuyên suốt: thay đổi quy tắc đặt chỗ

Giả sử yêu cầu ban đầu quy định một đặt chỗ có từ 1 đến 12 khách. Phiên bản mới cho phép tối đa 16 khách và yêu cầu đặt chỗ từ 13 khách trở lên phải được nhân viên xác nhận thủ công.

### Nội dung thay đổi

| Thành phần | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Miền `party_size` | 1–12 | 1–16 |
| Quy tắc xác nhận | Tự động nếu các điều kiện khác đạt | Từ 1–12 có thể tự động; từ 13–16 cần xác nhận thủ công |
| Trạng thái sau khi gửi | Pending hoặc Confirmed theo kết quả xử lý | PendingReview cho nhóm 13–16; luồng cũ tiếp tục cho nhóm 1–12 |
| Vai trò xác nhận | Không áp dụng trong luồng thông thường | Nhân viên có quyền xác nhận nhóm lớn |

Tên `PendingReview` và các trạng thái trong bảng là ví dụ. Nếu sản phẩm dùng tên hoặc mô hình trạng thái khác, phải dùng đúng định nghĩa đã được phê duyệt.

### Các phần cần cập nhật

1. Yêu cầu: thêm tiêu chí chấp nhận cho nhóm 13–16 và vai trò xác nhận.
2. Mô hình dữ liệu: đổi miền `party_size` thành 1–16.
3. Mô hình hành vi: bổ sung trạng thái chờ xác nhận và các chuyển đổi hợp lệ.
4. Bảng quyết định: thêm điều kiện nhóm khách lớn và hành động chờ duyệt.
5. Test dữ liệu: bổ sung giá trị 15, 16 và 17.
6. Test workflow: xác minh nhóm 13–16 không được tự động xác nhận; nhân viên có quyền có thể xác nhận; người không có quyền bị từ chối.
7. Test hồi quy: chạy các luồng đặt chỗ thông thường 1–12, kiểm tra sức chứa, thông báo và tích hợp.
8. Truy vết: liên kết các test mới với yêu cầu và phần tử mô hình tương ứng.

### Bộ test đại diện

| Test ID | Dữ liệu / hành động | Kết quả mong đợi |
|---|---|---|
| CHG-BOOK-01 | Tạo đặt chỗ với 12 khách và điều kiện khác hợp lệ | Đi theo luồng xác nhận thông thường |
| CHG-BOOK-02 | Tạo đặt chỗ với 13 khách | Chấp nhận dữ liệu và chuyển sang chờ xác nhận thủ công |
| CHG-BOOK-03 | Tạo đặt chỗ với 16 khách | Chấp nhận dữ liệu và chuyển sang chờ xác nhận thủ công |
| CHG-BOOK-04 | Tạo đặt chỗ với 17 khách | Từ chối do vượt miền dữ liệu |
| CHG-BOOK-05 | Nhân viên không có quyền xác nhận đặt chỗ nhóm lớn | Từ chối thao tác; trạng thái không đổi |
| CHG-BOOK-06 | Nhân viên có quyền xác nhận đặt chỗ nhóm lớn | Chuyển sang trạng thái đã xác nhận theo quy tắc |
| CHG-BOOK-07 | Gửi lại yêu cầu xác nhận đã xử lý | Không tạo xác nhận hoặc tác động phụ trùng lặp |

Kết quả của CHG-BOOK-02 và CHG-BOOK-03 cần xác minh cả trạng thái, quyền thao tác tiếp theo và tác động phụ như giữ chỗ hoặc gửi thông báo. Nếu hệ thống không giữ chỗ trước khi nhân viên xác nhận, kết quả kỳ vọng phải phản ánh đúng chính sách đó.

Ví dụ cho thấy một thay đổi giới hạn dữ liệu có thể làm thay đổi cả quy trình và quyền. Chỉ cập nhật miền số mà không cập nhật mô hình trạng thái sẽ khiến hệ thống chấp nhận đầu vào mới nhưng không biết phải xử lý tiếp như thế nào.

## 12. Những sai sót thường gặp khi duy trì mô hình

- **Sửa yêu cầu nhưng quên mô hình:** tài liệu mô tả giới hạn mới, schema hoặc validation vẫn dùng giới hạn cũ.
- **Sửa mô hình nhưng quên test:** test biên cũ tiếp tục khẳng định hành vi đã lỗi thời.
- **Chỉ tìm theo từ khóa:** bỏ sót phụ thuộc logic ở công thức, workflow hoặc dữ liệu dùng chung.
- **Không giữ phiên bản:** không xác định được test run đang xác minh yêu cầu nào.
- **Xóa lịch sử test:** mất bằng chứng cho phiên bản đã phát hành và khó điều tra hồi quy.
- **Không kiểm tra dữ liệu cũ:** schema mới hoạt động với bản ghi mới nhưng làm hỏng dữ liệu hiện có.
- **Không đánh giá client tích hợp:** dịch vụ mới phát ra trường hoặc enum mà client cũ không xử lý được.
- **Chọn hồi quy theo cảm tính:** phạm vi kiểm tra không gắn với phụ thuộc hoặc rủi ro đã phân tích.
- **Đánh dấu không ảnh hưởng mà không có lý do:** người review không thể đánh giá liệu phần đó đã được xem xét hay chưa.

## 13. Quy trình thực hành cho mỗi lần thay đổi

Hãy dùng trình tự sau để giữ các hiện vật đồng bộ:

1. Ghi nhận change request và xác định yêu cầu nguồn cần thay đổi.
2. So sánh trước/sau, xác định lý do, ngày hiệu lực và người phê duyệt.
3. Lần theo truy vết để liệt kê mô hình, code, cấu hình, dữ liệu và test liên quan.
4. Phân loại tác động trực tiếp, gián tiếp và rủi ro mới.
5. Cập nhật mô hình dữ liệu, mô hình hành vi, bảng quyết định và tiêu chí chấp nhận theo cùng phiên bản.
6. Cập nhật hoặc bổ sung test case, fixture, dữ liệu và kết quả kỳ vọng.
7. Rà soát migration, tương thích API và các client/tích hợp bị ảnh hưởng.
8. Review tính nhất quán hai chiều và giải thích các phần được kết luận không ảnh hưởng.
9. Chạy test xác nhận thay đổi cùng phạm vi hồi quy dựa trên rủi ro.
10. Lưu kết quả, bằng chứng, phiên bản build và baseline yêu cầu/mô hình/test mới.

Một thay đổi chỉ có thể được đánh giá đầy đủ khi nhóm biết quy tắc nào đã đổi, những hiện vật nào phản ánh quy tắc mới và bằng chứng nào xác nhận hành vi tương ứng. Duy trì truy vết và phiên bản giúp thiết kế test theo kịp sản phẩm, giảm sai lệch giữa tài liệu với triển khai và giữ cho mỗi kết quả kiểm thử có thể giải thích được.
