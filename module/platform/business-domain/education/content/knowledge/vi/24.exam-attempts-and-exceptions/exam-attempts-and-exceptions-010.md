# Thi được tổ chức lại và hiệu lực của lần thi cũ

> **Trọng tâm bài học:** Phân tích quyết định tổ chức lại thi từ phạm vi người học, thành phần đánh giá đến kết quả được phép dùng và các quyền học vụ cần rà soát. **Nguyên tắc cốt lõi:** Giữ nguyên bằng chứng lần thi cũ, chỉ thay đổi hiệu lực theo quyết định có thẩm quyền và phiên bản chính sách của cơ sở; không coi thêm lịch thi là xóa điểm cũ hoặc tự động tạo một lần đăng ký mới.

## Mục tiêu học tập

- Phân biệt lần thi, buổi thi, lần đăng ký và hiệu lực kết quả trong một quyết định tổ chức lại.
- Lập phạm vi tác động theo người học, thành phần đánh giá, chương trình của khóa và phiên bản chính sách.
- Mô hình hóa chuỗi thay thế không mất lịch sử, không chọn hai kết quả đồng thời và không tăng nhầm bộ đếm quyền dự thi.
- Tính lại kết quả học phần theo thành phần hợp lệ, đồng thời xử lý trường hợp điểm thay thế thấp hơn hoặc chưa có điểm được phê duyệt.
- Kiểm chứng ảnh hưởng đến tiên quyết, trùng lịch, suất lớp, phúc khảo, học lại, công nhận tín chỉ và xét tốt nghiệp bằng tiêu chí nghiệm thu cụ thể.

## 1. Vấn đề nghiệp vụ cần làm rõ

Một buổi thi đã diễn ra, điểm đã được nhập, thậm chí đã dùng để xét điều kiện học tiếp. Sau đó cơ sở đào tạo quyết định tổ chức lại vì sự cố đề thi, sai quy trình, lỗi hệ thống hoặc điều kiện tổ chức không bảo đảm. Câu hỏi không chỉ là “xếp buổi thi mới vào ngày nào”, mà là:

- Bằng chứng của lần thi cũ còn được giữ không?
- Điểm cũ còn được dùng để tính kết quả học phần không, và từ thời điểm nào?
- Những người nào, thành phần đánh giá nào bị ảnh hưởng?
- Thi lại theo quyết định này có tiêu hao quyền dự thi, phát sinh phí hoặc tạo lần đăng ký học phần mới không?
- Quyết định học vụ nào đã dựa trên điểm cũ phải được xem xét lại?

Trong phân tích quản lý đào tạo, **lưu giữ lịch sử** và **công nhận hiệu lực học vụ** là hai việc khác nhau. Một lần thi có thể phải được lưu đầy đủ nhưng không còn được dùng để tính điểm. Ngược lại, thông báo “sẽ tổ chức lại” chưa chắc đã tự làm mất hiệu lực điểm cũ nếu quyết định chưa xác định điều đó.

> Mọi chính sách, tên cơ sở, ngưỡng điểm và mã trong bài là dữ liệu giả định để luyện phân tích. Không suy chúng thành quy định chung của các trường hoặc quy định pháp luật. Khi triển khai phải xác nhận cơ sở đào tạo, hệ đào tạo, khóa, chương trình áp dụng, phiên bản chính sách và thẩm quyền ban hành quyết định.

## 2. Tách đúng các đối tượng trước khi xử lý

| Đối tượng | Ý nghĩa | Ví dụ xuyên suốt |
|---|---|---|
| Học phần | Đơn vị trong chương trình, có tín chỉ và yêu cầu đánh giá | `HP-CSDL`, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một lớp được mở để tổ chức giảng dạy học phần | `LHP-CSDL-01` |
| Kỳ học | Khoảng thời gian học vụ chứa lớp học phần | `HK1-2026` |
| Lần đăng ký | Quan hệ một người học đăng ký một lớp học phần trong một đợt học | `DK-A-01` của An |
| Đợt/buổi thi | Sự kiện tổ chức thi, có thời gian, phòng, hình thức và danh sách thí sinh | `BT-01`, sau đó `BT-02` |
| Lần thi | Hồ sơ dự thi của một người học đối với một thành phần đánh giá, gắn với lần đăng ký phù hợp | `LT-A-01`, `LT-A-02` |
| Kết quả đánh giá | Điểm, tình trạng chấm và hiệu lực được sử dụng | Điểm cuối kỳ của `LT-A-01` |
| Quyết định tổ chức lại | Văn bản hoặc hồ sơ quyết định xác lập phạm vi, hiệu lực và cách thay thế | `QD-TCL-017` |

`BT-01` có thể có hàng trăm người dự thi, nhưng không phải một “lần thi chung” của tất cả người học. Việc thay thế cần truy đến từng hồ sơ lần thi và đúng thành phần đánh giá.

Một lần đăng ký có thể có nhiều hồ sơ lần thi do thi bù, thi lại hoặc tổ chức lại. Số hồ sơ lần thi không đồng nghĩa với số lần được tính vào giới hạn dự thi. Tương tự, tổ chức lại bài cuối kỳ không tự tạo lần đăng ký học phần mới, không chuyển người học sang lớp khác và không xóa điểm quá trình đã hợp lệ.

### Những tình huống dễ bị gộp sai

| Tình huống | Điều gì thay đổi? | Không được tự suy |
|---|---|---|
| Đổi lịch trước khi thi diễn ra | Lịch của sự kiện chưa thực hiện | Có một kết quả thi cũ cần vô hiệu |
| Thi bù cho người có lý do được chấp thuận | Cơ hội dự thi riêng của người đủ điều kiện | Mọi kết quả của buổi thi ban đầu đều mất hiệu lực |
| Thi lại do chưa đạt | Cơ hội đánh giá tiếp theo theo chính sách | Lần thi trước bị hủy vì sai tổ chức |
| Học lại học phần | Thường có lần đăng ký mới, có thể ở kỳ/lớp khác | Chỉ cần tạo một lịch thi mới trong lần đăng ký cũ |
| Phúc khảo | Kiểm tra lại việc chấm một kết quả đã có | Đương nhiên phát sinh một lần dự thi mới |
| Tổ chức lại do quyết định chuyên biệt | Khắc phục một sự kiện thi hoặc một phần đánh giá không bảo đảm | Tất cả người học đều được giữ điểm cao hơn |

Tên gọi hiển thị “thi lại” không đủ để xác định nghiệp vụ. Cần lưu lý do và loại xử lý riêng, chẳng hạn `REORGANIZED_EXAM`, thay vì suy từ tên đợt thi.

## 3. Xây dựng căn cứ chính sách có phiên bản

Trước khi viết quy tắc, lập hồ sơ phạm vi áp dụng. Không chỉ lưu một trường `examPolicy = current`, vì “hiện hành” có thể thay đổi sau ngày thi.

Một hồ sơ tối thiểu cần tham chiếu:

- Cơ sở đào tạo và đơn vị được phân quyền xử lý.
- Hệ đào tạo, khóa tuyển sinh, ngành/chương trình áp dụng cho người học.
- Phiên bản chương trình, phương án chuyển tiếp nếu đã đổi chương trình.
- Phiên bản chính sách đánh giá, chính sách phúc khảo và chính sách tổ chức lại.
- Ngày hiệu lực và căn cứ chọn phiên bản cho lần thi cũ, quyết định mới và buổi thi thay thế.
- Quyết định cụ thể, người phê duyệt, phạm vi người học và thành phần đánh giá.

**Phân biệt hai mốc:** quy tắc dùng khi chấm lần thi cũ và quy tắc có thẩm quyền điều chỉnh hiệu lực của nó. Quyết định ban hành sau có thể thay đổi hiệu lực kết quả trước đó trong phạm vi được phép, nhưng hệ thống không được tự áp dụng hồi tố mọi chính sách mới.

### Bộ quy tắc giả định dùng trong bài

Cơ sở đào tạo giả định **Minh Hải**, chương trình `CT-CNTT-K26-v1`, áp dụng cho khóa `K26`. Chính sách `MH-KT-2026.2` áp dụng cho các trường hợp được quyết định tổ chức lại trong phạm vi bài:

1. Quyết định phải chỉ rõ người học, thành phần bị ảnh hưởng, thời điểm điểm cũ ngừng được sử dụng và cách xử lý các quyền học vụ đang có.
2. Khi quyết định có hiệu lực, kết quả cũ trong phạm vi bị đánh dấu **không được sử dụng**; lịch sử, bài làm, điểm và thông tin công bố vẫn được lưu.
3. Lần thi thay thế dùng cùng lần đăng ký, không làm tăng số lần thi tính giới hạn và không thu thêm phí vì sự cố tổ chức của cơ sở.
4. Kết quả mới được phê duyệt sẽ thay kết quả cũ, không chọn điểm cao nhất. Chỉ thành phần bị ảnh hưởng được tính lại.
5. Trong thời gian chờ kết quả mới, kết quả học phần là **chờ hoàn tất đánh giá**, không tự đổi thành điểm 0 hoặc chưa đạt.
6. Người vắng lần thi thay thế có lý do được chấp thuận được xem xét thi bù. Điểm đã bị vô hiệu không được tự khôi phục. Vắng không được chấp thuận xử lý theo điều khoản vắng thi được viện dẫn trong quyết định.
7. Quyết định tổ chức lại không tự hủy quyền đăng ký học phần kế tiếp đã được chấp thuận. Các quyền đã phát sinh được đưa vào diện rà soát; trường hợp mới xin đăng ký phải theo quy tắc chờ xác minh điều kiện của chính sách này.

Đây là **một lựa chọn chính sách để phân tích**, không phải đáp án mặc định cho cơ sở khác. Ví dụ một cơ sở có thể cho giữ hiệu lực điểm tạm thời đến khi có kết quả mới; khi đó trạng thái, thông báo và kiểm tra điều kiện tiên quyết phải được thiết kế tương ứng.

## 4. Quyết định tổ chức lại phải xác định điều gì?

Một quyết định đủ dùng cho hệ thống không nên chỉ ghi “tổ chức thi lại học phần Cơ sở dữ liệu”. Cần diễn đạt được các chiều sau:

| Nội dung quyết định | Câu hỏi phải trả lời |
|---|---|
| Căn cứ | Sự cố nào đã được xác minh? Ai có thẩm quyền quyết định? |
| Sự kiện nguồn | Buổi thi, hình thức, đề/nhóm đề và thành phần nào liên quan? |
| Người học thuộc phạm vi | Toàn bộ danh sách, một phòng thi hay một nhóm xác định bằng tiêu chí nào? |
| Kết quả bị tác động | Chỉ điểm thực hành, bài cuối kỳ hay toàn bộ đánh giá học phần? |
| Mốc hiệu lực | Điểm cũ bị đình chỉ/vô hiệu từ khi nào? Có hồi tố trong phạm vi nào không? |
| Cơ chế thay thế | Bắt buộc thi lại, thi thay phần lỗi hay được chọn một phương án được phép? |
| Quyền lợi và nghĩa vụ | Tính số lần thi, lệ phí, hạn phản hồi, xử lý vắng thi và hỗ trợ người học ra sao? |
| Kết quả đang được sử dụng | Có quyết định tiên quyết, học bổng, tiến độ, bảng điểm hoặc tốt nghiệp nào cần rà soát? |
| Khiếu nại/phúc khảo | Yêu cầu nào tiếp tục xử lý, yêu cầu nào cần quyết định kết thúc riêng? |

Danh sách ảnh hưởng phải được chốt thành dữ liệu truy vết được. Không dùng truy vấn “mọi sinh viên đang thuộc lớp này” làm phạm vi động: sau quyết định có thể phát sinh chuyển lớp, rút học phần hoặc sửa dữ liệu. Hồ sơ cần giữ tiêu chí chọn, thời điểm chốt và danh sách cụ thể; việc bổ sung hoặc loại bỏ người học phải có căn cứ điều chỉnh.

Nếu chỉ một phòng thi gặp sự cố, không được vô hiệu điểm của phòng khác chỉ vì cùng mã học phần. Nếu buổi thi có nhiều thành phần độc lập, phải chỉ rõ thành phần nào bị thay thế để tránh mất điểm hợp lệ.

## 5. Mô hình hóa hiệu lực mà không phá lịch sử

### 5.1. Tách các trạng thái không cùng ý nghĩa

Không nên để một trường duy nhất mang các giá trị như `ABSENT`, `APPEALED`, `REPLACED`, `GRADED`, vì chúng mô tả các khía cạnh khác nhau.

| Chiều trạng thái | Ví dụ giá trị nghiệp vụ | Ý nghĩa |
|---|---|---|
| Tham dự | Đủ điều kiện, đã dự, vắng có lý do, vắng chưa xác minh | Người học có tham gia không |
| Xử lý bài/điểm | Chờ chấm, đã chấm, đã phê duyệt | Điểm đã qua bước nào |
| Hiệu lực kết quả | Được sử dụng, tạm đình chỉ, không được sử dụng | Điểm có được dùng cho quyết định học vụ không |
| Quan hệ thay thế | Chờ thay thế, đã có kết quả thay thế | Kết quả mới đã hoàn tất chưa |
| Hồ sơ phúc khảo | Chưa yêu cầu, đang xử lý, có quyết định | Có yêu cầu kiểm tra chấm hay không |

Một lần thi cũ vẫn có thể là “đã dự, đã chấm, đã phê duyệt” trong lịch sử, đồng thời kết quả là “không được sử dụng do `QD-TCL-017`”. Không sửa thành “chưa thi” vì điều đó phủ nhận sự kiện đã xảy ra.

### 5.2. Quan hệ thay thế

Ví dụ quan hệ ở mức hồ sơ:

```text
DK-A-01: An đăng ký LHP-CSDL-01, HK1-2026
  ├─ LT-A-01: cuối kỳ tại BT-01, điểm 4,0
  │    hiệu lực: không được sử dụng từ mốc E của QD-TCL-017
  │    bằng chứng và điểm đã công bố: vẫn lưu
  └─ LT-A-02: cuối kỳ tại BT-02, điểm 6,0
       replaces: LT-A-01, thành phần CUOI_KY
       căn cứ: QD-TCL-017
       hiệu lực: được sử dụng sau phê duyệt
```

Quan hệ thay thế cần có người học, lần đăng ký, thành phần đánh giá, lần thi nguồn, lần thi đích và quyết định. Không chỉ nối `BT-02` với `BT-01`, vì có thể một số người chưa thi được ở `BT-02` và sẽ thi bù ở buổi khác.

Nếu lần thi thay thế tiếp tục có sự cố, có thể xuất hiện chuỗi `LT-A-01 → LT-A-02 → LT-A-03`. Hệ thống phải nhận diện được kết quả nào hiện được phép dùng; không mặc định chọn hồ sơ có thời gian tạo mới nhất hoặc số thứ tự lớn nhất.

### 5.3. Các bất biến quan trọng

1. Tại một thời điểm, với một lần đăng ký và một thành phần đánh giá đơn trị, không có hai kết quả cùng được chọn để tính điểm học phần. Với thành phần có nhiều bài cấu thành, khóa chọn kết quả phải chi tiết đến từng bài theo cấu trúc đánh giá.
2. Một kết quả bị thay thế không bị xóa, ghi đè điểm hoặc chuyển sang người học khác.
3. Không có quan hệ thay thế vòng tròn; lần thi đích phải thuộc đúng người học và đúng phạm vi đánh giá được duyệt.
4. Quyết định chỉ làm thay đổi những người và thành phần nằm trong phạm vi của nó.
5. Thông báo công bố điểm và quyết định thay đổi hiệu lực đều truy được đến phiên bản đã phát hành.
6. Chưa có kết quả thay thế không làm điểm cũ tự có hiệu lực trở lại.
7. Số lần thi tính giới hạn và số hồ sơ lần thi được lưu là hai số riêng, có căn cứ giải thích.
8. Việc nhận lại cùng một thông điệp hoặc thao tác phê duyệt không tạo thêm lần thi, thu phí lần nữa hoặc áp dụng thay thế hai lần.

