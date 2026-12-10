# Cơ sở kiểm thử, mô hình hành vi và kết quả mong đợi liên hệ thế nào

Thiết kế kiểm thử là quá trình biến điều cần kiểm chứng thành những tình huống có thể thực hiện và đánh giá được. Một test case tốt phải trả lời được ba câu hỏi: **dựa vào đâu để kiểm thử, hệ thống có thể hành xử như thế nào, và kết quả nào được xem là đúng**. Ba câu hỏi này lần lượt gắn với cơ sở kiểm thử, mô hình hành vi và kết quả mong đợi.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Các kỹ thuật phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro giúp chọn những trường hợp có khả năng phát hiện lỗi cao, thay vì chỉ tạo thật nhiều dữ liệu kiểm thử.

## 1. Ba thành phần tạo nên một thiết kế kiểm thử

### Cơ sở kiểm thử: điều gì cần được kiểm chứng?

Cơ sở kiểm thử (*test basis*) là tập hợp thông tin dùng để xác định phạm vi và tiêu chí kiểm thử. Nó có thể gồm:

- Yêu cầu chức năng và phi chức năng.
- Tiêu chí chấp nhận, quy tắc nghiệp vụ và chính sách vận hành.
- Luồng nghiệp vụ, sơ đồ quy trình, mô tả API và hợp đồng dữ liệu.
- Thiết kế giao diện, mô hình dữ liệu, quy định phân quyền.
- Những lỗi đã xảy ra, phản hồi người dùng và ràng buộc của hệ thống tích hợp.

Ví dụ, yêu cầu “người học có thể đăng ký khóa học còn chỗ” chưa đủ cụ thể để tạo test case. Cần làm rõ “người học hợp lệ” là ai, khóa học ở trạng thái nào thì được đăng ký, thời gian mở đăng ký được tính ra sao, thế nào là còn chỗ và hệ thống phản hồi gì khi đăng ký thành công.

Một cơ sở kiểm thử hữu ích phải có thể kiểm chứng. Câu “hệ thống phản hồi nhanh” cần được chuyển thành một tiêu chí đo được, chẳng hạn “95% yêu cầu tìm kiếm hoàn tất trong không quá 2 giây ở tải xác định”. Nếu yêu cầu còn mơ hồ hoặc mâu thuẫn, người thiết kế kiểm thử cần ghi nhận câu hỏi, giả định và người có thẩm quyền xác nhận. Không nên tự biến suy đoán thành quy tắc nghiệp vụ.

### Mô hình hành vi: hệ thống có thể hành xử như thế nào?

Mô hình hành vi (*behavior model*) biểu diễn có cấu trúc các điều kiện, quyết định, trạng thái hoặc trình tự mà hệ thống phải tuân theo. Mô hình giúp nhìn thấy các nhánh và tổ hợp tình huống mà một đoạn mô tả bằng văn bản có thể che khuất.

Tùy bài toán, mô hình có thể là:

- **Mô hình điều kiện và quyết định:** điều kiện nào dẫn đến hành động nào; thường biểu diễn bằng bảng quyết định.
- **Mô hình dữ liệu đầu vào:** các nhóm giá trị hợp lệ, không hợp lệ và các điểm chuyển tiếp; thường dùng phân lớp tương đương và phân tích giá trị biên.
- **Mô hình trạng thái:** những trạng thái có thể có, sự kiện kích hoạt và chuyển đổi được phép giữa chúng.
- **Mô hình luồng hoặc trình tự:** thứ tự thao tác, lời gọi dịch vụ và phản hồi giữa các thành phần.

Mô hình không thay thế yêu cầu. Nó là cách diễn giải yêu cầu để làm rõ phạm vi và suy ra trường hợp kiểm thử. Nếu mô hình không thể giải thích một quy tắc trong cơ sở kiểm thử, có thể yêu cầu đang thiếu chi tiết hoặc mô hình đang sai.

### Kết quả mong đợi: điều gì chứng minh hành vi là đúng?

Kết quả mong đợi (*expected result*) mô tả điều phải quan sát được khi thực hiện test case với tiền điều kiện, dữ liệu và thao tác đã xác định. Đây là tiêu chí để so sánh kết quả thực tế (*actual result*) và kết luận đạt hay không đạt.

