# Nghiệm thu từng yêu cầu bằng kiểm thử, rà soát bảo mật, số đo hiệu năng và diễn tập phục hồi

> **Trọng tâm bài học:** nối từng yêu cầu với tiêu chí, loại bằng chứng và quyết định nghiệm thu có thể truy vết. **Nguyên tắc cốt lõi:** đặc tả kỳ vọng, căn cứ thiết kế, phép tính trên mẫu và dự toán phục hồi là những loại thông tin khác nhau; chỉ kết luận trong phạm vi chúng thực sự chứng minh.

## Mục tiêu học tập

Một bản trình diễn đẹp chưa trả lời được câu hỏi: từng yêu cầu đã có căn cứ để chấp nhận hay chưa? Trong đồ án ứng dụng Python, chức năng dòng lệnh, API, cơ sở dữ liệu, tác vụ nền, cấu hình máy chủ và gói phát hành liên quan với nhau nhưng cần những loại bằng chứng khác nhau. Không thể dùng một ảnh giao diện để thay cho bằng chứng tính nhất quán dữ liệu, hoặc dùng một bảng độ trễ để kết luận ứng dụng an toàn.

Bài học này xây dựng **hồ sơ nghiệm thu trên giấy** cho một ứng dụng hư cấu do nhóm đồ án sở hữu. Người học sẽ:

- Chuyển yêu cầu thành tiêu chí quan sát được, có ngưỡng và người chịu trách nhiệm.
- Viết kỳ vọng kiểm thử chức năng tĩnh, phân biệt kỳ vọng với kết quả thực hiện.
- Rà soát các biện pháp phòng vệ qua bản thiết kế, ghi rõ điều còn thiếu.
- Tính và diễn giải một bộ số liệu tổng hợp nhỏ đã được cung cấp sẵn.
- Thảo luận tình huống phục hồi, đưa ra quyết định có giới hạn bằng chứng.

**Ranh giới thực hành:** chỉ đọc các dữ kiện trong bài, tính tay, lập bảng và thảo luận. Không có ứng dụng đang chạy, địa chỉ dịch vụ, tài khoản hay dữ liệu thật. Không cài đặt, chạy mã, khởi động máy chủ, thực hiện kiểm thử, gửi lưu lượng, tạo tải, thao tác cơ sở dữ liệu hoặc phục hồi bản sao. Phần bảo mật chỉ xét tính đầy đủ của thiết kế, không thực hiện kiểm tra chủ động hay mô phỏng thao tác xâm nhập. Các tên, phiên bản và con số sau đây đều là dữ liệu học tập do bài học đặt ra.

## Hồ sơ ứng viên hư cấu

Ứng dụng **Sổ Việc Nhóm**, ứng viên `0.8.0`, quản lý công việc nội bộ. Nhóm đồ án sở hữu toàn bộ thiết kế giả định; bài học không trỏ đến một hệ thống bên ngoài.

Hồ sơ giấy `H-08` gồm các mục dưới đây. Đây là nội dung đầy đủ cần dùng, không có tệp hoặc báo cáo thực thi ẩn nào cần tìm thêm.

| Mục hồ sơ | Nội dung được cấp sẵn | Giới hạn |
|---|---|---|
| `D-01` | CLI và API dùng chung lớp nghiệp vụ; bản vẽ có lớp lưu trữ và bộ xử lý tác vụ nền riêng | Chỉ là bản vẽ, không có mã hoặc kết quả vận hành |
| `D-02` | Dự kiến dùng Python 3.12, gói phát hành có mục vào CLI, đối tượng ứng dụng ASGI và danh mục phụ thuộc cố định theo ứng viên | Chưa có hiện vật gói hoặc bằng chứng môi trường tái lập |
| `D-03` | Mỗi công việc thuộc một nhóm; lớp nghiệp vụ phải áp chính sách quyền cho CLI, API và tác vụ nền; mặc định không cấp quyền | Sơ đồ tác vụ xuất báo cáo chưa nêu bước đánh giá lại quyền khi xử lý |
| `D-04` | Chính sách nhật ký chỉ lưu mã sự kiện, mã tương quan, trạng thái, thời lượng và nhãn nhóm giả danh; cấu hình nhạy cảm nằm ngoài gói | Chưa mô tả chính sách che dữ liệu trong thông báo lỗi của bộ xử lý nền |
| `D-05` | Đề xuất tạo công việc và sự kiện ghi nhận trong cùng một giao dịch; tham số dữ liệu tách khỏi cấu trúc truy vấn | Không có bằng chứng về hành vi giao dịch của phần mềm |
| `M-01` | Hai mươi bản ghi số liệu tổng hợp được liệt kê nguyên vẹn ở phần hiệu năng | Không do chạy ứng dụng hay phát sinh lưu lượng |
| `R-01` | Các thẻ tình huống phục hồi có mốc thời gian giả lập ở phần diễn tập | Không có bản sao hay tài nguyên được khôi phục |

Luồng dự kiến trên giấy: **CLI hoặc API → lớp nghiệp vụ → lớp lưu trữ**; khi cần xuất báo cáo, lớp nghiệp vụ ghi nhận công việc nền để bộ xử lý tạo kết quả. Máy chủ ASGI là lựa chọn của ứng viên này, không đồng thời giả định có máy chủ WSGI. Các cửa vào khác nhau phải giữ cùng quy tắc nghiệp vụ.

### Quy tắc nghiệp vụ đã chốt cho bài tập

1. Tiêu đề được bỏ khoảng trắng ở hai đầu; phần còn lại dài từ 1 đến 80 ký tự. Ưu tiên chỉ nhận hai giá trị nghiệp vụ: `thường`, `cao`.
2. Tạo công việc thành công có đúng một công việc và một sự kiện ghi nhận tương ứng; nếu giao dịch không hoàn tất thì không có bản ghi nào trong hai loại đó được coi là đã cam kết.
3. Danh sách chỉ gồm công việc của nhóm được phép; sắp theo thời điểm tạo tăng dần, rồi mã công việc tăng dần khi trùng thời điểm. Ví dụ phân trang trong bài giả định tập dữ liệu không thay đổi.
4. Một tác vụ xuất báo cáo có ba trạng thái: `đang chờ`, `sẵn sàng`, `thất bại`. Cùng một mã tác vụ chỉ có tối đa một kết quả cuối; `đang chờ` không được trình bày là đã hoàn tất.
5. Báo cáo chỉ chứa dữ liệu thuộc phạm vi quyền của người yêu cầu tại thời điểm được phép tạo kết quả. Cách thể hiện chính sách này trong thiết kế phải rõ cho từng cửa vào.