## 6. Luồng xử lý từ phát hiện sự cố đến hoàn tất

Sơ đồ sau dùng chính sách giả định Minh Hải: điểm cũ không được sử dụng từ khi quyết định có hiệu lực. Nhánh xử lý lịch không được làm mất quyền thi đã được phê duyệt.

```mermaid
flowchart TD
    A["Ghi nhận và xác minh sự cố"] --> B["Chốt người học, lần đăng ký và thành phần"]
    B --> C{"Quyết định có thẩm quyền đã hiệu lực?"}
    C -->|Chưa| D["Chờ quyết định; không tự vô hiệu điểm"]
    D --> C
    C -->|Có| E["Ngừng dùng điểm cũ; giữ bằng chứng và rà soát quyền học vụ"]
    E --> F["Tạo lần thi thay thế trong lần đăng ký cũ"]
    F --> G{"Lịch và điều kiện tổ chức phù hợp?"}
    G -->|Không| H["Điều chỉnh lịch hoặc xét thi bù có căn cứ"]
    H --> G
    G -->|Có| I["Dự thi, chấm và phê duyệt kết quả mới"]
    I --> J["Chọn kết quả hợp lệ và tính lại học phần"]
    J --> K["Rà soát tiên quyết, quyền lợi và hồ sơ ngoại lệ"]
    K --> L["Công bố phiên bản kết quả và đóng hồ sơ đủ điều kiện"]
```

### Bước 1: Ghi nhận và khoanh vùng

Ghi nhận sự cố và bằng chứng; phân biệt phản ánh ban đầu với kết luận đã được xác minh. Nếu cần tạm đình chỉ sử dụng điểm trước kết luận, phải có căn cứ và thẩm quyền riêng. Không để một phản ánh chưa được duyệt tự động vô hiệu toàn bộ kết quả.

Xác định danh sách buổi thi, người học, lần đăng ký, thành phần đánh giá và kết quả có khả năng bị ảnh hưởng. Kiểm tra cả kết quả đã công bố và kết quả đang chấm.

### Bước 2: Phê duyệt phạm vi và phương án

Đối chiếu chính sách đúng phiên bản. Người có thẩm quyền phê duyệt quyết định, mốc hiệu lực, quyền dự thi và phương án đối với người không thể tham dự lịch mới. Cần xác nhận rõ quyết định có cho chọn giữ điểm cũ hay không; không suy từ yêu cầu cá nhân hoặc giao diện cũ.

### Bước 3: Áp dụng hiệu lực kết quả cũ

Đánh dấu đúng các kết quả thuộc phạm vi, giữ lý do và quyết định đi kèm. Cập nhật tình trạng học phần theo chính sách; với bộ quy tắc Minh Hải, chuyển sang chờ hoàn tất đánh giá nếu thành phần bị vô hiệu là bắt buộc.

Việc thay đổi hiệu lực và lựa chọn kết quả dùng tính điểm phải nhất quán. Không để bảng điểm đã bỏ điểm cũ nhưng dịch vụ kiểm tra tiên quyết vẫn trả lời theo bản lưu đệm cũ. Nếu việc cập nhật qua nhiều hệ thống chưa xong, trạng thái xử lý cần thể hiện rõ và ngăn quyết định tự động dựa trên dữ liệu chưa nhất quán.

### Bước 4: Tạo danh sách và tổ chức buổi thay thế

Tạo hồ sơ lần thi thay thế gắn lần đăng ký cũ và căn cứ tổ chức lại. Kiểm tra điều kiện dự thi dựa trên quyền đã được quyết định, không đơn giản chạy lại mọi điều kiện đăng ký học phần ở hiện tại.

Xếp lịch mới phải kiểm tra lịch học, lịch thi, phòng, giám thị và điều chỉnh hỗ trợ đã được chấp thuận. Người học đã có một lịch thi khác không được tự đánh dấu vắng không lý do chỉ vì hệ thống xếp trùng.

### Bước 5: Chấm, phê duyệt và công bố

Lưu bài làm, điểm, người chấm và phê duyệt mới. Chỉ chọn kết quả thay thế khi đủ điều kiện được công nhận. Tính lại đúng thành phần và tổng điểm bằng cấu trúc đánh giá áp dụng cho lần đăng ký đó; không lấy cấu trúc mới nhất của học phần nếu khóa đang học theo phiên bản khác.

Phải giải thích được cho người học: điểm nào bị loại khỏi phép tính, điểm nào thay vào, công thức nào áp dụng và kết quả học phần thay đổi ra sao. Không chỉ sửa một ô trên bảng điểm.

### Bước 6: Rà soát tác động và đóng hồ sơ

Đối chiếu số người bị ảnh hưởng với số hồ sơ đã có kết quả cuối cùng. Phân loại người đã hoàn tất, đang chờ thi bù, đang chờ xử lý vắng, có khiếu nại hoặc được điều chỉnh phạm vi.

Buổi thay thế đã tổ chức xong không có nghĩa tất cả hồ sơ cá nhân đã hoàn tất. Chỉ đóng quyết định theo tiêu chí được duyệt; các ngoại lệ còn mở phải có người phụ trách và trạng thái rõ ràng.

## 7. Bảng quyết định về kết quả cũ và các ngoại lệ

Bảng sau áp dụng **riêng** cho chính sách giả định `MH-KT-2026.2`:

| Tình trạng | Hiệu lực kết quả cũ | Xử lý tiếp theo |
|---|---|---|
| Mới có đề nghị tổ chức lại, chưa có quyết định hiệu lực hoặc lệnh đình chỉ | Chưa tự thay đổi | Chờ thẩm định; không tuyên bố kết quả đã bị hủy |
| Quyết định đã có hiệu lực, chưa tổ chức thi mới | Không được sử dụng trong phạm vi quyết định | Kết quả học phần chờ hoàn tất; giữ lịch sử |
| Lần thi mới đã chấm nhưng chưa phê duyệt | Vẫn không được sử dụng | Chưa chọn điểm nháp làm kết quả chính thức |
| Lần thi mới được phê duyệt, điểm thấp hơn điểm cũ | Không được sử dụng | Dùng điểm mới; không tự lấy điểm cao nhất |
| Vắng lần thi mới, có lý do được chấp thuận | Không tự phục hồi | Xét thi bù, tiếp tục trạng thái chờ theo quyết định |
| Vắng lần thi mới, lý do chưa được xử lý | Không tự phục hồi | Chờ kết luận lý do; không gán ngay điểm 0 |
| Vắng lần thi mới, lý do bị từ chối | Không tự phục hồi | Áp dụng điều khoản vắng thi đã được viện dẫn; lưu quyết định cá nhân |
| Người học ngoài danh sách ảnh hưởng | Không đổi do quyết định này | Giữ quy trình và kết quả của họ |
| Phần cuối kỳ bị lỗi, điểm quá trình hợp lệ | Chỉ cuối kỳ bị loại khỏi phép tính | Giữ điểm quá trình, tính lại khi có cuối kỳ mới |
| Quyết định tổ chức lại bị sửa hoặc thu hồi | Không tự đổi hàng loạt theo thao tác xóa | Thực thi quyết định điều chỉnh, xác định rõ kết quả nào được dùng và mốc hiệu lực |

**Không có quy tắc phổ quát “thi lại thì điểm cũ mất hiệu lực” hoặc “được giữ điểm cao hơn”.** Cơ chế phụ thuộc nguyên nhân, phạm vi quyết định và chính sách có hiệu lực.

## 8. Kiểm chứng với chương trình áp dụng cho từng khóa

Hiệu lực một lần thi không kết thúc ở phân hệ thi. Nó có thể thay đổi việc hoàn thành học phần trong chương trình mà người học đang theo.

### 8.1. Điều kiện tiên quyết và đăng ký học phần kế tiếp

Giả sử `CT-CNTT-K26-v1` yêu cầu **đạt `HP-CSDL`** trước khi đăng ký `HP-CSDLNC`. Không được dùng điều kiện của chương trình khóa `K27` chỉ vì hai khóa cùng học trong một kỳ.