Kết quả mong đợi có thể bao gồm nhiều mặt, không chỉ thông báo trên màn hình:

- Giá trị trả về, nội dung hiển thị, mã trạng thái hoặc thông báo lỗi.
- Bản ghi được tạo, cập nhật hoặc không được thay đổi.
- Trạng thái nghiệp vụ sau thao tác.
- Tác động đến số lượng, số dư, hạn mức hoặc tài nguyên được giữ chỗ.
- Sự kiện, thông báo hoặc lời gọi tích hợp cần được phát ra.
- Điều kiện bảo mật và quyền truy cập phải được duy trì.

“Đăng ký thành công” là kỳ vọng quá chung. “Hệ thống tạo một bản ghi đăng ký ở trạng thái `PENDING_PAYMENT`, giữ một chỗ trong 15 phút và trả về mã đăng ký” là kỳ vọng có thể kiểm tra, nếu đó đúng là quy tắc đã được xác nhận.

## 2. Mối liên hệ giữa yêu cầu, mô hình và test case

Ba thành phần liên kết với nhau theo một chuỗi có thể truy vết:

1. **Cơ sở kiểm thử** cung cấp yêu cầu, quy tắc và tiêu chí chấp nhận.
2. **Mô hình hành vi** chuyển các thông tin đó thành điều kiện, lớp dữ liệu, nhánh quyết định, trạng thái và chuyển đổi.
3. **Test condition** xác định một khía cạnh cần kiểm chứng, ví dụ “từ chối đăng ký khi khóa học đã đóng”.
4. **Test case** cụ thể hóa điều kiện bằng tiền điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi.
5. **Kết quả thực tế và bằng chứng** cho biết hệ thống có đáp ứng kỳ vọng hay không.
6. **Liên kết truy vết** nối kết quả trở lại yêu cầu hoặc quy tắc gốc để biết phạm vi nào đã được kiểm tra.

Mối liên hệ này có tính hai chiều. Từ yêu cầu, nhóm kiểm thử suy ra test case; từ một test case, người đọc phải lần ngược được nó đang kiểm chứng yêu cầu nào. Nếu một yêu cầu quan trọng không có test case liên quan, có thể còn thiếu bao phủ. Nếu một test case không có cơ sở rõ ràng, cần xem lại vì sao trường hợp đó tồn tại và kỳ vọng của nó dựa trên đâu.

```mermaid
flowchart TD
    A["Cơ sở kiểm thử<br/>Yêu cầu, quy tắc, tiêu chí"] --> B["Mô hình hành vi<br/>Điều kiện, lớp, trạng thái, luồng"]
    B --> C["Test condition và test case<br/>Dữ liệu, bước thực hiện"]
    C --> D["Kết quả mong đợi<br/>Oracle và tiêu chí đạt"]
    D --> E["Thực thi và bằng chứng<br/>Kết quả thực tế"]
    E --> F["Truy vết và phản hồi<br/>Bao phủ, lỗi, điểm chưa rõ"]
    F -.-> A
```

Không phải mọi dự án đều cần một sơ đồ riêng cho từng yêu cầu. Điều quan trọng là nhóm có thể giải thích được nguồn gốc của test case, cách chọn dữ liệu và lý do kết luận đạt hoặc không đạt.

## 3. Dùng mô hình để chọn trường hợp kiểm thử

### Phân lớp tương đương

Phân lớp tương đương (*equivalence partitioning*) chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý tương tự. Thay vì thử mọi giá trị, người kiểm thử chọn một hoặc vài đại diện từ mỗi lớp có ý nghĩa.

Ví dụ, trường `số lượng học viên` phải là số nguyên từ 1 đến 30:

| Lớp | Miền giá trị | Kỳ vọng |
|---|---:|---|
| Hợp lệ | 1 đến 30 | Chấp nhận |
| Không hợp lệ thấp | Nhỏ hơn 1 | Từ chối |
| Không hợp lệ cao | Lớn hơn 30 | Từ chối |
| Sai kiểu | Văn bản, số thập phân, giá trị không phải số | Từ chối hoặc báo lỗi xác thực theo hợp đồng |