Những quy tắc này là hợp đồng của tình huống, không phải mặc định của Python hay của một thư viện web.

## Từ yêu cầu đến quyết định có căn cứ

Một hàng nghiệm thu cần nối được chuỗi:

**Mã yêu cầu → tiêu chí → loại bằng chứng cần có → bằng chứng đang có → kết luận trong phạm vi → người xử lý thiếu sót.**

```mermaid
flowchart TD
    A["Hồ sơ giấy H-08 của ứng viên 0.8.0"] --> B["Truy vết từng yêu cầu và tiêu chí"]
    B --> C["Đối chiếu đặc tả kỳ vọng chức năng"]
    B --> D["Rà soát thiết kế phòng vệ"]
    B --> E["Tính trên mẫu cố định M-01"]
    B --> F["Thảo luận thẻ phục hồi R-01"]
    C --> G["Tổng hợp kết luận và giới hạn bằng chứng"]
    D --> G
    E --> G
    F --> G
    G --> H{"Còn tiêu chí chưa đạt hoặc thiếu bằng chứng?"}
    H -->|Có| I["Chưa chấp nhận ứng viên và ghi vấn đề mở"]
    H -->|Không| J["Trình quyết định đúng phạm vi hồ sơ đã xét"]
```

Các nhánh là hoạt động xử lý tài liệu độc lập, không phải luồng chạy của ứng dụng. Hồ sơ hiện tại đi tới nhánh **Có**; nhánh còn lại không tự cấp phép phát hành một sản phẩm thật.

Tách ba câu thường bị trộn lẫn:

- “Đã mô tả kết quả mong đợi”: chứng minh hợp đồng có thể được đối chiếu.
- “Thiết kế đã đề cập biện pháp”: chứng minh có ý định và vị trí chịu trách nhiệm trong thiết kế.
- “Sản phẩm đáp ứng yêu cầu”: cần bằng chứng thích hợp của chính sản phẩm, không tự suy ra từ hai câu trên.