- Nếu An đang xin đăng ký mới khi điểm cuối kỳ bị vô hiệu, trạng thái chờ hoàn tất không phải bằng chứng đạt tiên quyết. Theo chính sách ví dụ, yêu cầu được chuyển sang chờ xác minh, không tự xác nhận đủ điều kiện.
- Nếu Bình đã có đăng ký `HP-CSDLNC` được chấp thuận từ điểm cũ, ghi nhận đăng ký đó cần rà soát. Không tự hủy và nhả suất chỉ vì một sự kiện cập nhật điểm, do chính sách ví dụ bảo vệ trạng thái hiện có đến khi có quyết định xử lý.
- Sau khi điểm mới được duyệt, đánh giá lại điều kiện dựa trên kết quả mới, chính sách học vụ và phương án chuyển tiếp phù hợp. Ghi rõ kết luận mới có làm thay đổi quyết định trước hay không.

“Kết quả cũ không còn được dùng” không có nghĩa mọi quyết định lịch sử dựa trên nó tự biến mất. Quyết định đã ban hành có vòng đời và thẩm quyền điều chỉnh riêng.

### 8.2. Tranh suất cuối và danh sách chờ

Tách **sức chứa buổi thi** khỏi **chỉ tiêu lớp học phần**:

- Người đã có quyền thi thay thế không nên mất quyền chỉ vì phòng thi mới đã đủ chỗ. Cơ sở phải có phương án tổ chức phù hợp; có thể chờ xếp ca/phòng nhưng không nhầm thành danh sách chờ đăng ký học phần.
- Một đăng ký học phần kế tiếp đang chờ rà soát không được tự nhả ghế rồi giữ ghế lần nữa khi điểm mới đến. Điều này có thể làm hai người cùng được nhận vào suất cuối.
- Nếu quyết định riêng hủy đăng ký và giải phóng suất, chỉ giải phóng một lần. Việc nhận người từ danh sách chờ cần tuân thủ thứ tự ưu tiên và kiểm tra lại điều kiện tại thời điểm cấp suất.
- Sau kết quả mới, quyền xin đăng ký của An không mặc nhiên cho phép vượt người đang đứng trước trong danh sách chờ. Chỉ ưu tiên nếu chính sách và quyết định cho phép.

Đây là giao điểm giữa kết quả học vụ và phân bổ chỗ, không phải lý do để hệ thống thi tự thay đổi chỉ tiêu lớp.

### 8.3. Học lại và công nhận tín chỉ

Người học có thể đã đăng ký học lại vì điểm cũ chưa đạt. Kết quả thay thế sau đó đạt không tự hủy lần đăng ký học lại, hoàn học phí hay chọn kết quả giữa hai lần đăng ký. Cần áp dụng chính sách học lại, thời hạn điều chỉnh và quyết định xử lý phù hợp; lịch sử hai lần đăng ký vẫn riêng biệt.

Nếu học phần đã được công nhận bằng tín chỉ chuyển đổi theo một quyết định còn hiệu lực, phải kiểm tra quyết định đó có phụ thuộc lần thi đang bị ảnh hưởng không. Không vô hiệu công nhận tín chỉ chỉ vì có cùng mã học phần; cũng không dùng công nhận tín chỉ để che đi một kết quả thi bị vô hiệu mà chưa có căn cứ. Bản đồ tương đương và số tín chỉ phải thuộc chương trình áp dụng cho khóa cụ thể.

### 8.4. Phúc khảo, học phí và xét tốt nghiệp

- **Phúc khảo:** giữ hồ sơ đã nộp, phí và hạn xử lý. Phúc khảo điểm cũ không tự kết thúc vì có lịch thi mới. Cần xác định hồ sơ còn đối tượng xử lý, được đình chỉ hay được kết thúc theo căn cứ nào; kết quả phúc khảo điểm cũ không tự khôi phục hiệu lực đã bị loại bởi quyết định tổ chức lại.
- **Học phí/lệ phí:** trong chính sách ví dụ không thu phí tổ chức lại. Nếu đã thu nhầm, phát sinh hồ sơ điều chỉnh hoặc hoàn riêng, không sửa âm thầm lịch sử thu. Học phí học lại đã đăng ký là vấn đề khác, cần chính sách tương ứng.
- **Xét tốt nghiệp:** chưa đủ kết quả hợp lệ thì không được dùng điểm cũ để tự động kết luận đạt. Nếu đã có quyết định tốt nghiệp hoặc đã phát hành bảng điểm, phải chuyển cơ quan có thẩm quyền rà soát và thực hiện quy trình điều chỉnh văn bản; không tự thu hồi văn bằng chỉ từ một thông điệp thay đổi điểm.

## 9. Sản phẩm mẫu: thay kết quả không phải lấy điểm cao nhất

### Dữ kiện

Tại cơ sở giả định Minh Hải:

- An và Bình theo `CT-CNTT-K26-v1`, cùng học `HP-CSDL` trong `LHP-CSDL-01`, kỳ `HK1-2026`, nhưng có hai lần đăng ký riêng.
- Cấu trúc đánh giá gắn với lớp: quá trình 30%, cuối kỳ 70%. Điểm tổng kết làm tròn một chữ số thập phân. Đạt nếu tổng kết từ 5,0; ví dụ này không có ngưỡng điểm cuối kỳ riêng.
- Mỗi người có điểm quá trình 7,0. An có cuối kỳ cũ 4,0; Bình có cuối kỳ cũ 8,0.
- `QD-TCL-017`, theo `MH-KT-2026.2`, vô hiệu phần cuối kỳ của hai người từ mốc `E`, giữ điểm quá trình, tổ chức thay thế. Không cho chọn điểm cao hơn, không tính thêm lần thi giới hạn, không thu phí mới.
- Điểm cuối kỳ thay thế đã được phê duyệt: An 6,0; Bình 5,0.

### Kết quả phải thể hiện

| Người học | Tổng kết cũ đã công bố | Trong thời gian chờ | Tổng kết mới | Kết luận theo dữ kiện |
|---|---:|---|---:|---|
| An | `7,0 × 30% + 4,0 × 70% = 4,9` | Chờ hoàn tất đánh giá | `7,0 × 30% + 6,0 × 70% = 6,3` | Đạt |
| Bình | `7,0 × 30% + 8,0 × 70% = 7,7` | Chờ hoàn tất đánh giá | `7,0 × 30% + 5,0 × 70% = 5,6` | Đạt, nhưng tổng kết giảm |

Không tính cho Bình `max(8,0; 5,0)` vì chính sách đã loại điểm cũ khỏi phép tính. Không đổi điểm cuối kỳ cũ của An từ 4,0 thành 6,0; phải giữ hai hồ sơ và quan hệ thay thế.

Nếu Bình đã dùng 7,7 để được xét một quyền lợi, hệ thống phải tìm được quyền lợi đó và đưa vào rà soát. Việc tổng kết mới vẫn đạt không có nghĩa mọi tác động đều bằng không: ngưỡng học bổng hoặc xếp loại có thể khác ngưỡng đạt học phần.

Nếu một người đã có một lần thi được tính giới hạn trước sự cố, sau lần thi thay thế vẫn là một lần tính giới hạn theo chính sách ví dụ, dù số hồ sơ lần thi tăng từ một lên hai. Chỉ tiêu báo cáo “số lượt tổ chức dự thi” có thể tăng; không dùng chỉ tiêu này thay cho bộ đếm quyền học vụ.

### Bộ hồ sơ đầu ra từ quyết định đến công bố

Đặt lần đăng ký của Bình là `DK-B-01`, lần thi cũ và mới lần lượt là `LT-B-01`, `LT-B-02`. Hai người thuộc danh sách ảnh hưởng đã chốt của `QD-TCL-017`; điểm quá trình đã được duyệt. Sản phẩm nghiệm thu gồm các bản ghi nghiệp vụ sau, không phải một thao tác ghi đè điểm:

| Mốc xử lý | Hồ sơ/kết quả bàn giao hoàn chỉnh |
|---|---|
| Quyết định được phê duyệt | Gắn cơ sở Minh Hải, `MH-KT-2026.2`, `CT-CNTT-K26-v1`, mốc `E`, danh sách An/Bình và thành phần `CUOI_KY`; giữ dấu phê duyệt và phạm vi đã chốt |
| Áp dụng từ `E` | `LT-A-01` giữ điểm 4,0 và `LT-B-01` giữ điểm 8,0, nhưng đều không được dùng; kết quả học phần của hai người chuyển chờ hoàn tất, điểm quá trình 7,0 không đổi |
| Tổ chức thay thế | `LT-A-02` thuộc `DK-A-01`, thay `LT-A-01`; `LT-B-02` thuộc `DK-B-01`, thay `LT-B-01`; cùng thành phần cuối kỳ, cùng căn cứ quyết định, không tạo đăng ký học lại và không thu phí mới |
| Chấm và phê duyệt | Kết quả nháp chưa được chọn; sau phê duyệt chọn 6,0 của An và 5,0 của Bình, mỗi người chỉ có một kết quả cuối kỳ dùng tính điểm |
| Tính lại và công bố | An 6,3 đạt; Bình 5,6 đạt. Giữ phiên bản tổng kết cũ 4,9 và 7,7, kèm lý do thay đổi và phiên bản công bố mới |
| Rà soát liên quan | An được đánh giá lại điều kiện xin đăng ký `HP-CSDLNC`; đăng ký kế tiếp đã chấp thuận của Bình được rà soát riêng, không tự hủy/nhả suất. Quyền lợi khác chỉ điều chỉnh khi có kết luận của bộ phận có thẩm quyền |
| Đối soát hoàn tất | Hai trong hai người thuộc phạm vi có kết quả thay thế đã duyệt; bộ đếm mỗi người vẫn là một lần tính giới hạn. Chỉ đóng các hồ sơ tác động sau khi có kết luận và lưu vết, không coi công bố điểm là đã xử lý mọi quyền lợi |

**Bốn lựa chọn thiết kế cần giải thích:**

1. Khóa xử lý là người học + lần đăng ký + thành phần, vì cùng lớp không có nghĩa mọi người cùng bị ảnh hưởng hoặc cùng lịch thay thế.
2. Tách điểm lưu trữ khỏi hiệu lực sử dụng để vẫn giải thích được bảng điểm cũ và không đưa điểm vô hiệu vào kiểm tra tiên quyết.
3. Chỉ chọn kết quả sau phê duyệt để điểm nháp không làm phát sinh hoặc mất quyền học vụ; dùng phép tính của lần đăng ký, không dùng công thức mới nhất của học phần.
4. Tách rà soát quyền đã cấp khỏi thao tác thay điểm để không hủy suất lớp, hoàn phí hay thu hồi văn bản ngoài thẩm quyền của quyết định tổ chức thi.

Các tiêu chí chấp nhận sau là phần còn lại của sản phẩm mẫu:

| Given: trạng thái đầu vào | When: sự kiện | Then: kết quả kiểm chứng |
|---|---|---|
| An và Bình thuộc phạm vi cuối kỳ, quá trình hợp lệ | Quyết định có hiệu lực từ `E` | Chỉ cuối kỳ ngừng được dùng; hai tổng kết chờ hoàn tất, các điểm và công bố cũ vẫn truy được |
| Điểm thay thế của Bình là 5,0 đã duyệt | Chọn kết quả tính học phần | Tổng kết là 5,6, không phải 7,7; không có lựa chọn giữ điểm cao hơn theo chính sách này |
| Cùng phê duyệt `LT-A-02` đã áp dụng một lần | Nhận lại cùng yêu cầu phê duyệt | Vẫn một quan hệ thay thế và một kết quả được chọn, không tăng lượt tính giới hạn hoặc ghi nhận thêm phí |
| An được xác nhận đủ tiên quyết sau kết quả mới, lớp kế tiếp đã hết chỗ | An gửi yêu cầu đăng ký mới | Kiểm tra chính sách danh sách chờ và thứ tự ưu tiên, không tự cấp thêm suất vì An vừa thi thay thế |
| Người học thuộc phạm vi có lịch thay thế trùng lịch thi đã xác nhận | Chưa dự thi được và lý do được chấp thuận | Giữ quyền thi bù và trạng thái chờ, không phục hồi điểm cũ, không gán điểm 0; hồ sơ cá nhân chưa được đóng như đã hoàn tất |

Nhánh cuối là ngoại lệ của quy trình tổ chức, không phải quyền giữ điểm cũ. Nếu điểm thay thế mới chỉ ở trạng thái nháp, quy trình cũng dừng trước bước lựa chọn kết quả; bộ phận học vụ phải nhìn thấy phần còn chờ thay vì nhận tổng kết tạm như đã chính thức.

## 10. Dữ liệu cần có để giải thích và truy vết

Không cần bắt đầu từ thiết kế bảng vật lý, nhưng mô hình nghiệp vụ phải trả lời được các truy vấn sau:

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Căn cứ áp dụng | Cơ sở, chương trình/khóa, phiên bản chính sách, quyết định, thẩm quyền, thời điểm hiệu lực |
| Phạm vi | Buổi thi nguồn, thành phần, tiêu chí lựa chọn, danh sách người học và lần thi cụ thể |
| Bằng chứng cũ | Tham dự, bài làm, điểm, phê duyệt, công bố, lịch sử sửa và phúc khảo |
| Hiệu lực | Trạng thái trước/sau, lý do, mốc hiệu lực, mốc ghi nhận, người hoặc tiến trình thực hiện |
| Thay thế | Lần thi mới, lần thi bị thay, thành phần được thay, kết quả được chọn và thời điểm đủ điều kiện chọn |
| Quyền dự thi | Có tính giới hạn không, căn cứ miễn phí, quyền thi bù, xử lý vắng |
| Kết quả học phần | Công thức/phiên bản đánh giá, kết quả trước/sau, tình trạng đạt, tình trạng hoàn tất |
| Tác động liên quan | Đăng ký tiên quyết, học lại, danh sách chờ, công nhận tín chỉ, quyền lợi, bảng điểm và tốt nghiệp cần rà soát |
| Thông báo | Người nhận, nội dung/phiên bản đã công bố, thời điểm gửi, tình trạng giao nhận và đính chính |

Giữ riêng **thời điểm có hiệu lực** và **thời điểm hệ thống ghi nhận**. Nếu quyết định có hiệu lực từ mốc `E` nhưng được nhập sau đó, cần trả lời được cả “hiệu lực học vụ tại mốc E là gì?” và “tại thời điểm ra quyết định đăng ký, hệ thống đã biết dữ liệu nào?”. Đây là cơ sở xử lý tranh chấp, không phải cách âm thầm viết lại quá khứ.

Trên giao diện người học, nên phân biệt rõ:

```text
Cuối kỳ cũ: 8,0
Không dùng để tính kết quả từ mốc E theo QD-TCL-017.
Cuối kỳ thay thế: 5,0, đã phê duyệt.
Tổng kết hiện được công nhận: 5,6.
```

Không chỉ hiển thị “8,0 → 5,0” mà thiếu nguyên nhân; người học có thể hiểu nhầm đó là sửa lỗi nhập điểm hoặc kết quả phúc khảo.

## 11. Các tình huống cần kiểm chứng

Các ca dưới đây kiểm chứng nghiệp vụ cụ thể, không thay thế việc xác nhận quy chế với cơ sở đào tạo:

| Ca kiểm chứng | Kỳ vọng |
|---|---|
| Chỉ phòng 201 nằm trong quyết định, người học phòng 202 có cùng mã học phần | Điểm phòng 202 không thay đổi |
| Quyết định chỉ tác động cuối kỳ | Điểm quá trình giữ nguyên; không tạo lần đăng ký mới |
| Quyết định hiệu lực nhưng chưa có lịch thay thế | Điểm cũ không được dùng theo chính sách ví dụ; học phần ở trạng thái chờ |
| Lần thay thế có điểm nháp | Không lấy điểm nháp để xác nhận tiên quyết hoặc phát hành bảng điểm chính thức |
| Điểm thay thế thấp hơn | Vẫn dùng điểm thay thế nếu chính sách không cho giữ điểm cũ |
| Phê duyệt cùng kết quả được gửi hai lần | Chỉ có một lần áp dụng, một quan hệ thay thế, không tăng bộ đếm hai lần |
| Một người học đổi chương trình sau lần thi cũ | Dùng căn cứ chương trình và phương án chuyển tiếp được phê duyệt, không tự lấy chương trình mới nhất |
| Lịch mới trùng một buổi thi đã xác nhận | Phát hiện xung đột và xử lý lịch/quyền thi; không tự kết luận vắng không lý do |
| Phòng thi thay thế hết sức chứa | Chờ bố trí tổ chức, không làm mất quyền thi hoặc nhả suất lớp học phần |
| Hai người cùng xin suất cuối sau khi được xác nhận đủ tiên quyết | Chỉ cấp tối đa một suất theo cơ chế phân bổ đã duyệt; người còn lại theo danh sách chờ |
| Người đã được nhận học phần kế tiếp bị vô hiệu điểm nguồn | Tạo hồ sơ rà soát theo chính sách; không tự hủy rồi nhận lại gây lệch chỉ tiêu |
| Phúc khảo điểm cũ đang mở | Hồ sơ còn truy vết, có quyết định xử lý riêng; không tự biến thành phúc khảo điểm mới |
| Người học đã đóng phí học lại trước kết quả thay thế | Không tự hủy học lại hoặc hoàn tiền; chuyển xử lý theo chính sách tương ứng |
| Một tín chỉ được công nhận từ nguồn độc lập | Không vô hiệu chỉ vì cùng học phần; kiểm tra đúng căn cứ công nhận |
| Bảng điểm đã phát hành theo điểm cũ | Giữ phiên bản cũ và tạo quy trình điều chỉnh; không sửa mà mất dấu phiên bản |
| Lần thi thay thế tiếp tục bị tổ chức lại | Chuỗi thay thế rõ ràng, không vòng lặp, không có hai kết quả cùng hiệu lực |

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xóa `LT-A-01` rồi nhập điểm 6,0 vào ô điểm cũ | Gộp lưu trữ với hiệu lực, làm mất bài thi, điểm đã công bố và căn cứ giải thích 4,9 → 6,3 | Giữ `LT-A-01` điểm 4,0, đánh dấu không dùng từ `E`; tạo `LT-A-02` có quan hệ thay thế và phê duyệt riêng |
| Dùng `max(điểm cũ, điểm mới)` cho mọi ca tổ chức lại | Nhầm chính sách thi cải thiện với khắc phục sự cố; Bình vẫn được tính 7,7 trái `MH-KT-2026.2` | Chọn đúng kết quả theo quyết định; ở ca này dùng cuối kỳ 5,0 và tổng kết 5,6 dù thấp hơn |
| Chuyển mọi người có mã `HP-CSDL` sang điểm chờ | Dùng phạm vi động quá rộng, ảnh hưởng cả phòng thi không gặp sự cố | Chốt danh sách người học + lần đăng ký + thành phần + lần thi trong quyết định; người ngoài danh sách giữ nguyên |
| Chưa có điểm thay thế thì gán 0 hoặc phục hồi điểm cũ | Đồng nhất chưa hoàn tất với chưa đạt hoặc dùng điểm bị vô hiệu để lấp chỗ trống; làm sai tiên quyết và xét tốt nghiệp | Dùng trạng thái chờ hoàn tất; chỉ gán kết quả vắng theo điều khoản và kết luận có thẩm quyền, không tự phục hồi |
| Tạo lần đăng ký học lại và thu phí khi tạo buổi thay thế | Lẫn lần thi với lần đăng ký; tiêu hao sai quyền dự thi và phát sinh khoản thu không có căn cứ | Gắn lần thi mới với lần đăng ký cũ; kiểm tra cờ tính giới hạn và miễn phí theo `QD-TCL-017`, đối soát bộ đếm riêng |
| Điểm nguồn ngừng hiệu lực thì tự hủy lớp kế tiếp và nhả suất | Coi thay điểm là quyết định hủy đăng ký; nhận lặp sự kiện có thể cấp quá chỉ tiêu hoặc nhận sai thứ tự chờ | Đưa quyền đã cấp vào rà soát; chỉ giải phóng suất khi có quyết định riêng và chỉ một lần, kiểm tra lại người nhận theo thứ tự |
| Tự kết thúc phúc khảo hoặc vô hiệu tín chỉ được công nhận cùng mã học phần | Không kiểm tra đối tượng và căn cứ phụ thuộc; mất quyền khiếu nại hoặc hủy công nhận từ nguồn độc lập | Giữ hồ sơ phúc khảo để có kết luận riêng; truy quyết định công nhận tín chỉ và nguồn kết quả, không suy tác động từ mã học phần |

## Bài thực hành

Bốn bài dưới đây là bốn bộ dữ liệu độc lập, đều dùng cơ sở Minh Hải, `CT-CNTT-K26-v1` và bộ quy tắc `MH-KT-2026.2` trừ chỗ nêu rõ căn cứ bổ sung. Không cộng người học hoặc điểm giữa các bài.

### Bài 1. Chốt phạm vi và liên kết hồ sơ

`QD-B1` có hiệu lực từ `E1`, chỉ thay **cuối kỳ** của người dự `BT-B1` tại phòng 201. Danh sách chốt gồm Hạnh (`DK-H-01`, `LT-H-01`) và Khoa (`DK-K-01`, `LT-K-01`), cùng `HP-CSDL`, `LHP-CSDL-01`, kỳ `HK1-2026`. Liên (`DK-L-01`, `LT-L-01`) dự phòng 202, cùng học phần. Ba người đều có quá trình hợp lệ; chưa có lần thi thay thế được phê duyệt.

**Đầu ra:** Lập bảng ba người, nêu hiệu lực cuối kỳ từ `E1`, hiệu lực quá trình, trạng thái học phần và việc có/không tạo đăng ký mới. Đề xuất liên kết cho hồ sơ lần thi thay thế của Hạnh, không cần tự đặt điểm mới.

### Bài 2. Tính kết quả và quyền dự thi

`QD-B2` vô hiệu cuối kỳ cũ của Lan và Như, giữ quá trình. Công thức 30% quá trình + 70% cuối kỳ, làm tròn một chữ số thập phân, đạt từ 5,0 và không có ngưỡng cuối kỳ riêng. Lan có quá trình 8,0, cuối kỳ cũ 7,0, cuối kỳ thay thế 3,0; Như có quá trình 6,0, cuối kỳ cũ 2,0, cuối kỳ thay thế 6,0. Điểm thay thế đều đã duyệt. Trước sự cố, mỗi người có đúng một hồ sơ lần thi, cũng là một lần tính giới hạn; sau tổ chức lại, mỗi người có thêm đúng một hồ sơ.

**Đầu ra:** Tính tổng kết cũ, mới và đạt/chưa đạt cho từng người; chỉ ra điểm được chọn. Nêu số hồ sơ lần thi và số lần tính giới hạn sau xử lý, giải thích vì sao không chọn điểm cao nhất.

### Bài 3. Thi bù, đăng ký kế tiếp và phúc khảo

Dùng một bản dữ liệu riêng của chính sách Minh Hải và `QD-TCL-017`, có Chi và Dũng:

- Chi theo `CT-CNTT-K26-v1`, điểm quá trình 6,0, cuối kỳ cũ 7,0. Chi nằm trong danh sách `QD-TCL-017`, nhưng vắng buổi thi thay thế vì trùng một buổi thi đã xác nhận trước đó. Cơ sở đã chấp thuận lý do và cho Chi thi bù; chưa có điểm thi bù.
- Dũng cùng học phần nhưng thi tại phòng không thuộc phạm vi quyết định, có cuối kỳ 8,0 đã phê duyệt.
- Chi đã được chấp thuận đăng ký học phần kế tiếp trước mốc `E`. Lớp kế tiếp đang đủ chỉ tiêu, có một người khác đứng đầu danh sách chờ.
- Một yêu cầu phúc khảo điểm cũ của Chi được nhận trước quyết định và chưa có kết luận.

Hãy xác định:

1. Có được lấy điểm cuối kỳ cũ 7,0 để tính tổng kết hiện tại cho Chi không?
2. Trạng thái học phần của Chi là chưa đạt, điểm 0 hay chờ hoàn tất? Có phải mở một lần đăng ký học phần mới để thi bù không?
3. Có được tự hủy đăng ký học phần kế tiếp của Chi và cấp suất cho người trong danh sách chờ không?
4. Điểm của Dũng có thay đổi không? Yêu cầu phúc khảo của Chi xử lý thế nào?
5. Cần ghi dữ liệu nào để giải thích quyền dự thi và lịch sử hiệu lực của Chi?

**Đầu ra:** Một bảng trả lời năm câu trên, kèm căn cứ và hồ sơ cần chuyển xử lý; phân biệt rõ việc thi bù chưa hoàn tất với quyền đăng ký đã được cấp.

### Bài 4. Tổng hợp tác động và chống áp dụng lặp

Hà và Nam thuộc danh sách cuối kỳ bị thay thế của `QD-B4`, mỗi người vẫn ở lần đăng ký Cơ sở dữ liệu cũ. Hai kết quả thay thế đã phê duyệt, đều xác nhận đạt `HP-CSDL` theo `CT-CNTT-K26-v1`; mỗi người đã có một lần tính giới hạn trước sự cố. Phê duyệt kết quả của Hà được chuyển đến hệ thống hai lần với cùng mã phê duyệt, dữ liệu hoàn toàn giống nhau.

Trong `LHP-CSDLNC-02` đang có 30/30 đăng ký được nhận. Hà và Nam chưa được nhận, đang trong danh sách chờ với thứ tự đã duyệt: Hà 1, Nam 2. Quy tắc phân bổ bổ sung `MH-DK-2026.1` cho lớp này yêu cầu cấp chỗ cho người đầu danh sách đủ điều kiện và không trùng lịch tại thời điểm cấp; cả hai đều đáp ứng sau kết quả mới, không có ưu tiên đặc biệt. Một quyết định rút học phần hợp lệ của người khác giải phóng đúng một suất, thông điệp rút cũng được nhận lặp. Hà đã trả học phí cho một lần đăng ký học lại Cơ sở dữ liệu khác, chưa có quyết định hủy/hoàn. Nam còn hồ sơ phúc khảo điểm cũ đang mở. Phúc có quyết định công nhận `HP-CSDL` từ nguồn tín chỉ độc lập còn hiệu lực, không dựa trên các lần thi của `QD-B4`.

**Đầu ra:** Thiết kế bảng xử lý gồm: chọn kết quả khi nhận lặp phê duyệt; bộ đếm lần thi; phân bổ suất và chỉ tiêu cuối; học lại/học phí của Hà; phúc khảo của Nam; công nhận tín chỉ của Phúc. Viết thêm hai tiêu chí Given–When–Then để phát hiện cấp quá chỉ tiêu hoặc áp dụng lặp. Nêu hồ sơ nào còn mở, không tự suy quy định hoàn phí hay kết luận phúc khảo.

## Câu hỏi tự kiểm tra

1. Vì sao một lần thi cũ có thể vẫn là “đã dự, đã chấm, đã phê duyệt” nhưng không được dùng tính điểm?
2. Thông báo dự kiến tổ chức lại có đủ để ngừng sử dụng điểm cũ không? Cần xác định thêm căn cứ nào?
3. Vì sao phải chốt danh sách theo người học, lần đăng ký và thành phần thay vì chỉ gắn hai buổi thi cũ/mới?
4. Hai mốc “có hiệu lực” và “hệ thống ghi nhận” giúp trả lời hai câu hỏi lịch sử khác nhau như thế nào?
5. Nếu lần thi thay thế lại gặp sự cố, vì sao không được chọn hồ sơ có số thứ tự lớn nhất làm kết quả chính thức?
6. Khi khóa K26 và K27 học cùng lớp, có thể dùng chương trình mới nhất để đánh giá lại tiên quyết của tất cả người học không?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Người học | Cuối kỳ từ `E1` | Quá trình | Học phần | Đăng ký mới |
|---|---|---|---|---|
| Hạnh | Không được dùng, vẫn giữ hồ sơ `LT-H-01` | Giữ hợp lệ | Chờ hoàn tất đánh giá | Không tạo chỉ để tổ chức lại |
| Khoa | Không được dùng, vẫn giữ hồ sơ `LT-K-01` | Giữ hợp lệ | Chờ hoàn tất đánh giá | Không tạo chỉ để tổ chức lại |
| Liên | Không đổi do `QD-B1` | Không đổi | Giữ trạng thái hiện có, không đủ dữ kiện để kết luận đạt | Không tạo do quyết định này |

Hồ sơ mới của Hạnh phải tham chiếu Hạnh, `DK-H-01`, thành phần cuối kỳ, lần thi nguồn `LT-H-01`, buổi thay thế được bố trí và `QD-B1`. Chỉ chọn khi kết quả mới đã được duyệt. Phạm vi phòng 201 không cho phép thay điểm của Liên hoặc vô hiệu điểm quá trình; cùng học phần không đồng nghĩa cùng tác động.

### Bài 2

| Người học | Tổng kết cũ | Tổng kết mới | Kết luận mới |
|---|---:|---:|---|
| Lan | `8,0 × 0,3 + 7,0 × 0,7 = 7,3` | `8,0 × 0,3 + 3,0 × 0,7 = 4,5` | Chưa đạt |
| Như | `6,0 × 0,3 + 2,0 × 0,7 = 3,2` | `6,0 × 0,3 + 6,0 × 0,7 = 6,0` | Đạt |

Chọn cuối kỳ 3,0 của Lan và 6,0 của Như vì đã được duyệt để thay kết quả cũ theo `QD-B2`; giữ điểm cũ làm bằng chứng chứ không tham gia phép tính. Mỗi người có hai hồ sơ lần thi nhưng vẫn chỉ một lần tính giới hạn, do chính sách tổ chức lại không tiêu hao thêm quyền. Việc Lan chuyển từ đạt sang chưa đạt phải đi kèm rà soát quyền đã phát sinh, không phải lý do tự giữ 7,3.

### Bài 3

1. Không. Điểm cũ của Chi đã bị loại khỏi phép tính theo quyết định; chưa có điểm thi bù không làm nó tự phục hồi.
2. Chờ hoàn tất đánh giá. Vắng có lý do đã được chấp thuận không đồng nghĩa điểm 0. Hồ sơ thi bù liên kết đúng lần đăng ký hiện có và căn cứ cho phép; không tự sinh lần đăng ký học lại.
3. Không tự hủy. Theo chính sách ví dụ, giữ trạng thái đăng ký đã được chấp thuận trong khi đưa vào rà soát. Vì chưa có quyết định giải phóng suất, người đứng đầu danh sách chờ chưa được cấp suất đó.
4. Dũng ngoài phạm vi nên điểm không đổi do quyết định này. Phúc khảo của Chi phải được xử lý bằng căn cứ riêng về tiếp tục, đình chỉ hoặc kết thúc và được thông báo; không xóa hồ sơ hay tự chuyển thành phúc khảo lần thi bù.
5. Cần có quyết định và phiên bản chính sách, danh sách ảnh hưởng, lần đăng ký, lần thi cũ, mốc hiệu lực, lý do vắng được duyệt, quyền thi bù, quan hệ thay thế dự kiến và quyết định đăng ký học phần kế tiếp đang rà soát. Khi có điểm thi bù, bổ sung phê duyệt và kết quả được chọn.

### Bài 4

| Nhánh | Đầu ra đúng và lý do |
|---|---|
| Phê duyệt lặp của Hà | Một kết quả được chọn cho đúng thành phần của lần đăng ký; lần nhận lại không sinh lần thi hoặc quan hệ thay thế khác vì cùng mã phê duyệt và nội dung |
| Bộ đếm | Mỗi người có thêm một hồ sơ thay thế, vẫn một lần tính giới hạn theo dữ kiện; số bản tin nhận không phải số lần thi |
| Suất lớp | Quyết định rút chỉ làm 30 → 29 một lần; cấp một suất cho Hà theo thứ tự đã duyệt rồi về 30/30. Nam tiếp tục chờ, không có thêm suất khi nhận lặp phê duyệt hoặc rút |
| Hà học lại/đã nộp học phí | Giữ lần đăng ký học lại và khoản thu, mở hồ sơ rà soát theo chính sách học lại/hoàn phí; đạt ở lần đăng ký cũ không tự hủy quan hệ khác |
| Nam phúc khảo | Giữ hồ sơ, hạn xử lý và căn cứ điểm cũ; chờ quyết định xử lý riêng, không tự chuyển thành phúc khảo điểm thay thế hoặc xóa yêu cầu |
| Phúc công nhận tín chỉ | Không đổi do `QD-B4` vì nguồn công nhận độc lập và quyết định còn hiệu lực; lưu kết quả kiểm tra phụ thuộc để giải thích |