Một đại diện như `12` có thể đại diện cho lớp hợp lệ; `0` đại diện cho lớp thấp; `31` đại diện cho lớp cao. Cách chọn này giảm số lượng test case nhưng vẫn kiểm tra được các cách xử lý khác nhau.

Việc chia lớp phải dựa trên quy tắc thực tế. Nếu hệ thống xử lý số âm khác với số 0, hai miền đó cần được tách thành các lớp riêng. Nếu định dạng đầu vào có nhiều dạng hợp lệ, chẳng hạn số nguyên và chuỗi số được chấp nhận ở API, cần ghi nhận điều đó thay vì gộp tùy tiện.

### Phân tích giá trị biên

Lỗi thường xuất hiện ở điểm chuyển giữa hai lớp, do điều kiện so sánh sai (`<` thay vì `<=`), làm tròn, cắt chuỗi hoặc sai lệch đơn vị. Phân tích giá trị biên (*boundary value analysis*) tập trung kiểm tra ngay tại biên và các giá trị sát biên.

Với miền hợp lệ từ 1 đến 30, các giá trị đáng chú ý là `0`, `1`, `2`, `29`, `30`, `31`. Nếu quy tắc là “từ 1 đến 30, bao gồm cả hai đầu”, thì `1` và `30` phải được chấp nhận; `0` và `31` phải bị từ chối.

Biên không chỉ áp dụng cho số. Nó có thể là độ dài chuỗi, ngày bắt đầu và kết thúc, dung lượng tệp, số lần thử, hạn mức hoặc thời điểm hết hiệu lực. Khi kiểm thử thời gian, cần xác định múi giờ, độ chính xác và quy tắc bao gồm hay không bao gồm thời điểm biên. Ví dụ, khoảng đăng ký `[thời_điểm_bắt_đầu, thời_điểm_kết_thúc)` bao gồm thời điểm bắt đầu và loại trừ thời điểm kết thúc.

Phân lớp tương đương cho biết cần chọn đại diện từ nhóm nào; phân tích giá trị biên chỉ ra những điểm cần kiểm tra kỹ trong và giữa các nhóm. Hai kỹ thuật thường được dùng cùng nhau.

### Bảng quyết định

Bảng quyết định (*decision table*) phù hợp khi kết quả phụ thuộc vào nhiều điều kiện kết hợp. Mỗi cột quy tắc mô tả một tổ hợp điều kiện và hành động tương ứng. Bảng giúp phát hiện trường hợp bị bỏ sót hoặc hai quy tắc cho kết quả mâu thuẫn.

Giả sử chính sách đăng ký khóa học quy định việc tạo đăng ký chỉ được phép khi tài khoản đang hoạt động, khóa học đang mở đăng ký, còn chỗ, người học đã hoàn thành điều kiện tiên quyết và chưa có đăng ký đang hoạt động cho khóa học đó:

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 | R5 | R6 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Tài khoản hoạt động | Có | Không | Có | Có | Có | Có |
| Khóa học đang mở đăng ký | Có | – | Không | Có | Có | Có |
| Còn chỗ | Có | – | – | Không | Có | Có |
| Đã đạt điều kiện tiên quyết | Có | – | – | – | Không | Có |
| Đã có đăng ký đang hoạt động | Không | – | – | – | – | Có |
| **Hành động** | Tạo đăng ký | Từ chối | Từ chối | Từ chối | Từ chối | Từ chối |

Dấu `–` nghĩa là điều kiện đó không ảnh hưởng đến kết quả của quy tắc đang xét. Bảng trên thể hiện các tình huống đại diện, trong đó mỗi quy tắc từ chối làm nổi bật một điều kiện không đạt. Nếu nghiệp vụ yêu cầu thông báo lỗi khác nhau khi nhiều điều kiện cùng không đạt, thứ tự ưu tiên thông báo phải được quy định và bổ sung thành các quy tắc riêng. Không nên tự giả định thứ tự đó.

Khi số điều kiện tăng, số tổ hợp có thể tăng rất nhanh. Người thiết kế có thể dùng bảng quyết định rút gọn khi một số tổ hợp không thể xảy ra hoặc không tạo ra hành vi khác biệt, nhưng cần ghi rõ cơ sở rút gọn. Với quyết định quan trọng, nên kiểm tra tính đầy đủ của các tổ hợp và xác nhận với chủ sở hữu nghiệp vụ.