Tài liệu Python phân biệt ca kiểm thử, điều kiện chuẩn bị và bộ thực hiện kiểm thử. Ca kiểm thử gắn một tập đầu vào với phản hồi cụ thể. Vì bài này không dùng bộ thực hiện, các ca dưới đây chỉ là **đặc tả kỳ vọng**, không có kết quả chạy. [Tài liệu chính thức `unittest` của Python 3.12](https://docs.python.org/3.12/library/unittest.html#basic-example).

### Từ điển trạng thái của hồ sơ

| Nhãn | Ý nghĩa trong bài | Không được hiểu thành |
|---|---|---|
| `KỲ VỌNG RÕ` | Đã viết điều kiện và đầu ra đủ cụ thể để đối chiếu | Kiểm thử đã qua |
| `THIẾT KẾ CÓ CĂN CỨ` | Hồ sơ giấy nêu biện pháp và trách nhiệm phù hợp với tiêu chí thiết kế | Biện pháp đã được triển khai đúng |
| `THIẾU THIẾT KẾ` | Còn một khoảng trống hoặc mâu thuẫn trong tài liệu | Đã phát hiện một lỗ hổng bằng thực nghiệm |
| `MẪU ĐẠT` / `MẪU KHÔNG ĐẠT` | Phép tính trên đúng bộ số liệu tổng hợp đã cấp so với ngưỡng bài tập | SLO thực tế của dịch vụ |
| `CHƯA CÓ BẰNG CHỨNG THỰC THI` | Không có hiện vật quan sát hành vi của sản phẩm | Sản phẩm chắc chắn đúng hoặc chắc chắn sai |
| `CHƯA QUYẾT ĐỊNH ĐƯỢC` | Dữ kiện chưa đủ cho một kết luận cụ thể | Được quyền tự đặt thêm dữ kiện thuận lợi |

Trong một hàng có thể ghi đồng thời “kỳ vọng rõ” và “chưa có bằng chứng thực thi”. Nhãn thứ nhất đánh giá chất lượng đặc tả; nhãn thứ hai giữ nguyên giới hạn xác nhận sản phẩm.

## Ma trận nghiệm thu của ứng viên 0.8.0

Ngưỡng trong bảng là thỏa thuận riêng của bài tập, được đặt **trước** khi đối chiếu số liệu. Mọi hàng đều bắt buộc; điểm tốt ở hàng khác không bù cho hàng thiếu.

| Mã | Yêu cầu và tiêu chí chấp nhận | Bằng chứng dự kiến phù hợp | Hồ sơ hiện có và kết luận giới hạn | Vai trò chịu trách nhiệm |
|---|---|---|---|---|
| `YC-01` | CLI và API chuẩn hóa tiêu đề như nhau; chấp nhận đúng miền 1–80 ký tự và hai mức ưu tiên | Kết quả đối chiếu hành vi của cả hai cửa vào với cùng hợp đồng | `T-01` đến `T-03`: KỲ VỌNG RÕ; chưa có bằng chứng thực thi | Phụ trách nghiệp vụ |
| `YC-02` | Tạo công việc và sự kiện ghi nhận có tính nguyên tử theo quy tắc 2 | Bằng chứng hành vi tại ranh giới lưu trữ và hợp đồng giao dịch | `D-05`, `T-04`: có đề xuất thiết kế và kỳ vọng; chưa xác nhận hành vi | Phụ trách dữ liệu |
| `YC-03` | Danh sách đúng phạm vi, đúng thứ tự và không lặp hoặc sót trong ví dụ tập dữ liệu cố định | Đối chiếu danh sách với dữ liệu đầu vào đã biết | `T-05`: KỲ VỌNG RÕ; chưa có bằng chứng thực thi | Phụ trách API |
| `YC-04` | Trạng thái tác vụ rõ; cùng mã tác vụ tối đa một kết quả cuối | Bằng chứng vòng đời nghiệp vụ và kết quả lưu trữ của tác vụ | `T-06`, `T-07`: KỲ VỌNG RÕ; chưa có bằng chứng thực thi | Phụ trách tác vụ nền |
| `YC-05` | Hồ sơ phát hành xác định một ứng viên, phiên bản Python, phụ thuộc, cửa vào CLI và ứng dụng ASGI thống nhất | Bản kê ứng viên gắn với hiện vật gói và môi trường tương ứng | `D-02` mới là đề xuất; thiếu hiện vật để xác nhận đóng gói/phát hành | Phụ trách phát hành |
| `YC-06` | Thiết kế quyền bao phủ CLI, API và tác vụ nền; mọi ngoại lệ có lý do | Bảng quyền và sơ đồ trách nhiệm đầy đủ | `D-03`: THIẾU THIẾT KẾ ở nhánh xuất báo cáo; không kết luận hệ thống có lỗ hổng thực tế | Phụ trách thiết kế quyền |
| `YC-07` | Thiết kế dữ liệu tách tham số khỏi cấu trúc truy vấn; cấu hình nhạy cảm không nằm trong gói; quy tắc nhật ký bao phủ lỗi tác vụ nền | Quyết định thiết kế dữ liệu, cấu hình và nhật ký có phạm vi rõ | `D-04`, `D-05`: có căn cứ một phần, thiếu chính sách lỗi nền; chưa xác nhận triển khai | Phụ trách thiết kế phòng vệ |
| `YC-08` | p95 thời lượng của toàn bộ 20 lượt trong `M-01` không quá 300 ms theo nearest-rank | Bộ số liệu gốc, định nghĩa phép tính và bảng đối chiếu | p95 = 420 ms: MẪU KHÔNG ĐẠT; không đại diện hiệu năng thật | Phụ trách phân tích số liệu |
| `YC-09` | Tỷ lệ kết quả lỗi trong toàn bộ `M-01` không quá 1%; timeout tính là lỗi | Số lượng lỗi, tổng số lượt, quy ước mẫu số | 1/20 = 5%: MẪU KHÔNG ĐẠT | Phụ trách phân tích số liệu |
| `YC-10` | Kế hoạch có mốc dữ liệu phục hồi cách sự cố không quá 15 phút, và cửa kiểm tra nhất quán | Thẻ dữ kiện, tính khoảng mất dữ liệu và điều kiện chấp nhận dữ liệu | `R-01`: khoảng cách 12 phút phù hợp trên giấy; chưa xác nhận phục hồi thật | Phụ trách dữ liệu phục hồi |
| `YC-11` | Kế hoạch cho phép trở lại phục vụ trong 45 phút kể từ mốc gián đoạn, có người duyệt và cửa đối chiếu công việc nền | Nhật ký quyết định tabletop và dự toán đủ các bước | `R-01`: dự toán 48 phút, vượt ngưỡng; thiếu xác nhận trạng thái xuất báo cáo | Điều phối phục hồi |

Ma trận bao phủ 11/11 yêu cầu ở mức **có hàng truy vết**. Điều đó không phải tỷ lệ kiểm thử qua 100%, không phải 11 yêu cầu đã đạt. `YC-08` và `YC-09` là hai tiêu chí khác nhau của cùng một mẫu; không được tính chúng như hai bộ số liệu độc lập.

## Đặc tả kỳ vọng chức năng, không thực hiện kiểm thử

Dữ liệu hợp lệ dùng trong ví dụ: một nhóm được phép có ba công việc mang nhãn `V-01`, `V-02`, `V-03`; cả ba cùng thời điểm tạo nên quy tắc phụ sắp theo mã quyết định thứ tự. Đây chỉ là nhãn bản ghi trên giấy, không phải mã truy cập hay tài nguyên thật.

Mỗi ca dưới đây nêu trạng thái đầu, điều kiện nghiệp vụ cần xét và kết quả mong đợi. Cột quan sát thực tế được cố ý giữ là **chưa có**. Không điền nó bằng bản sao của cột kỳ vọng.

| Ca | Trạng thái đầu và dữ kiện tĩnh | Kỳ vọng chức năng để đối chiếu | Quan sát thực tế |
|---|---|---|---|
| `T-01` | Tiêu đề là “  Lập kế hoạch  ”, ưu tiên `thường`; hồ sơ đầu chưa có công việc này | Tiêu đề chuẩn hóa thành “Lập kế hoạch”; cả CLI và API biểu diễn cùng nội dung nghiệp vụ, dù hình thức phản hồi khác | Chưa có |
| `T-02` | Xét riêng bốn độ dài sau chuẩn hóa: 0, 1, 80, 81 ký tự | 1 và 80 thuộc miền hợp lệ; 0 và 81 ngoài miền. Trường hợp không hợp lệ có thông báo nghiệp vụ rõ và không tạo công việc | Chưa có |
| `T-03` | Tiêu đề hợp lệ; ưu tiên mang nhãn ngoài hai lựa chọn đã chốt | Không chấp nhận lựa chọn; không tự đổi sang `thường`; không có tác động ghi dữ liệu | Chưa có |
| `T-04` | Hồ sơ mô tả hai kết cục giao dịch độc lập: hoàn tất hoặc không hoàn tất | Nếu hoàn tất: thêm đúng một công việc và một sự kiện tương ứng. Nếu không hoàn tất: không coi bên nào đã cam kết. Không suy từ trạng thái bộ nhớ ra trạng thái bền vững | Chưa có |
| `T-05` | Ba công việc `V-01`, `V-02`, `V-03` thuộc phạm vi cho phép; cỡ trang là 2; tập dữ liệu cố định | Trang đầu có `V-01`, `V-02`; trang sau có `V-03`; hợp hai trang đúng ba công việc, không lặp. Không suy rộng kết quả này sang dữ liệu thay đổi đồng thời | Chưa có |
| `T-06` | Một tác vụ có nhãn `B-01` đang ở trạng thái `đang chờ` | Trình bày là chưa có kết quả; không có liên kết kết quả hoàn tất; trạng thái được diễn giải nhất quán ở các cửa vào | Chưa có |
| `T-07` | Đặc tả vòng đời cho cùng nhãn `B-01` ghi nhận một thông báo hoàn tất được nhắc lại trên giấy | Trạng thái cuối vẫn `sẵn sàng`; tối đa một kết quả cuối gắn với tác vụ; không nhân đôi số báo cáo nghiệp vụ | Chưa có |

`T-04` không yêu cầu gây lỗi lưu trữ; `T-07` không yêu cầu phát lại thông điệp. Hai ca chỉ mô tả bất biến cần có để người duyệt biết nên đòi hỏi loại bằng chứng nào. Tương tự, `T-02` là phân tích miền dữ liệu nghiệp vụ, không phải chỉ dẫn gửi đầu vào đến dịch vụ.

### Vì sao chỉ đếm số ca là chưa đủ?

- `YC-01` có nhiều ca vì chuẩn hóa, biên độ dài và miền lựa chọn là các nghĩa vụ riêng.
- `YC-02` đòi hỏi tính nhất quán của hai loại dữ liệu; một kết quả “đã tạo” trên màn hình không đủ.
- `YC-04` cần phân biệt trạng thái xử lý với kết quả cuối, tránh việc người dùng tưởng tác vụ đang chờ đã thành công.
- Đặc tả hiện tại chưa bao phủ mọi vấn đề đồng thời, mọi trạng thái tác vụ hoặc mọi môi trường. Không gắn nhãn “đầy đủ tuyệt đối”.

Nếu sau này có báo cáo hành vi, hồ sơ cần chỉ rõ nó thuộc ứng viên nào, phạm vi nào và ngày nào. Trong phạm vi bài này chỉ ghi **thiếu bằng chứng tương ứng**, không chuyển sang thực hiện phần mềm để lấp chỗ trống.

## Rà soát phòng vệ bằng thiết kế

Phân biệt “đã nhận diện danh tính” với “được phép làm việc này trên dữ liệu này”. OWASP khuyến nghị quyền tối thiểu, mặc định từ chối và đánh giá quyền nhất quán cho mỗi yêu cầu. Đây là căn cứ để đặt câu hỏi với bản thiết kế; bài học không kiểm tra một hệ thống đang hoạt động. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#recommendations).

### Bảng quyền cần có trong hồ sơ

Quy ước của tình huống: thành viên được xem và tạo công việc trong nhóm mình; người phụ trách được duyệt báo cáo của nhóm; bộ xử lý nền chỉ xử lý phạm vi đã được nghiệp vụ chấp thuận. Vai trò vận hành không mặc nhiên có quyền đọc nội dung công việc.

| Phạm vi thiết kế | Điều cần nhìn thấy trên giấy | Đối chiếu với `H-08` | Kết luận thiết kế |
|---|---|---|---|
| CLI và API | Cùng một điểm chịu trách nhiệm quyết định quyền tại lớp nghiệp vụ, không dựa riêng vào giao diện | `D-01`, `D-03` có mô tả | Có căn cứ ở mức sơ đồ |
| Tác vụ nền | Người chịu trách nhiệm, phạm vi dữ liệu và thời điểm đánh giá quyền trước khi tạo kết quả | `D-03` chưa chỉ rõ đánh giá lại quyền | Thiếu thiết kế, mở vấn đề `VĐ-01` |
| Truy xuất dữ liệu | Phạm vi nhóm được truyền như ngữ cảnh nghiệp vụ đáng tin cậy; tham số dữ liệu tách khỏi cấu trúc truy vấn | `D-03`, `D-05` đề cập | Có căn cứ một phần, chưa xác nhận triển khai |
| Thông báo lỗi và nhật ký | Danh mục trường cho phép, nơi che dữ liệu, người chịu trách nhiệm cho cả nhánh thành công và lỗi nền | `D-04` thiếu nhánh lỗi nền | Thiếu thiết kế, mở `VĐ-02` |
| Cấu hình và phụ thuộc | Cấu hình nhạy cảm tách gói; danh mục phụ thuộc gắn đúng ứng viên; có người quản lý thay đổi | `D-02`, `D-04` mới nêu dự kiến | Chưa đủ hồ sơ để xác nhận gói phát hành |

Khi ghi nhận thiếu sót, dùng câu cụ thể: “Sơ đồ xuất báo cáo chưa chỉ ra ai đánh giá quyền trước khi tạo kết quả.” Tránh câu “đã chứng minh có thể đọc dữ liệu nhóm khác”, vì không có quan sát nào như vậy trong bài. Ngược lại, việc sơ đồ vẽ một lớp quyền cũng không chứng minh mọi đường đi của phần mềm đều áp đúng chính sách.

Không cần đưa dữ liệu nhạy cảm vào hồ sơ nghiệm thu để chứng minh rằng đã có chính sách xử lý dữ liệu. Có thể dùng nhãn vai trò, danh mục trường và trách nhiệm thiết kế. Hồ sơ học tập này không chứa bí mật, mẫu khai thác, yêu cầu mạng hay hướng dẫn kiểm tra chủ động.

## Đọc bộ số liệu tổng hợp nhỏ được cấp sẵn

### Chốt định nghĩa trước khi tính

Google SRE nhấn mạnh rằng số trung bình có thể che khuất phần đuôi của phân bố và chỉ tiêu cần nói rõ điều kiện đo. Dựa trên ý tưởng đó, bài tập đặt định nghĩa cố định sau đây, không coi chúng là chuẩn áp dụng chung. [Google SRE, Service Level Objectives](https://sre.google/sre-book/service-level-objectives/#indicators).

Bộ `M-01` là **hai mươi dòng số liệu hư cấu cố định**, cùng cửa sổ mô hình 60 giây, cùng thao tác nghiệp vụ xem danh sách. Không có lượt gọi nào được tạo ra để có bảng này.

- Thời lượng: từ mốc bắt đầu đến mốc kết thúc được ghi trong dòng tổng hợp, đơn vị ms; trường hợp timeout ghi mốc chấm dứt chờ 800 ms.
- Có 19 kết quả thành công và 1 timeout; timeout là lỗi đối với `YC-09`.
- `YC-08` tính p95 trên **cả 20 thời lượng**, gồm timeout, theo nearest-rank. Đây là chỉ tiêu thời lượng lượt quan sát của bài tập, không phải p95 của riêng các phản hồi thành công.
- Tỷ lệ lỗi dùng mẫu số 20, không loại timeout, không đổi mẫu số thành 19.
- Không có số liệu CPU, bộ nhớ, mức đồng thời, độ sâu hàng đợi hoặc cấu hình phần cứng. Ghi “không có”, không tự đặt bằng 0.

### Mẫu gốc đầy đủ

Các dòng được sắp sẵn theo thời lượng tăng dần. Số thứ tự là thứ hạng trong bảng, không mô tả thứ tự sự kiện theo thời gian.

| Thứ hạng | Thời lượng (ms) | Kết quả giả định |
|---|---:|---|
| 1 | 90 | Thành công |
| 2 | 95 | Thành công |
| 3 | 100 | Thành công |
| 4 | 100 | Thành công |
| 5 | 110 | Thành công |
| 6 | 115 | Thành công |
| 7 | 120 | Thành công |
| 8 | 125 | Thành công |
| 9 | 130 | Thành công |
| 10 | 135 | Thành công |
| 11 | 140 | Thành công |
| 12 | 145 | Thành công |
| 13 | 150 | Thành công |
| 14 | 160 | Thành công |
| 15 | 170 | Thành công |
| 16 | 180 | Thành công |
| 17 | 200 | Thành công |
| 18 | 240 | Thành công |
| 19 | 420 | Thành công |
| 20 | 800 | Timeout |

### Phép tính đối chiếu

Quy ước nearest-rank: với n giá trị tăng dần và phân vị p, chọn giá trị ở hạng **làm tròn lên của p × n**, đánh số từ 1.

| Đại lượng | Phép tính trên `M-01` | Kết luận cho bài tập |
|---|---|---|
| p95 | Hạng làm tròn lên của 0,95 × 20 = 19; giá trị hạng 19 là 420 ms | Vượt ngưỡng 300 ms của `YC-08` một lượng 120 ms |
| Tỷ lệ lỗi | 1 ÷ 20 × 100% = 5% | Vượt ngưỡng 1% của `YC-09` **4 điểm phần trăm** |
| Trung bình thời lượng | Tổng 3.725 ms ÷ 20 = 186,25 ms | Chỉ mô tả mẫu; không thay được tiêu chí p95 |
| Lượt thành công không quá 300 ms | 18 ÷ 20 = 90% của toàn bộ lượt | Hai lượt còn lại là một thành công chậm và một timeout |
| Số dòng trên giây của cửa sổ mô hình | 20 ÷ 60 ≈ 0,333 dòng/giây | Mật độ của bảng giả định, không phải công suất tối đa |

Trong cách viết số Việt Nam ở đây, `3.725` là ba nghìn bảy trăm hai mươi lăm, còn `186,25` là số thập phân. Không trộn đơn vị giây với mili giây khi đối chiếu 300 ms.

### Giới hạn cần ghi ngay cạnh kết luận

1. Trung bình 186,25 ms thấp hơn 300 ms không làm `YC-08` đạt, vì hợp đồng dùng p95. Không đổi thước đo sau khi thấy kết quả.
2. Mốc 800 ms là thời gian đã chờ đến timeout, không chứng minh nghiệp vụ phía sau hoàn tất lúc 800 ms. Không suy ra thời gian hoàn tất cuối cùng của lượt đó.
3. Hai mươi dòng rất nhỏ và hoàn toàn tổng hợp. Mỗi lỗi làm tỷ lệ đổi 5 điểm phần trăm. Ngay cả nếu bảng không có lỗi, cũng không đủ khẳng định dịch vụ đạt mức lỗi 1% trong thực tế.
4. Không thể suy nguyên nhân của dòng 420 ms từ bảng: có thể đặt câu hỏi cần dữ kiện nào, nhưng không kết luận cơ sở dữ liệu, Python hay máy chủ ASGI là nguyên nhân.
5. Không lấy p95 của các nhóm con rồi tính trung bình để thay p95 chung. Với bài này đã có đủ bảng gốc để áp đúng một công thức.
6. Không có căn cứ về khả năng mở rộng, tải cao, độ ổn định dài hạn hoặc mức sử dụng tài nguyên. Kết luận đúng là `MẪU KHÔNG ĐẠT`, không phải “hệ thống đã thất bại trong thử tải”.

## Diễn tập phục hồi bằng thảo luận

NIST mô tả tabletop là diễn tập dựa trên thảo luận, không triển khai thiết bị. RTO gắn với thời gian gián đoạn chấp nhận được; RPO gắn với mốc dữ liệu cần phục hồi. Bài này dùng các khái niệm đó để xét một kế hoạch hư cấu, không chứng nhận khả năng phục hồi kỹ thuật. [NIST SP 800-34 Rev. 1, mục 3.2.1 và 3.5.3](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-34r1.pdf).

### Mục tiêu và vai trò riêng của tình huống

- `YC-10`: khoảng mất dữ liệu theo thời gian không quá 15 phút; cần cửa đối chiếu dữ liệu công việc, sự kiện và trạng thái tác vụ.
- `YC-11`: từ lúc gián đoạn đến khi được duyệt trở lại phục vụ không quá 45 phút. Bài tập tính cả thời gian quyết định và đối chiếu vào mục tiêu này.
- Điều phối viên điều hành thảo luận; phụ trách dữ liệu nhận xét mốc dữ liệu; phụ trách ứng dụng nhận xét tương thích ứng viên và trạng thái tác vụ; chủ nghiệp vụ quyết định có đủ điều kiện chấp nhận hay không; thư ký ghi căn cứ và điều chưa biết.

Đây là vai trò trong lớp, không phải lời yêu cầu liên hệ người hay dịch vụ thật. Tất cả “phút” sau đây là **thời gian của kịch bản**, không phải thời gian đã đo khi vận hành hoặc thời gian ngồi họp.

### Thẻ dữ kiện `R-01`

Mốc sự cố giả định là 10:00 trong một ngày mô hình. Các thời điểm dùng cùng đồng hồ giả định, không liên quan ngày hiện tại.

| Thẻ | Dữ kiện đã cho để thảo luận | Câu hỏi ra quyết định |
|---|---|---|
| `R-A` | Ứng viên hư cấu không phục vụ nghiệp vụ từ 10:00; dự toán nhận biết và quyết định ban đầu là 5 phút | Ai chịu trách nhiệm ghi mốc bắt đầu, phạm vi nghiệp vụ bị ảnh hưởng và lý do kích hoạt kế hoạch? |
| `R-B` | Mục lục trên giấy ghi bản sao có **mốc dữ liệu** 09:48, nhãn “đã hoàn tất”; không có chứng cứ đọc lại bản sao | Mốc dữ liệu đáp ứng khoảng 15 phút trên giấy không? Có được coi nhãn hoàn tất là bằng chứng phục hồi được không? |
| `R-C` | Dự toán chuẩn bị điều kiện phục hồi là 8 phút; dự toán khôi phục dữ liệu và ứng dụng là 20 phút, tuần tự sau quyết định ban đầu | Tổng dự toán còn đủ chỗ cho đối chiếu và duyệt không? |
| `R-D` | Dự toán đối chiếu và duyệt là 15 phút; hồ sơ chưa nêu cách xác nhận tác vụ xuất báo cáo nào đã có kết quả cuối | Có đủ căn cứ tuyên bố toàn bộ nghiệp vụ sẵn sàng không? |

Không có thao tác khôi phục ở đây. Từ “khôi phục” trên thẻ chỉ là tên một khoảng dự toán cần xem xét trên giấy.

### Kết quả mong đợi của cuộc thảo luận

**Khoảng dữ liệu:** từ 09:48 đến 10:00 là 12 phút, nhỏ hơn hoặc bằng 15 phút. Vì thẻ nêu mốc dữ liệu, phép trừ có nghĩa. Nếu chỉ biết giờ hoàn tất bản sao mà không biết mốc dữ liệu, phải ghi chưa đủ dữ kiện thay vì tính tương tự. Mười hai phút không cho biết mất bao nhiêu công việc, và nhãn “đã hoàn tất” không chứng minh bản sao sử dụng được.

**Khoảng phục vụ:** 5 + 8 + 20 + 15 = 48 phút. Nếu mọi dự toán tuần tự đúng như thẻ, thời điểm duyệt dự kiến là 10:48; mục tiêu 45 phút kết thúc ở 10:45. Kế hoạch vượt 3 phút, tương đương khoảng 6,67% mục tiêu. Không bỏ 5 phút đầu hay 15 phút đối chiếu để tạo kết quả đẹp hơn; không tự giả định các đoạn được chạy song song.

**Tính nhất quán:** hồ sơ chưa mô tả cửa đối chiếu trạng thái tác vụ xuất báo cáo. Vì vậy chưa có căn cứ nhận định toàn bộ nghiệp vụ sẵn sàng, ngay cả nếu dự toán sau này được chỉnh xuống dưới 45 phút. Việc quay lại ứng viên trước cũng không tự chứng minh dữ liệu đã nhất quán với ứng viên đó.

### Biên bản tabletop mẫu

| Quyết định trên giấy | Căn cứ | Điều còn thiếu và người nhận |
|---|---|---|
| Chấp nhận phép tính khoảng dữ liệu, chưa chấp nhận khả năng phục hồi thật | Mốc 09:48 so với sự cố 10:00 cho khoảng 12 phút | Phụ trách dữ liệu phải làm rõ tiêu chí chứng minh dữ liệu nhất quán trong hồ sơ |
| Không chấp nhận dự toán thời gian hiện tại | Tổng 48 phút vượt mục tiêu 45 phút | Điều phối viên đề xuất lại kế hoạch thời gian có đủ căn cứ; không hạ tiêu chuẩn bằng cách xóa bước duyệt |
| Chưa có cơ sở cho quyết định trở lại toàn bộ nghiệp vụ | Thiếu cửa đối chiếu tác vụ nền ở `R-D` | Phụ trách ứng dụng bổ sung tiêu chí đối chiếu trạng thái và kết quả cuối trên giấy |

Một tabletop tốt có thể tìm thấy lỗ hổng trong kế hoạch và sự phân công. Nó không tạo ra số đo RTO/RPO thực tế. Không viết “đã phục hồi trong 48 phút”, vì 48 phút là tổng dự toán và không có hệ thống nào được phục hồi.

## Sản phẩm mẫu: hồ sơ quyết định nghiệm thu H-08

**Đầu vào** là ứng viên hư cấu Sổ Việc Nhóm 0.8.0 với `D-01`–`D-05`, bảy đặc tả `T-01`–`T-07`, mẫu cố định `M-01` và thẻ `R-01` đã cho đầy đủ ở trên. **Sản phẩm đầu ra** gồm ma trận 11 hàng, các kết luận chức năng/thiết kế/số liệu/tabletop, sổ vấn đề dưới đây và quyết định cuối. Chuỗi này khép kín từ dữ kiện đến kết luận mà không cần bổ sung quan sát thực thi tưởng tượng.

Ba lựa chọn thiết kế của hồ sơ:

1. **Giữ mã truy vết và loại bằng chứng ở từng hàng:** người đọc lần được từ `YC-02` đến `D-05` và `T-04`, đồng thời thấy ngay vì sao đề xuất giao dịch chưa xác nhận hành vi sản phẩm.
2. **Không lấy điểm tốt bù tiêu chí bắt buộc:** `YC-10` có phép tính khoảng dữ liệu phù hợp vẫn không bù cho `YC-11` vượt dự toán. Cách này giữ nguyên hợp đồng thay vì chọn một kết quả thuận lợi để đại diện toàn bộ.
3. **Gắn vấn đề với người nhận và điều kiện đóng cụ thể:** `VĐ-01` cần bổ sung trách nhiệm, phạm vi và thời điểm đánh giá quyền trên bản thiết kế. Nhờ vậy người duyệt biết phần tài liệu nào cần hoàn thiện, không biến yêu cầu bổ sung thành chỉ dẫn kiểm tra chủ động.

### Sổ vấn đề mở

| Vấn đề | Liên quan | Mức cản trở trong tình huống | Điều kiện đóng trên giấy |
|---|---|---|---|
| `VĐ-01` | `YC-06` | Chặn chấp nhận thiết kế quyền đầy đủ | Sơ đồ tác vụ nền nêu rõ trách nhiệm, phạm vi và thời điểm đánh giá quyền; người duyệt thiết kế đối chiếu lại |
| `VĐ-02` | `YC-07` | Chặn chấp nhận thiết kế nhật ký đầy đủ | Chính sách thông báo lỗi nền chỉ ra trường được phép lưu, trách nhiệm che dữ liệu và phạm vi áp dụng |
| `VĐ-03` | `YC-08`, `YC-09` | Mẫu số liệu không đạt ngưỡng bài tập | Giữ nguyên kết quả tính; ghi giới hạn và quyết định xử lý, không sửa hoặc bỏ dòng bất lợi của `M-01` |
| `VĐ-04` | `YC-11` | Kế hoạch thời gian vượt ngưỡng và thiếu cửa đối chiếu | Bản kế hoạch được sửa có dự toán có căn cứ và cửa quyết định rõ; chưa coi đó là bằng chứng phục hồi thật |
| `VĐ-05` | `YC-01`–`YC-05`, `YC-10`–`YC-11` | Chưa có bằng chứng hành vi, hiện vật gói hay phục hồi của sản phẩm | Ghi rõ thiếu loại bằng chứng nào và người chịu trách nhiệm; không tuyên bố đã có bằng chứng trong bài giấy |

`VĐ-03` không được đóng bằng cách đổi p95 thành trung bình hoặc sửa ngưỡng sau khi xem mẫu. Một ngoại lệ nếu được thảo luận phải nêu người có quyền chấp thuận, lý do, phạm vi và điều kiện hết hiệu lực. Ngoại lệ cũng không biến dữ kiện thiếu thành dữ kiện đã có. Trong tình huống này **chưa có ngoại lệ nào được chấp thuận**.

### Quyết định nghiệm thu mẫu

> **Đối tượng xét:** hồ sơ giấy `H-08` của ứng viên hư cấu Sổ Việc Nhóm 0.8.0.  
> **Kết luận học thuật:** có thể dùng hồ sơ để tiếp tục thảo luận thiết kế; chưa chấp nhận hoàn tất nghiệm thu ứng viên.  
> **Căn cứ:** đã truy vết 11/11 yêu cầu nhưng các ca chức năng chỉ là kỳ vọng; còn hai khoảng trống thiết kế phòng vệ; mẫu tổng hợp có p95 420 ms và tỷ lệ lỗi 5%, không đạt ngưỡng đặt trước; dự toán phục hồi 48 phút vượt mục tiêu 45 phút và thiếu cửa đối chiếu tác vụ.  
> **Giới hạn:** khoảng dữ liệu 12 phút chỉ phù hợp trên giấy; không có kết quả chạy, số đo dịch vụ, hiện vật phát hành hay bằng chứng phục hồi thật.  
> **Quyết định phát hành thật:** chưa đủ bằng chứng để phê duyệt. Bài học này không phát hành hoặc thay đổi hệ thống nào.

Nên ký nhận riêng phần “đã đọc và thống nhất hồ sơ” với phần “chấp nhận sản phẩm”. Một người đồng ý với phép tính không có nghĩa họ đồng ý rủi ro phát hành. Người phụ trách mỗi vấn đề phải rõ, nhưng không gán cho người đó một xác nhận mà họ chưa đưa ra.

**Nhánh biên của quyết định:** nếu người duyệt đề nghị đóng `YC-11` chỉ vì khoảng dữ liệu là 12 phút, hồ sơ vẫn giữ `YC-11` chưa đạt kế hoạch. Khoảng dữ liệu không thay thế thời gian trở lại phục vụ hoặc cửa đối chiếu tác vụ; do mọi hàng đều bắt buộc và chưa có ngoại lệ được duyệt, kết luận chưa chấp nhận ứng viên không thay đổi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trên hồ sơ |
|---|---|---|
| Ghi “11/11 yêu cầu đạt” vì ma trận có 11 hàng | Nhầm độ phủ truy vết với kết quả chấp nhận; che mất bằng chứng còn thiếu | Sai: “100% đã qua”. Đúng: “11/11 có hàng truy vết; xem kết luận và giới hạn riêng ở từng hàng” |
| Ghi “quyền đã bảo đảm” khi chỉ có sơ đồ lớp nghiệp vụ | Nhầm ý định thiết kế với triển khai; bỏ qua nhánh tác vụ nền chưa được mô tả | Giữ `YC-06` là thiếu thiết kế, dẫn `D-03`, mở `VĐ-01` và nêu điều kiện đóng trên giấy |
| Dùng trung bình 186,25 ms để đánh dấu `YC-08` đạt | Thay thước đo sau khi thấy kết quả; trung bình che phần đuôi mà hợp đồng đang xét | Ghi lại đúng p95 theo nearest-rank: hạng 19 là 420 ms, nên mẫu không đạt ngưỡng 300 ms |
| Bỏ timeout rồi tính tỷ lệ lỗi trên 19 dòng thành công | Thay cả tập quan sát lẫn mẫu số; báo cáo trở nên thuận lợi nhưng sai quy ước `M-01` | Giữ toàn bộ 20 dòng và tính 1/20 = 5%; nêu rõ timeout là lỗi theo thỏa thuận bài tập |
| Coi nhãn bản sao “đã hoàn tất” là đủ chấp nhận phục hồi | Nhầm trạng thái mục lục với khả năng sử dụng và tính nhất quán dữ liệu | Chỉ kết luận khoảng dữ liệu 12 phút phù hợp trên giấy; giữ các điều chưa biết về bản sao và tác vụ ở biên bản |
| Bỏ 15 phút đối chiếu để tổng dự toán nằm dưới 45 phút | Xóa bước bắt buộc thay vì giải quyết kế hoạch; quyết định phục vụ thiếu cửa duyệt | Giữ phép cộng 5 + 8 + 20 + 15 = 48 phút, ghi vượt 3 phút và yêu cầu điều phối viên sửa kế hoạch có căn cứ |

## Bài thực hành

### Đề bài, chỉ làm trên giấy

Dùng đúng `H-08`, `M-01`, `R-01`; không thêm số liệu hoặc hoạt động thực thi. Sáu bài độc lập: mỗi bài dùng trực tiếp hồ sơ được cấp, không cần kết quả bài trước. Nộp đúng bảng, câu sửa, phép tính hoặc quyết định được yêu cầu; không nộp báo cáo chạy phần mềm.

1. Chọn `YC-02`, điền bốn ô: tiêu chí, kỳ vọng liên quan, bằng chứng hiện có và điều không được kết luận.
2. Viết lại câu sau để trung thực với hồ sơ: “Toàn bộ kiểm thử đã qua vì tất cả yêu cầu đều có ca kiểm thử.”
3. Tự tính p95, tỷ lệ lỗi và tổng thời gian phục hồi dự toán. Ghi công thức, đơn vị và phạm vi từng kết quả.
4. Với `YC-06`, viết một câu mô tả khoảng trống thiết kế và một câu nêu điều kiện đóng vấn đề. Không mô tả thao tác kiểm tra một dịch vụ.
5. Chủ nghiệp vụ hỏi: “Bản sao có mốc dữ liệu cách sự cố 12 phút, vậy chắc chắn đáp ứng phục hồi rồi chứ?” Soạn câu trả lời phân biệt mốc dữ liệu, thời gian phục vụ và tính nhất quán.
6. Viết quyết định không quá sáu câu: đối tượng, bằng chứng tốt nhất hiện có, các điểm cản trở, giới hạn xác nhận và kết luận.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. `YC-02` cần công việc và sự kiện cùng cam kết hoặc cùng không cam kết; `T-04` là kỳ vọng liên quan; `D-05` là đề xuất thiết kế. Chưa có căn cứ xác nhận tính nguyên tử của phần mềm.
2. Câu phù hợp: “Các yêu cầu đã có hàng truy vết; một số có kỳ vọng chức năng cụ thể, nhưng chưa có kết quả thực thi để báo kiểm thử qua.” Các yêu cầu phi chức năng không tự trở thành ca kiểm thử chức năng.
3. p95 chọn hạng 19 cho kết quả 420 ms; lỗi là 1/20 = 5%; dự toán là 48 phút. Hai kết quả đầu chỉ nói về mẫu tổng hợp, kết quả cuối chỉ nói về kế hoạch.
4. Khoảng trống: sơ đồ chưa chỉ rõ việc đánh giá quyền ở thời điểm xử lý xuất báo cáo. Điều kiện đóng trên giấy là bổ sung trách nhiệm, phạm vi, thời điểm đánh giá và được người duyệt thiết kế đối chiếu; chưa thể gắn nhãn triển khai đúng.
5. Mốc dữ liệu 12 phút phù hợp ngưỡng 15 phút theo thẻ. Chưa biết bản sao dùng được và dữ liệu nhất quán; kế hoạch phục vụ còn vượt mục tiêu 3 phút. Ba vấn đề này phải xét riêng.
6. Mẫu quyết định gồm năm câu: “Đối tượng là hồ sơ giấy `H-08` của Sổ Việc Nhóm 0.8.0. Hồ sơ có ma trận truy vết 11/11 yêu cầu và các đặc tả kỳ vọng chức năng rõ. Còn thiếu thiết kế ở nhánh quyền và lỗi nền; mẫu có p95 420 ms, tỷ lệ lỗi 5% không đạt ngưỡng; kế hoạch phục hồi dự toán 48 phút vượt mục tiêu 45 phút và thiếu cửa đối chiếu tác vụ. Khoảng dữ liệu 12 phút chỉ phù hợp trên giấy, không chứng minh khả năng phục hồi hoặc hành vi phần mềm. Chưa đủ căn cứ chấp nhận ứng viên hay phê duyệt phát hành thật.” Một quyết định tốt có thể kết thúc bằng “chưa đủ căn cứ chấp nhận ứng viên”, đồng thời vẫn ghi nhận đặc tả kỳ vọng đã rõ. Không cần tạo kết luận tích cực giả để chứng tỏ đồ án có tiến bộ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `T-05` phải ghi giả định tập dữ liệu không thay đổi khi mô tả hai trang kết quả?
2. Timeout ở 800 ms cho biết thời gian chờ hay thời điểm nghiệp vụ hoàn tất? Vì sao phải phân biệt?
3. Ghi “có đối tượng ứng dụng ASGI” trong `D-02` đã đủ chứng minh gói phát hành tái lập được chưa?
4. Nếu có hai bảng con, có thể lấy trung bình hai p95 để thay p95 trên dữ liệu chung không? Lý do là gì?
5. Vai trò vận hành có tự động được đọc nội dung công việc theo quy ước của tình huống không? Phân biệt trách nhiệm vận hành với quyền dữ liệu.
6. Chữ ký xác nhận đã đọc biên bản và chữ ký chấp nhận sản phẩm xác nhận hai điều gì khác nhau?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Vì kỳ vọng không lặp hoặc sót ở hai trang được suy từ đúng ba bản ghi cố định. Khi dữ liệu thay đổi đồng thời, giả định đã khác nên không được suy rộng đặc tả này thành bảo đảm cho mọi trường hợp.
2. Nó chỉ cho biết mốc chấm dứt chờ của dòng tổng hợp. Hồ sơ không có thời điểm hoàn tất nghiệp vụ phía sau, nên ghi 800 ms là thời gian hoàn tất sẽ biến điều chưa biết thành kết luận sai.
3. Chưa. `D-02` mới là đề xuất, chưa có hiện vật gói và bằng chứng môi trường gắn với ứng viên; việc nêu một cửa vào không chứng minh toàn bộ phụ thuộc và gói tái lập được.
4. Không. Phân vị là vị trí trên phân bố, không phải đại lượng cộng rồi chia như tổng thời lượng. Bài đã cung cấp bảng gốc `M-01`, nên áp nearest-rank trực tiếp trên toàn bộ 20 giá trị đã sắp xếp.
5. Không. Quy ước nêu rõ vận hành không mặc nhiên có quyền đọc nội dung; trách nhiệm giữ dịch vụ hoạt động không đồng nghĩa được cấp mọi quyền đối với dữ liệu nghiệp vụ.
6. Xác nhận đã đọc ghi nhận việc tiếp nhận và thống nhất nội dung hồ sơ; chấp nhận sản phẩm là quyết định về đáp ứng yêu cầu trong phạm vi bằng chứng. Hai việc phải tách riêng để không suy diễn sự đồng ý với phép tính thành phê duyệt phát hành.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu có mã riêng và tiêu chí cụ thể; không dùng “nhanh”, “an toàn”, “phục hồi tốt” làm toàn bộ tiêu chí.
- [ ] Cột kỳ vọng và cột quan sát không bị đánh tráo; cả `T-01`–`T-07` vẫn ghi chưa có quan sát, không có số lượt kiểm thử qua do tưởng tượng.
- [ ] Rà soát bảo mật chỉ kết luận về hồ sơ thiết kế; mọi khoảng trống có người nhận và điều kiện đóng.
- [ ] Mẫu số, đơn vị, phân vị, timeout và cửa sổ mô hình được giữ nguyên; số liệu tổng hợp không mang nhãn số đo thật.
- [ ] Diễn tập chỉ có thảo luận; thời gian dự toán không được mô tả là thời gian khôi phục đã đo.
- [ ] Quyết định cuối nhắc đúng ứng viên, phạm vi và giới hạn; không có phê duyệt phát hành ngầm.
- [ ] `YC-05` nêu rõ chưa có hiện vật gói và môi trường tái lập; đề xuất ASGI không được ghi như bằng chứng phát hành.
- [ ] Kết quả `M-01` ghi p95 = 420 ms và tỷ lệ lỗi = 5%, đối chiếu đúng ngưỡng 300 ms và 1% đã đặt trước.
- [ ] Biên bản `R-01` giữ riêng khoảng dữ liệu 12 phút, tổng dự toán 48 phút và cửa đối chiếu tác vụ còn thiếu.
- [ ] Sổ vấn đề vẫn mở `VĐ-01`–`VĐ-05` đúng điều kiện; không đóng vấn đề bằng ngoại lệ chưa được chấp thuận hoặc bằng cách đổi tiêu chí.

## Ghi nhớ

Bài học đạt mục tiêu khi người đọc lần theo được mỗi kết luận đến đúng dữ kiện, đồng thời nhìn thấy rõ điều hồ sơ **chưa chứng minh**. Đó là nền tảng để nghiệm thu một ứng dụng Python có trách nhiệm, thay vì gom mọi loại bằng chứng thành một chữ “đạt”.

## Tài liệu tham khảo

- [Python 3.12 — unittest: các khái niệm kiểm thử](https://docs.python.org/3.12/library/unittest.html): tra phân biệt ca kiểm thử, điều kiện chuẩn bị, bộ ca và bộ thực hiện; dùng để đặt đúng tên cho đặc tả kỳ vọng và kết quả.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#recommendations): tra quyền tối thiểu, mặc định từ chối và tính nhất quán của quyết định quyền; bài chỉ dùng làm căn cứ rà soát tài liệu thiết kế.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): tra định nghĩa chỉ tiêu/mục tiêu và lý do phân vị phản ánh phần đuôi khác với trung bình; ngưỡng và nearest-rank trong bài là quy ước của tình huống.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-34r1.pdf): tra mục 3.2.1 về RTO/RPO và mục 3.5.3 về tabletop dựa trên thảo luận, không triển khai thiết bị; dùng để giữ đúng giới hạn của biên bản phục hồi trên giấy.