- **Given** lớp đủ 30 chỗ, rút học phần đã được áp dụng và suất đã cấp cho Hà; **When** cùng quyết định rút được nhận lại; **Then** chỉ tiêu vẫn 30/30, Nam vẫn chờ, không phát sinh lần giải phóng/cấp suất thứ hai. Căn cứ rút không tạo ra hai ghế.
- **Given** một suất đang trống, Hà và Nam đủ điều kiện với thứ tự 1 và 2; **When** hai xử lý phân bổ diễn ra đồng thời và bản tin phê duyệt Hà bị nhận lại; **Then** chỉ có Hà được nhận đúng một lần, Nam vẫn chờ, tổng đăng ký không vượt 30. Xác nhận tiên quyết không bỏ qua thứ tự và phép kiểm tra suất.

Hồ sơ tác động học lại/học phí của Hà và phúc khảo của Nam còn mở đến khi có kết luận phù hợp. Có thể ghi nhận xong việc thi và tính điểm nhưng không báo mọi tác động của `QD-B4` đã đóng; phần công nhận độc lập của Phúc có thể kết luận không bị ảnh hưởng, kèm căn cứ.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Các trạng thái đã dự/chấm/phê duyệt ghi lại sự kiện và quy trình đã diễn ra; hiệu lực sử dụng là chiều khác do quyết định điều chỉnh. Giữ cả hai mới giải thích được vì sao điểm từng công bố nay không được dùng.
2. Chưa đủ nếu thông báo chỉ là dự kiến. Cần quyết định có thẩm quyền hoặc lệnh đình chỉ hợp lệ, phạm vi kết quả và mốc hiệu lực theo chính sách áp dụng; không để một phản ánh tự động hủy điểm.
3. Mỗi người có hồ sơ và thành phần bị tác động khác nhau, thậm chí thi bù ở buổi khác. Chốt danh sách cùng quan hệ cá nhân giúp tránh ảnh hưởng người ngoài phạm vi và tránh phạm vi tự đổi khi có chuyển/rút lớp.
4. Mốc hiệu lực trả lời kết quả nào được phép dùng tại một thời điểm học vụ; mốc ghi nhận cho biết khi quyết định đăng ký được xử lý thì hệ thống đã biết thông tin nào. Quyết định nhập muộn không cho phép xóa dấu lịch sử để giả rằng hệ thống đã biết từ trước.
5. Hồ sơ mới nhất có thể còn nháp, ngoài phạm vi, bị đình chỉ hoặc lại chờ thay thế. Phải theo chuỗi có căn cứ, không vòng lặp và chọn kết quả đủ điều kiện công nhận của đúng thành phần, không chọn theo số thứ tự.
6. Không. Phải theo chương trình của từng khóa/người học và phương án chuyển tiếp đã duyệt; cùng lớp chỉ xác định tổ chức giảng dạy, không thay thế căn cứ chương trình và điều kiện tiên quyết.

</details>

## Checklist nghiệm thu

- [ ] Xác định cơ sở, hệ đào tạo, khóa, chương trình và phiên bản chính sách/đánh giá áp dụng cho từng người bị ảnh hưởng.
- [ ] Quyết định có thẩm quyền, mốc hiệu lực, thành phần bị tác động và danh sách ảnh hưởng đã chốt, không dùng danh sách lớp biến động.
- [ ] Bài làm, điểm, phê duyệt và công bố cũ vẫn truy được sau khi ngừng hiệu lực; không xóa/ghi đè hồ sơ nguồn.
- [ ] Lần thi thay thế thuộc đúng người, lần đăng ký và thành phần; không có chuỗi vòng hoặc hai kết quả đồng thời được chọn.
- [ ] Chỉ điểm thay thế được phê duyệt mới được tính; thử cả ca điểm thấp hơn, chưa có điểm và quyết định điều chỉnh/thu hồi.
- [ ] Công thức và làm tròn đúng phiên bản của lần đăng ký; giữ thành phần không bị ảnh hưởng, không tự dùng điểm cao nhất.
- [ ] Trùng lịch, vắng có/không có lý do và hết phòng đều có nhánh xử lý; không biến chờ bố trí thành mất quyền thi hay tự gán 0.
- [ ] Số hồ sơ lần thi, số lần tính giới hạn và phí được đối soát riêng, nhận lặp không làm tăng lượt hoặc thu thêm.
- [ ] Đăng ký kế tiếp được phân biệt mới xin với đã chấp thuận; thử tranh suất cuối, thứ tự danh sách chờ và nhận lặp quyết định rút để không cấp quá chỗ.
- [ ] Học lại, học phí, phúc khảo và công nhận tín chỉ được kiểm tra đúng căn cứ phụ thuộc, có hồ sơ xử lý riêng nếu cần điều chỉnh.
- [ ] Bảng điểm/quyết định tốt nghiệp đã phát hành có phiên bản và quy trình rà soát có thẩm quyền; người học xem được lý do điểm thay đổi.
- [ ] Đối soát mọi người trong phạm vi với trạng thái cuối cùng; ngoại lệ còn mở có người xử lý, chưa báo hoàn tất toàn bộ khi vẫn chờ thi bù hoặc quyết định quyền lợi.

## Kết luận

Thi được tổ chức lại là một nghiệp vụ **điều chỉnh hiệu lực kết quả có căn cứ**, không chỉ là thêm lịch thi và không phải xóa lần thi cũ. Phân tích đúng phải giữ ba lớp riêng biệt: sự kiện đã diễn ra, kết quả nào được phép sử dụng, và quyết định học vụ nào cần điều chỉnh.

Mỗi trường hợp phải xác định đúng người học, lần đăng ký, thành phần đánh giá, chương trình của khóa và phiên bản chính sách. Khi những liên kết này rõ ràng, cơ sở đào tạo mới giải thích được vì sao điểm thay đổi, bảo vệ quyền dự thi, xử lý ngoại lệ nhất quán và tránh làm sai dây chuyền đăng ký, học phí hoặc xét tốt nghiệp.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khung phân tích và yêu cầu quy chế, không xác nhận các quy tắc giả định `MH-KT-2026.2`. Khi áp dụng thực tế cần lấy thêm quy chế đánh giá, tổ chức lại thi, phúc khảo và quyết định đúng phiên bản của cơ sở đào tạo; không chuyển quy tắc của nước/hệ đào tạo khác thành quy định mặc định.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**, tra cứu tại [Cổng Bộ GDĐT](https://moet.gov.vn).
   Dùng để xác định khung đánh giá kết quả học tập, học lại và công nhận kết quả, rồi đối chiếu quy chế cụ thể của cơ sở; văn bản này không thay cho quyết định xác định hiệu lực một lần thi trong tình huống cụ thể.
2. **European Commission, ECTS Users’ Guide (2015)**, tra cứu bản hướng dẫn chính thức tại [European Education Area](https://education.ec.europa.eu).
   Dùng để rà soát liên kết đánh giá, kết quả học tập, tín chỉ và thông tin bảng điểm khi kết quả bị thay thế; không suy rằng tín chỉ độc lập phải bị hủy cùng một lần thi lỗi.
3. **Quality Assurance Agency for Higher Education, UK Quality Code: Advice and Guidance – Assessment**, tra cứu tại [QAA](https://www.qaa.ac.uk).
   Dùng để kiểm chứng nguyên tắc đánh giá công bằng, đáng tin cậy, minh bạch và xử lý ngoại lệ; căn cứ tổ chức thi lại và lựa chọn điểm vẫn phải lấy từ chính sách có thẩm quyền của cơ sở.