### Kiểm thử chuyển trạng thái

Kiểm thử chuyển trạng thái (*state transition testing*) dùng khi hành vi phụ thuộc vào trạng thái hiện tại và sự kiện xảy ra. Mô hình cần chỉ rõ:

- Các trạng thái hợp lệ.
- Sự kiện hoặc điều kiện kích hoạt.
- Trạng thái kế tiếp được phép.
- Hành động hoặc tác động đi kèm chuyển đổi.
- Chuyển đổi không hợp lệ và cách hệ thống xử lý.

Ví dụ, vòng đời đăng ký khóa học có thể được mô tả như sau:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Đăng ký hợp lệ / giữ chỗ
    PENDING_PAYMENT --> CONFIRMED: Thanh toán thành công
    PENDING_PAYMENT --> CANCELLED: Thanh toán thất bại hoặc hết hạn
    CONFIRMED --> COMPLETED: Hoàn thành khóa học
    CANCELLED --> [*]
    COMPLETED --> [*]
```

Từ mô hình này có thể suy ra các trường hợp: thanh toán thành công khi đăng ký đang chờ; thanh toán thất bại; hết hạn giữ chỗ; gửi lại sự kiện thanh toán thành công sau khi đã hủy; hoặc cố chuyển từ `CANCELLED` sang `COMPLETED`. Các chuyển đổi cuối cùng cần bị từ chối hoặc xử lý theo quy tắc đã xác nhận.

Kiểm thử chuyển trạng thái không chỉ kiểm tra trạng thái cuối. Cần kiểm tra cả sự kiện, điều kiện trước chuyển đổi, dữ liệu được cập nhật và tác động phụ. Ví dụ, khi đăng ký hết hạn, trạng thái chuyển sang `CANCELLED` và chỗ đã giữ phải được giải phóng đúng một lần. Nếu chỉ kiểm tra nhãn trạng thái trên giao diện, lỗi giữ chỗ có thể bị bỏ sót.

## 4. Xác định kết quả mong đợi có thể quan sát

Kết quả mong đợi phải đủ cụ thể để hai người kiểm thử độc lập có thể đưa ra cùng một kết luận khi quan sát cùng một kết quả thực tế. Một kỳ vọng tốt thường xác định rõ đối tượng, giá trị, trạng thái, thời điểm và phạm vi tác động.

Ví dụ về cách viết:

| Kỳ vọng mơ hồ | Kỳ vọng có thể kiểm chứng |
|---|---|
| Đăng ký thành công | Tạo đúng một đăng ký cho người học và khóa học, trạng thái `PENDING_PAYMENT`, trả về mã đăng ký hợp lệ. |
| Hết chỗ thì báo lỗi | Khi số chỗ còn lại bằng 0, API trả về lỗi theo hợp đồng; không tạo đăng ký và không thay đổi số chỗ. |
| Hủy đăng ký | Trạng thái chuyển sang `CANCELLED`; chỗ đã giữ được giải phóng đúng một lần; thao tác lặp lại không làm tăng số chỗ thêm lần nữa. |

Để xác định kỳ vọng, hãy kiểm tra các lớp quan sát sau:

1. **Đầu ra trực tiếp:** phản hồi API, nội dung giao diện, mã lỗi, thông báo.
2. **Dữ liệu lưu trữ:** bản ghi, trường dữ liệu, quan hệ và tính duy nhất.
3. **Trạng thái nghiệp vụ:** trạng thái trước và sau thao tác, chuyển đổi có hợp lệ không.
4. **Tác động phụ:** số chỗ, số dư, hạn mức, thông báo hoặc sự kiện tích hợp.
5. **Tính an toàn khi lỗi:** dữ liệu có bị thay đổi một phần không, thao tác thử lại có gây trùng lặp không.

Kết quả mong đợi cần có một nguồn xác thực, thường gọi là *test oracle*. Oracle có thể là tiêu chí chấp nhận, quy tắc nghiệp vụ được phê duyệt, hợp đồng API, phép tính độc lập, dữ liệu chuẩn hoặc một hệ thống tham chiếu đáng tin cậy. Không nên lấy chính kết quả hiện tại của hệ thống làm chuẩn nếu mục tiêu là kiểm tra hệ thống đó có đúng hay không.

Trong một số bài toán, không thể biết trước mọi đầu ra cụ thể. Khi đó có thể dùng thuộc tính cần đúng (*metamorphic relation*), bất biến dữ liệu hoặc đối chiếu với một triển khai tham chiếu. Dù dùng cách nào, tiêu chí đánh giá vẫn phải được mô tả trước khi kết luận.

## 5. Ví dụ kết nối từ yêu cầu đến test case

Xét chức năng đăng ký khóa học. Giả sử nhóm nghiệp vụ xác nhận các quy tắc sau:

- Người học phải có tài khoản đang hoạt động.
- Khóa học phải được mở đăng ký; thời gian hợp lệ là từ thời điểm bắt đầu đến trước thời điểm kết thúc.
- Khóa học phải còn ít nhất một chỗ.
- Người học phải hoàn thành điều kiện tiên quyết.
- Người học không được có một đăng ký đang chờ thanh toán hoặc đã xác nhận cho cùng khóa học.
- Khi đủ điều kiện, hệ thống tạo đăng ký `PENDING_PAYMENT` và giữ một chỗ trong 15 phút. Thanh toán thành công chuyển đăng ký sang `CONFIRMED`; thanh toán thất bại hoặc hết thời gian giữ chỗ chuyển sang `CANCELLED` và giải phóng chỗ.

Đây là cơ sở kiểm thử của ví dụ. Trong dự án thật, từng quy tắc phải liên kết tới yêu cầu hoặc quyết định nghiệp vụ đã được phê duyệt.

### Từ quy tắc đến test condition

| Mã | Test condition | Kỹ thuật phù hợp |
|---|---|---|
| TCND-01 | Tài khoản ở các trạng thái khác nhau | Phân lớp tương đương |
| TCND-02 | Thời điểm đăng ký ở đầu, trong và cuối khoảng thời gian | Phân lớp tương đương và giá trị biên |
| TCND-03 | Số chỗ còn lại là 1, 0 hoặc lớn hơn 1 | Giá trị biên |
| TCND-04 | Các tổ hợp điều kiện đủ và không đủ | Bảng quyết định |
| TCND-05 | Người học đã có đăng ký đang hoạt động | Phân lớp tương đương và bảng quyết định |
| TCND-06 | Thanh toán thành công, thất bại hoặc hết hạn | Chuyển trạng thái |
| TCND-07 | Sự kiện thanh toán hoặc yêu cầu đăng ký được gửi lặp | Chuyển trạng thái, tính nhất quán và kiểm thử rủi ro |

### Một số test case minh họa

| ID | Tiền điều kiện và dữ liệu | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| TD-001 | Tài khoản hoạt động; khóa học mở; còn 2 chỗ; đã đạt tiên quyết; chưa có đăng ký; thời điểm hiện tại nằm trong khoảng đăng ký | Gửi yêu cầu đăng ký | Tạo đúng một đăng ký `PENDING_PAYMENT`; trả về mã đăng ký; số chỗ được giữ giảm còn 1; thời hạn giữ chỗ là 15 phút. |
| TD-002 | Chỉ có điều kiện tài khoản không đạt; các điều kiện khác hợp lệ | Gửi yêu cầu đăng ký | Từ chối theo quy tắc tài khoản; không tạo đăng ký và không giữ chỗ. |
| TD-003 | Thời điểm hiện tại đúng bằng thời điểm bắt đầu; các điều kiện khác hợp lệ | Gửi yêu cầu đăng ký | Chấp nhận vì thời điểm bắt đầu được bao gồm trong khoảng hợp lệ. |
| TD-004 | Thời điểm hiện tại đúng bằng thời điểm kết thúc; các điều kiện khác hợp lệ | Gửi yêu cầu đăng ký | Từ chối vì thời điểm kết thúc không thuộc khoảng hợp lệ; không tạo đăng ký và không giữ chỗ. |
| TD-005 | Chỉ còn đúng 1 chỗ; người học đáp ứng mọi điều kiện | Gửi yêu cầu đăng ký | Chấp nhận và giữ chỗ cuối cùng; số chỗ còn lại bằng 0, không âm. |
| TD-006 | Số chỗ còn lại bằng 0; người học đáp ứng các điều kiện khác | Gửi yêu cầu đăng ký | Từ chối; không tạo đăng ký và số chỗ vẫn bằng 0. |
| TD-007 | Đăng ký đang ở `PENDING_PAYMENT` và còn trong thời gian giữ chỗ | Gửi sự kiện thanh toán thành công hợp lệ | Chuyển sang `CONFIRMED`; không tạo đăng ký thứ hai; chỗ tiếp tục được tính là đã sử dụng. |
| TD-008 | Đăng ký `PENDING_PAYMENT` đã hết thời gian giữ chỗ | Chạy xử lý hết hạn | Chuyển sang `CANCELLED`; giải phóng đúng một chỗ; chạy xử lý lặp lại không giải phóng thêm chỗ. |
| TD-009 | Người học đã có đăng ký `PENDING_PAYMENT` hoặc `CONFIRMED` cho cùng khóa học; các điều kiện khác hợp lệ | Gửi yêu cầu đăng ký lần nữa | Từ chối đăng ký trùng; giữ nguyên đăng ký hiện có và số chỗ; không tạo bản ghi thứ hai. |
| TD-010 | Chỉ còn 1 chỗ; hai người học khác nhau đều đáp ứng các điều kiện và gửi yêu cầu gần như đồng thời | Gửi hai yêu cầu đăng ký đồng thời | Chỉ một yêu cầu được chấp nhận; yêu cầu còn lại bị từ chối do hết chỗ; số chỗ không âm và chỉ có một chỗ được giữ. |

Các test case trên là ví dụ về cấu trúc và cách liên kết. Mã lỗi cụ thể, cách tính số chỗ, thời điểm bắt đầu tính 15 phút và xử lý sự kiện đến muộn phải được xác nhận trong hợp đồng thực tế trước khi dùng làm tiêu chí nghiệm thu.

### Lập bảng truy vết

Bảng truy vết liên kết yêu cầu, mô hình, test condition, test case và bằng chứng. Một dạng tối giản:

| Yêu cầu / quy tắc | Thành phần mô hình | Test condition / test case | Bằng chứng cần lưu |
|---|---|---|---|
| Tài khoản phải hoạt động | Điều kiện quyết định | TCND-01, TD-002 | Phản hồi từ chối, không có bản ghi đăng ký |
| Khoảng đăng ký là `[bắt đầu, kết thúc)` | Biên thời gian | TCND-02, TD-003, TD-004 | Thời điểm gửi, phản hồi, trạng thái dữ liệu |
| Không đăng ký khi hết chỗ | Biên số chỗ và điều kiện quyết định | TCND-03, TD-005, TD-006 | Số chỗ trước/sau, bản ghi đăng ký |
| Không có đăng ký đang hoạt động trùng khóa học | Điều kiện quyết định và lớp dữ liệu | TCND-05, TD-009 | Đăng ký hiện có, phản hồi, số lượng bản ghi |
| Thanh toán quyết định trạng thái đăng ký | Mô hình trạng thái | TCND-06, TD-007, TD-008 | Lịch sử trạng thái, số chỗ, sự kiện xử lý |
| Không vượt quá số chỗ khi có yêu cầu đồng thời | Biên số chỗ và rủi ro xử lý đồng thời | TCND-03, TCND-07, TD-010 | Kết quả hai yêu cầu, số chỗ, số đăng ký được tạo |

Truy vết giúp trả lời ba câu hỏi: yêu cầu nào chưa được kiểm tra, test case nào không còn phù hợp sau khi yêu cầu đổi, và bằng chứng nào hỗ trợ kết luận về một yêu cầu. Khi yêu cầu thay đổi, nhóm có thể lần theo các liên kết để xác định test case cần cập nhật hoặc chạy lại.

## 6. Ưu tiên kiểm thử theo rủi ro

Không phải mọi test case đều có mức quan trọng như nhau. Kiểm thử theo rủi ro (*risk-based testing*) ưu tiên những tình huống mà lỗi có khả năng gây hậu quả lớn hoặc dễ xảy ra. Một cách đánh giá thực dụng là xem xét:

- **Mức độ tác động:** lỗi ảnh hưởng đến tiền, dữ liệu, quyền truy cập, tiến độ học tập hay uy tín ở mức nào?
- **Khả năng xảy ra:** logic phức tạp, thường xuyên thay đổi, nhiều tích hợp hoặc từng có lỗi tương tự không?
- **Khả năng phát hiện:** lỗi có dễ bị người dùng hoặc hệ thống giám sát nhận ra không, hay có thể âm thầm làm sai dữ liệu?

Nhóm có thể chấm điểm từng yếu tố theo thang đã thống nhất và dùng kết quả để xếp thứ tự. Không có một công thức điểm duy nhất phù hợp mọi dự án; điều quan trọng là tiêu chí được áp dụng nhất quán và lý do ưu tiên được ghi lại.

Trong ví dụ đăng ký khóa học, các tình huống như hai người cùng lấy chỗ cuối, giữ chỗ không được giải phóng sau khi hết hạn, hoặc sự kiện thanh toán lặp có thể gây sai lệch dữ liệu và ảnh hưởng nhiều người. Chúng thường cần ưu tiên cao hơn kiểm tra một thông báo ít quan trọng. Tuy nhiên, kiểm thử rủi ro không có nghĩa bỏ qua yêu cầu ít rủi ro; nó giúp quyết định thứ tự, độ sâu và nguồn lực khi thời gian có hạn.

Rủi ro cũng định hướng mức bao phủ. Với chức năng nhạy cảm, có thể cần kiểm tra mọi chuyển đổi trạng thái hợp lệ và không hợp lệ, tổ hợp điều kiện quan trọng, thử lại, xử lý đồng thời và phục hồi sau lỗi. Với chức năng đơn giản, phân lớp tương đương và một số giá trị biên có thể đủ để đạt mức tin cậy mong muốn.

## 7. Quy trình thực hành thiết kế test case

Một quy trình có thể áp dụng cho từng yêu cầu hoặc nhóm quy tắc:

1. **Đọc và làm rõ cơ sở kiểm thử.** Tách yêu cầu, quy tắc, ngoại lệ, tiêu chí chấp nhận và ràng buộc. Ghi nhận điểm mơ hồ thay vì tự suy diễn.
2. **Xác định test condition.** Chia yêu cầu thành các khía cạnh có thể kiểm chứng, bao gồm trường hợp thành công, từ chối, lỗi và tác động phụ.
3. **Chọn mô hình phù hợp.** Dùng phân lớp cho miền dữ liệu, giá trị biên cho điểm chuyển tiếp, bảng quyết định cho tổ hợp điều kiện, mô hình trạng thái cho vòng đời và luồng cho trình tự tương tác.
4. **Suy ra dữ liệu và tình huống.** Chọn đại diện của từng lớp, các giá trị sát biên, các quy tắc quyết định và các chuyển đổi cần kiểm tra. Xem xét cả dữ liệu hợp lệ, không hợp lệ và dữ liệu kết hợp.
5. **Viết kết quả mong đợi.** Mô tả đầu ra, trạng thái, dữ liệu lưu trữ và tác động phụ. Bảo đảm mỗi kỳ vọng có oracle hoặc nguồn xác thực.
6. **Đánh giá rủi ro và ưu tiên.** Ưu tiên các trường hợp có tác động lớn, khả năng xảy ra cao hoặc khó phát hiện.
7. **Thiết lập truy vết và rà soát.** Liên kết test case với yêu cầu và mô hình; kiểm tra thiếu bao phủ, trường hợp trùng lặp và giả định chưa được xác nhận.
8. **Cập nhật khi yêu cầu thay đổi.** Xác định phần mô hình, dữ liệu, test case và kết quả mong đợi bị ảnh hưởng; chạy lại kiểm thử liên quan.

### Mẫu thông tin tối thiểu của một test case

| Trường | Nội dung cần ghi |
|---|---|
| ID và tên | Mã duy nhất, mô tả ngắn tình huống |
| Liên kết nguồn | Yêu cầu, quy tắc, tiêu chí chấp nhận hoặc mô hình liên quan |
| Mục tiêu | Hành vi hoặc rủi ro cần kiểm chứng |
| Tiền điều kiện | Trạng thái hệ thống, tài khoản, dữ liệu và quyền cần có trước khi chạy |
| Dữ liệu đầu vào | Giá trị cụ thể, lớp tương đương, giá trị biên hoặc tổ hợp điều kiện |
| Các bước thực hiện | Thao tác theo thứ tự, đủ để tái hiện |
| Kết quả mong đợi | Đầu ra, trạng thái, dữ liệu và tác động phụ có thể quan sát |
| Mức ưu tiên | Mức rủi ro và lý do |
| Bằng chứng | Log, phản hồi, ảnh chụp, truy vấn dữ liệu hoặc mã giao dịch cần lưu |

Một test case nên có phạm vi rõ và có thể tái hiện. Nếu một test case kiểm tra quá nhiều hành vi độc lập, khi thất bại sẽ khó xác định nguyên nhân. Nếu test case chỉ lặp lại cùng một dữ liệu mà không kiểm tra thêm điều kiện hoặc rủi ro, nó có thể làm tăng chi phí mà không tăng độ bao phủ có ý nghĩa.

## 8. Những sai sót thường gặp

- **Viết test case trực tiếp từ câu chữ mà không phân tích quy tắc.** Dễ bỏ sót tổ hợp điều kiện, ngoại lệ và trạng thái.
- **Chỉ kiểm tra đường đi thành công.** Các nhánh từ chối, lỗi tích hợp, thử lại và chuyển trạng thái không hợp lệ thường chứa nhiều rủi ro.
- **Chọn dữ liệu tùy ý.** Một giá trị ở giữa miền không thay thế được kiểm tra tại biên hoặc đại diện của lớp khác.
- **Kỳ vọng chung chung.** “Hiển thị đúng” hoặc “xử lý thành công” không chỉ rõ điều gì cần quan sát.
- **Kiểm tra giao diện mà bỏ qua dữ liệu và tác động phụ.** Màn hình có thể hiển thị đúng trong khi bản ghi, số dư hoặc trạng thái đã sai.
- **Mô hình hóa dựa trên giả định chưa xác nhận.** Bảng quyết định hoặc sơ đồ trạng thái có thể trông đầy đủ nhưng vẫn sai nghiệp vụ.
- **Không duy trì truy vết.** Khi yêu cầu thay đổi, nhóm không biết test case nào cần sửa hoặc chạy lại.
- **Đếm số test case như thước đo chất lượng duy nhất.** Bao phủ có ý nghĩa phụ thuộc vào yêu cầu, nhánh, biên, trạng thái và rủi ro đã được kiểm tra.

## 9. Tự kiểm tra chất lượng thiết kế

Trước khi chuyển test case sang bước chuẩn bị và thực thi, hãy tự hỏi:

- Mỗi test case có nguồn yêu cầu hoặc quy tắc rõ ràng không?
- Các điều kiện, lớp dữ liệu, biên và trạng thái quan trọng đã được mô hình hóa chưa?
- Có trường hợp thành công, từ chối, lỗi và chuyển đổi không hợp lệ phù hợp với phạm vi không?
- Dữ liệu đầu vào có đại diện cho đúng lớp hoặc điểm biên cần kiểm tra không?
- Kết quả mong đợi có thể quan sát và đối chiếu với một nguồn xác thực không?
- Các tác động phụ như bản ghi, số lượng, trạng thái và sự kiện có được kiểm tra không?
- Mức ưu tiên có phản ánh tác động và khả năng xảy ra của lỗi không?
- Có thể lần từ test case về yêu cầu và từ yêu cầu đến bằng chứng kiểm thử không?

Khi các câu trả lời đã rõ, thiết kế kiểm thử có thể được xem xét và bàn giao để chuẩn bị dữ liệu, môi trường và thực thi. Trong suốt vòng đời sản phẩm, yêu cầu, mô hình, test case và kết quả mong đợi cần được cập nhật đồng bộ để kết luận kiểm thử luôn dựa trên quy tắc hiện hành.
