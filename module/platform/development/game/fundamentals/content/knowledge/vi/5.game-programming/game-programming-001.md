# Lựa chọn ngôn ngữ, API và mô hình lập trình phù hợp

> Lựa chọn kỹ thuật có ích khi giúp đội ngũ tạo được vòng chơi cần kiểm chứng trên đúng thiết bị, chứ không phải khi tên ngôn ngữ nghe mạnh nhất. Nguyên tắc cốt lõi là chọn cả đường đi từ mã nguồn tới bản chạy, hợp đồng với nền tảng và cách tổ chức trạng thái; không dùng một lựa chọn trong ba lớp ấy để suy ra hai lớp còn lại.

## Mục tiêu học tập

- Phân biệt ngôn ngữ, môi trường thực thi, API, thư viện và engine trong một phương án triển khai game.
- Chuyển yêu cầu trải nghiệm, thiết bị đích và năng lực nhóm thành điều kiện loại và tiêu chí so sánh có bằng chứng.
- Chọn mô hình tổ chức phù hợp cho luật chơi, vòng đời đối tượng và giao tiếp giữa các phần của nguyên mẫu.
- Xây một lát cắt chạy được để kiểm chứng đầu vào, cập nhật luật, hiển thị và đóng gói trước khi mở rộng.
- Giải thích khi nào nên giữ một ngôn ngữ, thêm kiểu dữ liệu hoặc tách một phần tính toán, thay vì viết lại cả dự án.

## 1. Bắt đầu bằng bản chạy cần có, không bắt đầu bằng bảng xếp hạng ngôn ngữ

Câu hỏi “dùng C++, C#, JavaScript hay ngôn ngữ khác?” còn thiếu bối cảnh. Một game lưới để thử trong trình duyệt, một game 3D dùng engine đã chọn và một công cụ xuất dữ liệu màn chơi có những đường triển khai khác nhau. Ngay trong một dự án, mã gameplay, shader, máy chủ và công cụ biên tập cũng có thể phục vụ những yêu cầu khác nhau.

Trước khi chọn, hãy viết một **lát hành vi đầu-cuối**:

> Người thử mở bản dựng trên thiết bị được chỉ định, nhận một thao tác, thấy trạng thái game thay đổi đúng luật, nhận phản hồi và có thể bắt đầu lại.

Lát cắt này buộc nhóm trả lời cả những phần thường bị bỏ quên: đầu vào có hoạt động ngoài Editor không, bản dựng có đóng gói được thư viện cần thiết không, tài nguyên có tải được không, lỗi có được chẩn đoán trên máy người thử không.

### Các ràng buộc cần hỏi trước

| Nhóm câu hỏi | Dữ kiện cần ghi | Vì sao ảnh hưởng lựa chọn |
| --- | --- | --- |
| Nền tảng | Trình duyệt hay ứng dụng cài đặt; máy tính hay điện thoại; thiết bị thử cụ thể | Quyết định runtime, công cụ build, API khả dụng và cách đưa bản chạy tới người thử |
| Tương tác | Theo lượt hay thời gian thực; bàn phím, chạm hay tay cầm; yêu cầu phản hồi nào | Ảnh hưởng lịch cập nhật, xử lý sự kiện, hỗ trợ thiết bị và phép đo |
| Nội dung | 2D/3D, hoạt ảnh, âm thanh, số đối tượng và quy trình tạo asset | Có thể cần công cụ scene, animation hoặc pipeline mà tự xây sẽ tốn công |
| Nhóm | Kỹ năng thực tế, người bảo trì, cách debug, thời gian thử | Một phương án lý thuyết tốt có thể không phù hợp thời hạn của nhóm |
| Tích hợp | Engine hiện có, SDK cần dùng, thư viện, dữ liệu hoặc giao thức phải giữ | Có thể loại phương án không có binding hoặc không đóng gói được |
| Chất lượng | Ngân sách thời gian khung, bộ nhớ, tải xuống, kiểm thử và khả năng tiếp cận | Cần kiểm chứng trên workload và thiết bị đích, không suy từ tên ngôn ngữ |

Không phải câu hỏi nào cũng phải có con số ngay. “Chưa biết thời gian tải trên điện thoại thử” là một mục cần kiểm chứng. Viết “nhanh trên mọi máy” không biến nó thành yêu cầu có thể nghiệm thu.

### Loại trước, chấm điểm sau

Một **điều kiện bắt buộc** là thứ không thể bù bằng điểm mạnh ở tiêu chí khác. Nếu người thử chỉ dùng được một trình duyệt và không cài ứng dụng, phương án không có đường xuất phù hợp phải bị loại hoặc thay đổi yêu cầu. Không cộng điểm “tốc độ cao” để che việc không phát được bản chạy.

Sau khi qua điều kiện bắt buộc, mới so sánh các phương án bằng tiêu chí như thời gian đạt lát cắt, độ rõ khi debug, công cụ tạo nội dung và công sức bảo trì. Mỗi điểm nên có ghi chú bằng chứng hoặc giả định. Một bảng số không có căn cứ chỉ làm sự phỏng đoán trông chính xác hơn.

```mermaid
flowchart TD
    A["Mô tả vòng chơi và người thử"] --> B["Chốt thiết bị và cách phân phối"]
    B --> C["Kiểm tra điều kiện bắt buộc"]
    C -->|"Không đạt"| D["Loại phương án hoặc đổi yêu cầu rõ ràng"]
    C -->|"Đạt"| E["So sánh công cụ và năng lực nhóm"]
    E --> F["Làm lát cắt đầu vào - luật - hiển thị"]
    F --> G["Chạy bản xuất trên thiết bị đích"]
    G --> H["Ghi bằng chứng và rủi ro còn mở"]
    H --> I["Chọn và đặt điều kiện xem xét lại"]
    H -->|"Không đạt gate"| E
```

## 2. Phân biệt các lớp của một lựa chọn kỹ thuật

Một nguyên mẫu viết bằng JavaScript không đồng nghĩa nó phải dùng Canvas. Một game viết bằng C# không tự có vật lý hoặc trình biên tập scene. Một API có tên giống nhau ở hai engine cũng không bảo đảm cùng đơn vị, vòng đời hoặc thứ tự gọi.

| Lớp | Trả lời câu hỏi | Ví dụ và ranh giới |
| --- | --- | --- |
| Ngôn ngữ | Viết dữ liệu và hành vi bằng cú pháp, hệ kiểu nào? | JavaScript, C#, C++; ngôn ngữ không tự xác định nơi game được phát hành |
| Runtime và toolchain | Mã được chuyển thành gì, chạy ở đâu, debug và đóng gói ra sao? | Trình duyệt, môi trường của engine, compiler, công cụ xuất bản dựng |
| API | Mã gọi những thao tác nào của hệ thống bên ngoài? | Vẽ hình, đọc input, phát âm, truy cập asset; phải theo hợp đồng cụ thể |
| Thư viện | Thành phần nào cung cấp một nhóm khả năng? | Thư viện toán, UI hoặc giải mã dữ liệu; cần ghép với phần còn lại |
| Engine | Khung nào quản lý cảnh, tài nguyên, cập nhật và công cụ tác giả? | Có thể đã quy định lifecycle và cách script tham gia vòng chạy |
| Mô hình lập trình | Quyền thay đổi dữ liệu và quan hệ giữa các hành vi được tổ chức ra sao? | Thủ tục, hướng đối tượng, component, xử lý sự kiện, hàm chuyển trạng thái |

Cần đọc **đường thực thi** cùng với danh sách tính năng. Chẳng hạn, TypeScript thêm kiểm tra kiểu vào quy trình phát triển nhưng mã dùng trong trang web thông thường vẫn cần được chuyển thành JavaScript. Kiểu khai báo không thay thế kiểm tra dữ liệu thực sự đến từ tệp lưu hoặc mạng. Đây là khác biệt giữa bảo vệ tại lúc phát triển và bảo vệ ở ranh giới khi chạy.

WebAssembly là một đích biên dịch có thể dùng cho mã từ các ngôn ngữ khác, không phải một engine hay bản thay thế tự động cho JavaScript. Nếu dùng nó trong web, vẫn phải thiết kế cách nối hàm, dữ liệu, bộ nhớ và API trình duyệt. Lợi ích tính toán phải được cân với công sức tích hợp, kích thước bản dựng và chi phí chuyển dữ liệu.

## 3. Đọc các lựa chọn trong hệ sinh thái thực tế

Đừng chọn một ngôn ngữ rồi giả định mọi engine đều hỗ trợ nó ngang nhau. Cần xem tài liệu đúng phiên bản engine, bộ xuất và nền tảng. Những ví dụ sau là các hướng cần khảo sát, không phải xếp hạng phổ quát.

| Bối cảnh | Hướng khảo sát hợp lý | Câu hỏi phải kiểm chứng |
| --- | --- | --- |
| Nguyên mẫu web nhỏ, nhóm biết web | JavaScript hoặc TypeScript, cùng API trình duyệt hay một thư viện phù hợp | Tải và chạy được ở trình duyệt đích chưa; input và tài nguyên hoạt động thế nào? |
| Dự án Godot | GDScript hoặc C#; phần native khi có lý do rõ | Đúng bản Editor, hỗ trợ xuất của ngôn ngữ và phụ thuộc có phù hợp mục tiêu không? |
| Dự án Unity | C# gắn với API runtime và cách tổ chức component của Unity | Mã có lệ thuộc API Editor không; bản Player có chạy và debug được không? |
| Dự án Unreal | C++ trong framework của Unreal, phối hợp công cụ gameplay của engine theo nhu cầu | Nhóm nắm lifecycle, reflection, build và quyền sở hữu đối tượng của engine tới đâu? |
| Công cụ nội bộ | Ngôn ngữ thuận tiện cho xử lý dữ liệu và tự động hóa của nhóm | Kết quả có schema, phiên bản, kiểm tra và tích hợp với pipeline game không? |

Tài liệu Godot trình bày GDScript, C# và khả năng C/C++ qua GDExtension; đó không phải bốn toolchain có hỗ trợ xuất giống hệt nhau. Cần kiểm tra giới hạn của đúng bản dùng trước khi cam kết. Một phần lớn công việc script có thể gọi thuật toán bên trong engine, nên không thể quy toàn bộ tốc độ game cho tốc độ vòng lặp của ngôn ngữ script.

Unity phân biệt API cho thời điểm biên tập với API cho ứng dụng chạy. Một đoạn C# chạy khi nhấn Play trong Editor có thể vẫn gọi chức năng không tồn tại trong Player. Unreal cũng cung cấp framework C++ với quy tắc riêng về đối tượng và công cụ; biết cú pháp C++ chưa đồng nghĩa biết vòng đời của gameplay trong engine.

### Quản lý bộ nhớ và hiệu năng phải gắn với cách sử dụng

Quản lý bộ nhớ là trách nhiệm của cả ngôn ngữ, runtime và API được dùng:

- Mã managed vẫn có thể giữ tham chiếu quá lâu, cấp phát nhiều trong đường nóng hoặc gọi API đồng bộ gây khựng.
- Mã native không tự loại được lỗi vòng đời; engine có thể cung cấp quy tắc sở hữu, con trỏ và tài nguyên cần tuân theo.
- Một hình ảnh quá lớn, nhiều draw call hoặc đường đi tìm kiếm không phù hợp không tự biến mất khi đổi ngôn ngữ.
- “Chạy được” không chứng minh “đạt ngân sách”. Ngược lại, một vi chuẩn nhanh hơn không chứng minh cả trò chơi nhanh hơn.

Ví dụ, nếu mục tiêu giả định của dự án là phần gameplay dùng không quá 2 ms trong khung hình đại diện, hãy đo riêng phần đó trên thiết bị thử và cả thời gian khung tổng. Con số 2 ms ở đây chỉ minh họa cách viết ngân sách, không phải chuẩn chung cho game. Cần có cảnh, số đối tượng và cách lấy mẫu đi kèm.

## 4. Chọn API bằng hợp đồng và vòng đời, không chỉ bằng tên hàm

API là nơi mã của game gặp một hệ thống có quy tắc khác. Hợp đồng của nó bao gồm nhiều hơn kiểu tham số.

### Bảy câu hỏi khi dùng một API mới

1. **Đơn vị và hệ tọa độ là gì?** Điểm ảnh hay đơn vị thế giới; giây hay mili giây; góc theo độ hay radian?
2. **Hàm có thể thất bại bằng cách nào?** Trả `null`, ném lỗi, callback thất bại hay bị chặn bởi quyền/cấu hình?
3. **Kết quả có ngay không?** Tải asset, tạo phòng hoặc yêu cầu âm thanh không nên bị giả định giống một phép cộng số.
4. **Ai sở hữu tài nguyên?** Cần gỡ listener, giải phóng đối tượng, hủy callback hay đóng handle khi rời cảnh không?
5. **Được gọi lúc nào và trên luồng nào?** Phần lớn API engine có điều kiện về ngữ cảnh; không suy ra rằng chuyển vào một worker thread là hợp lệ.
6. **Thứ tự có được bảo đảm không?** Hai callback về theo thứ tự khác nhau có làm trạng thái game thay đổi khác không?
7. **Nền tảng đích có hỗ trợ phần đang dùng không?** Hãy thử khả năng cụ thể, không chỉ kiểm tra tên nền tảng.

Một adapter mỏng nên dịch điều kiện bên ngoài thành dữ liệu mà luật chơi hiểu. Chẳng hạn, phím mũi tên và nút trên màn hình cùng phát lệnh `right`; luật không cần đọc `KeyboardEvent`. Khi đổi phương tiện nhập, không phải viết lại điều kiện nhặt vật phẩm.

### Phân biệt lịch vẽ và lịch luật

Trên web, `requestAnimationFrame` yêu cầu callback trước một lần trình duyệt vẽ lại, không phải lời hứa về số bước gameplay cố định mỗi giây. Callback là một lần; muốn vẽ tiếp phải yêu cầu tiếp. Khi làm chuyển động theo thời gian, phải dùng thời gian thích hợp, không cộng một khoảng đường cố định cho mỗi callback. Tab nền cũng ảnh hưởng lịch gọi.

Nhưng không phải game nào cũng cần luật chạy theo thời gian. Với game lưới theo lượt ở phần ví dụ, một lệnh hợp lệ tạo một bước; lịch vẽ chỉ trình bày trạng thái mới nhất. Do đó không cần thêm `dt` vào luật để làm cho kiến trúc trông giống game hành động.

## 5. Chọn mô hình lập trình theo vấn đề cần kiểm soát

Các mô hình không nhất thiết loại trừ nhau. Có thể dùng object cho một adapter, component trong scene và hàm thuần cho luật. Điều quan trọng là biết **đâu là dữ liệu chuẩn, ai được sửa và trong thứ tự nào**.

| Mô hình hoặc cách tổ chức | Thế mạnh trong hoàn cảnh phù hợp | Rủi ro khi dùng không đúng chỗ |
| --- | --- | --- |
| Thủ tục/hàm tách theo bước | Luồng nhỏ, thuật toán rõ, nguyên mẫu dễ theo dõi | Trạng thái toàn cục bị sửa ở nhiều hàm nếu không đặt ranh giới |
| Hướng đối tượng | Đóng gói dữ liệu và hành vi, thể hiện hợp đồng và vòng đời | Kế thừa sâu khiến thay một hành vi kéo theo nhiều lớp; nhiều object không tự tạo kiến trúc tốt |
| Component | Ghép khả năng theo thành phần, phù hợp nhiều engine | Các component cùng sửa một dữ kiện hoặc phụ thuộc thứ tự ngầm |
| Dữ liệu và hệ thống xử lý | Áp dụng cùng phép biến đổi lên nhiều thực thể, tách dữ liệu khỏi hành vi | Tự xây hạ tầng quá sớm; layout và lịch hệ thống khó hơn nhu cầu nguyên mẫu |
| Sự kiện/thông điệp | Giảm phụ thuộc trực tiếp, nối luật với UI/âm thanh | Không rõ ai sở hữu lệnh, thứ tự và vòng đời; sự kiện cũ tác động cảnh mới |
| Hàm chuyển trạng thái | Kiểm thử luật bằng đầu vào–đầu ra, replay và đối chiếu dễ | Sao chép dữ liệu không có giới hạn hoặc giấu tác dụng phụ trong hàm “thuần” |

**Component không đồng nghĩa với ECS.** Một object có các thành phần gắn trên nó chưa đủ nói rằng dự án có hệ thống entity–component–system định hướng dữ liệu. Khi nghe “dùng ECS”, cần hỏi dữ liệu được lưu ở đâu, hệ thống truy vấn gì, ai xếp lịch và lợi ích đã đo là gì.

**Hướng sự kiện cũng không có nghĩa mọi thứ phải bất đồng bộ.** Hàm luật có thể trả một danh sách sự kiện ngay trong cùng lời gọi; adapter xử lý chúng sau khi trạng thái đã được chốt. Cách này tạo ranh giới mà không cần bus toàn cục hoặc hàng đợi phức tạp.

Một nguyên mẫu chỉ có người chơi, một kiện hàng và một chướng ngại không cần xây hệ thống plugin tổng quát. Tuy nhiên, cũng không nên để màu nút hay vị trí sprite trở thành nguồn chuẩn cho việc đã giao hàng. Ranh giới dữ liệu cần rõ ngay cả khi chương trình còn nhỏ.

## 6. Hồ sơ lựa chọn cho nguyên mẫu “Chuyến thư tám bước”

Đây là tình huống giả định của bài học, không phải đánh giá thị trường công nghệ hay kết quả benchmark.

### Đầu vào và phạm vi

- Nhóm có một người đã biết JavaScript cơ bản và HTML.
- Cần gửi một tệp để người thử mở bằng trình duyệt máy tính có bàn phím; có thêm nút bấm trên màn hình.
- Một bảng lưới 5 × 3, một kiện hàng, một chướng ngại; không vật lý thời gian thực, âm thanh, tài khoản hoặc mạng.
- Cần kiểm chứng: người chơi có hiểu đi tới kiện hàng rồi mang về trạm với năng lượng hữu hạn không?
- Kết quả cần là một màn chơi đầu-cuối, có thắng/thua, giải thích hành động bị chặn và nút chơi lại.

### Quyết định và lý do

| Lớp | Chọn trong bản này | Vì sao | Điều chưa được suy ra |
| --- | --- | --- | --- |
| Ngôn ngữ/runtime | JavaScript trong trình duyệt | Phù hợp kỹ năng sẵn có và không cần bước build cho ví dụ một tệp | Không chứng minh phù hợp cho mọi game hoặc mọi thiết bị |
| API trình bày | Canvas 2D và DOM | Canvas biểu diễn lưới; DOM giữ nút và thông báo bằng chữ | Canvas không tự cung cấp luật, va chạm hoặc nội dung có thể tiếp cận đầy đủ |
| API input | Sự kiện bàn phím và nút HTML | Hai adapter tạo chung một tập lệnh | Chưa hỗ trợ tay cầm hoặc chứng nhận trải nghiệm trên điện thoại |
| Lịch | Luật theo lệnh; vẽ theo yêu cầu | Không tiêu hao năng lượng vì màn hình nhanh/chậm hoặc người chơi chờ lâu | Chưa có mô phỏng thời gian thực |
| Tổ chức | Hàm chuyển trạng thái + adapter trình duyệt | Có thể kiểm thử luật không cần canvas | Không phải framework tổng quát hoặc ECS |

**Điều kiện xem xét lại:** nếu cần nhiều màn với công cụ tác giả, nhóm phải so sánh chi phí tự làm editor với dùng engine. Nếu yêu cầu chuyển sang 3D thời gian thực hoặc cần SDK phân phối riêng, phải làm lại lát cắt đúng nền tảng. Không dùng kết quả nguyên mẫu lưới này để hứa trước rằng toàn bộ kiến trúc sẽ giữ nguyên.

## 7. Ví dụ hoàn chỉnh: ngôn ngữ, API và mô hình cùng tạo một bản chạy

### Luật và thứ tự xử lý

Tọa độ cột `x` từ 0 đến 4; hàng `y` từ 0 đến 2. Trạm ở `(0,0)`, kiện hàng ở `(4,0)`, ô chắn ở `(2,1)`. Bắt đầu tại trạm với 8 năng lượng.

- Mỗi lệnh di chuyển hợp lệ đi đúng một ô và tiêu 1 năng lượng.
- Ra ngoài hoặc đi vào ô chắn bị từ chối, không mất năng lượng.
- Đi tới kiện hàng thì tự nhặt; sau đó kiện không còn nằm trên bảng.
- Mang kiện về trạm thì thắng, kể cả khi bước đó làm năng lượng bằng 0.
- Nếu chưa thắng mà năng lượng về 0, ván thua.
- Ván kết thúc không nhận thêm lệnh di chuyển; chơi lại tạo trạng thái mới.

Đường đi `right × 4`, rồi `left × 4` thắng ở bước thứ tám. Rẽ xuống tạo thêm quãng đường, nên với cấu hình 8 năng lượng sẽ không đủ cho hành trình mang kiện về. Đây là thiết kế hẹp để kiểm chứng API và mô hình, không phải một màn có nhiều chiến thuật đã được cân bằng.

### Tệp HTML tự chứa

Lưu đoạn dưới thành `chuyen-thu.html` và mở trong trình duyệt. Không cần tài nguyên ngoài hoặc thư viện. Phần `<script>` chia rõ lõi luật trước dòng `// Browser adapter`; có thể kiểm tra lõi mà không tạo canvas.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chuyến thư tám bước</title>
<style>
  body { font: 1rem/1.55 system-ui, sans-serif; max-width: 42rem;
         padding: 1rem; margin: auto; color: #152536; background: #f5f8fb; }
  canvas { width: min(100%, 30rem); height: auto; display: block;
           border: 2px solid #284560; background: white; }
  canvas:focus { outline: 3px solid #a14a00; outline-offset: 3px; }
  button { font: inherit; padding: .6rem .9rem; margin: .2rem;
           min-height: 2.8rem; cursor: pointer; }
  #message { min-height: 3rem; }
</style>
</head>
<body>
<h1>Chuyến thư tám bước</h1>
<p id="guide">Nhặt K ở (4,0), mang về N ở (0,0). P là người chơi;
B là ô chắn (2,1). Chọn bảng rồi nhấn mũi tên, hoặc dùng nút.
Mỗi lần nhấn hợp lệ đi một ô; giữ phím không tự lặp.</p>
<canvas id="board" width="480" height="288" tabindex="0"
        aria-label="Bảng chuyến thư, 5 cột và 3 hàng" aria-describedby="guide status">
  Bảng 5 cột, 3 hàng. Dùng nút bên dưới và đọc trạng thái bằng chữ.
</canvas>
<p id="status"></p>
<div aria-label="Điều khiển chuyến thư">
  <button type="button" data-action="up">Lên</button>
  <button type="button" data-action="left">Trái</button>
  <button type="button" data-action="down">Xuống</button>
  <button type="button" data-action="right">Phải</button>
  <button type="button" data-action="restart">Chơi lại</button>
</div>
<p id="message" role="status" aria-live="polite"></p>
<script>
"use strict";

// Core: chỉ nhận dữ liệu và lệnh, không đọc DOM hay đồng hồ.
const BOARD = Object.freeze({ width: 5, height: 3 });
const MOVES = Object.freeze({
  up: Object.freeze([0, -1]), down: Object.freeze([0, 1]),
  left: Object.freeze([-1, 0]), right: Object.freeze([1, 0])
});
function initialState() {
  return { x: 0, y: 0, energy: 8, carrying: false, phase: "playing" };
}
function transition(state, action) {
  if (action === "restart") {
    return { state: initialState(), events: ["Restarted"] };
  }
  if (!Object.hasOwn(MOVES, action)) {
    return { state, events: ["UnknownAction"] };
  }
  if (state.phase !== "playing") {
    return { state, events: ["SessionClosed"] };
  }
  const [dx, dy] = MOVES[action];
  const x = state.x + dx, y = state.y + dy;
  if (x < 0 || x >= BOARD.width || y < 0 || y >= BOARD.height) {
    return { state, events: ["OutsideBoard"] };
  }
  if (x === 2 && y === 1) {
    return { state, events: ["BlockedCell"] };
  }
  const next = { ...state, x, y, energy: state.energy - 1 };
  const events = ["Moved"];
  if (!state.carrying && x === 4 && y === 0) {
    next.carrying = true;
    events.push("ParcelPicked");
  }
  if (next.carrying && x === 0 && y === 0) {
    next.phase = "won";
    events.push("Delivered");
  } else if (next.energy === 0) {
    next.phase = "lost";
    events.push("EnergyEmpty");
  }
  return { state: next, events };
}

// Browser adapter: dịch API input, quản lý trạng thái và trình bày kết quả.
const board = document.getElementById("board");
const status = document.getElementById("status");
const message = document.getElementById("message");
const ctx = board.getContext("2d");
const buttons = [...document.querySelectorAll("button[data-action]")];
const TEXT = Object.freeze({
  Restarted: "Ván mới: đi tới kiện hàng rồi quay về trạm.",
  UnknownAction: "Lệnh không được nhận diện; trạng thái giữ nguyên.",
  SessionClosed: "Ván đã kết thúc. Chọn Chơi lại để bắt đầu ván mới.",
  OutsideBoard: "Ngoài bảng; không di chuyển và không mất năng lượng.",
  BlockedCell: "Ô B bị chắn; không di chuyển và không mất năng lượng.",
  Moved: "Đã đi một ô và dùng một năng lượng.",
  ParcelPicked: "Đã nhặt kiện K. Mang kiện về trạm N.",
  Delivered: "Đã giao kiện. Bạn thắng, kể cả khi vừa hết năng lượng.",
  EnergyEmpty: "Hết năng lượng trước khi giao kiện. Chọn Chơi lại."
});
let state = initialState();
let pendingFrame = null;

function render() {
  if (!ctx) return;
  const cell = 96;
  ctx.clearRect(0, 0, board.width, board.height);
  ctx.font = "24px system-ui";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (let y = 0; y < BOARD.height; y++) {
    for (let x = 0; x < BOARD.width; x++) {
      ctx.fillStyle = x === 2 && y === 1 ? "#ccd5df" : "#ffffff";
      ctx.fillRect(x * cell, y * cell, cell, cell);
      ctx.strokeStyle = "#61758a";
      ctx.strokeRect(x * cell, y * cell, cell, cell);
      let label = x === 0 && y === 0 ? "N" : "";
      if (x === 2 && y === 1) label = "B";
      if (!state.carrying && x === 4 && y === 0) label = "K";
      if (state.x === x && state.y === y) label = label ? label + "/P" : "P";
      ctx.fillStyle = "#152536";
      ctx.fillText(label, (x + .5) * cell, (y + .5) * cell);
    }
  }
}
function scheduleDraw() {
  if (pendingFrame !== null || !ctx) return;
  pendingFrame = requestAnimationFrame(() => {
    pendingFrame = null;
    render();
  });
}
function present(events) {
  const phaseLabel = { playing: "Đang chơi", won: "Đã thắng", lost: "Đã thua" };
  status.textContent = `Vị trí (${state.x},${state.y}); năng lượng ${state.energy}; ` +
    `kiện: ${state.phase === "won" ? "đã giao" : state.carrying ? "đang mang" : "ở (4,0)"}; ` +
    `${phaseLabel[state.phase]}.`;
  const last = events[events.length - 1];
  message.textContent = TEXT[last] || "Sẵn sàng.";
  scheduleDraw();
}
function dispatch(action) {
  const result = transition(state, action);
  state = result.state;
  present(result.events);
}
for (const button of buttons) {
  button.addEventListener("click", () => dispatch(button.dataset.action));
}
const keyActions = Object.freeze({
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right"
});
board.addEventListener("keydown", (event) => {
  if (!Object.hasOwn(keyActions, event.key) || event.altKey || event.ctrlKey ||
      event.metaKey) return;
  event.preventDefault();
  if (!event.repeat) dispatch(keyActions[event.key]);
});
if (!ctx) {
  board.textContent = "Canvas không khả dụng. Dùng các nút và đọc trạng thái bên dưới.";
}
present(["Restarted"]);
</script>
</body>
</html>
```

### Đọc kiến trúc của sản phẩm mẫu

**Một: chọn API theo trách nhiệm.** Canvas chỉ vẽ; DOM giữ nút và thông báo. Không dùng màu ô để quyết định có kiện hay không. Nếu Canvas không cung cấp context, lõi và nút vẫn chạy với thông tin bằng chữ, dù không còn biểu diễn lưới bằng hình. Cần thử khả năng tiếp cận thực tế trước khi coi đây là giao diện hoàn thiện.

**Hai: tập lệnh độc lập với thiết bị.** Cả phím và nút đi vào `dispatch("right")`. Không có hai bộ luật riêng cho bàn phím và nút. Adapter bàn phím chỉ chặn mũi tên khi canvas đang nhận sự kiện; không chiếm toàn bộ bàn phím của trang. `repeat` bị bỏ qua để mỗi lần nhấn vật lý tạo một lượt theo quy ước bài.

**Ba: quyền sửa trạng thái tập trung.** `transition` tạo dữ liệu kế tiếp, không gọi `document` hay sửa object đầu vào. Adapter thay tham chiếu `state` sau khi nhận kết quả. Hành động bị từ chối trả lại cùng trạng thái cùng một lý do, không trừ năng lượng rồi cố hoàn lại.

**Bốn: thứ tự luật được viết rõ.** Sau bước hợp lệ, hệ thống nhặt kiện, xét giao hàng rồi mới xét hết năng lượng. Đổi vị trí hai nhánh cuối có thể biến chiến thắng bước cuối thành thất bại. Đây là quyết định của game, không phải đặc tính của JavaScript hoặc Canvas.

**Năm: lịch vẽ không điều khiển luật.** `scheduleDraw` gộp các yêu cầu vẽ đang chờ. Nếu nhiều lệnh xảy ra trước một lần vẽ, luật vẫn xử lý đủ từng lệnh và canvas trình bày trạng thái mới nhất. Không hứa người chơi nhìn thấy một khung hình cho từng bước quá nhanh; nếu đó là yêu cầu trải nghiệm, phải thêm hàng đợi trình bày và chính sách nhận lệnh thích hợp.

### Dấu vết nghiệm thu tối thiểu

| Ca | Thao tác/đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Bắt đầu | Mở trang hoặc Chơi lại | `(0,0)`, 8 năng lượng, chưa mang kiện, `playing` |
| Biên | Từ đầu nhấn Trái | Giữ nguyên dữ liệu; thông báo ngoài bảng |
| Chướng ngại | Phải, Xuống, Phải | Dừng ở `(1,1)`, còn 6 năng lượng; lệnh Phải cuối bị chặn |
| Nhặt | Chơi lại, Phải bốn lần | `(4,0)`, còn 4, mang kiện, chưa kết thúc |
| Thắng cuối ngân sách | Sau ca nhặt, Trái bốn lần | `(0,0)`, còn 0, `won`, chỉ một sự kiện giao hàng |
| Hết năng lượng | Chơi lại; Lên bị chặn; Phải rồi Trái lặp bốn cặp | `(0,0)`, còn 0, chưa có kiện, `lost` |
| Sau kết thúc | Gửi thêm lệnh Phải | Dữ liệu không đổi; yêu cầu chơi lại |
| Input khác | Gửi `teleport` vào lõi | Trạng thái không đổi, `UnknownAction` |
| Đổi nhịp hiển thị | Trì hoãn callback vẽ rồi gửi đường thắng | Luật vẫn thắng đúng tám bước; vẽ sau không tự tạo thêm lượt |

Lõi giả định `state` được tạo từ `initialState` và các chuyển hợp lệ. Nó **chưa phải bộ kiểm tra bản lưu không đáng tin**. Nếu thêm nhập JSON, cần kiểm tra schema, miền tọa độ, năng lượng và tính nhất quán trước khi cho dữ liệu vào lõi; không coi TypeScript hoặc `Object.freeze` là cơ chế thay thế cho việc đó.

## 8. Mở rộng lựa chọn mà không viết lại vì cảm giác

Khi nguyên mẫu lớn lên, nên thay một ranh giới có mục đích, không thay toàn bộ cùng lúc.

### Thêm TypeScript khi cần hợp đồng rõ hơn

Có thể mô tả trạng thái, kiểu lệnh và kết quả bằng kiểu dữ liệu, rồi đưa kiểm tra kiểu vào build. Nhưng vẫn phải kiểm tra tệp lưu hoặc phản hồi mạng khi chạy. Hãy ghi cả công sức thiết lập toolchain, cách build trên máy sạch và cơ chế phát hiện lỗi trong CI; “thêm kiểu” không chỉ là đổi đuôi tệp.

### Chuyển sang engine khi nhu cầu công cụ vượt lợi ích của bản thuần

Nếu cần nhiều màn, prefab, animation hoặc quy trình nghệ sĩ tự biên tập, công cụ tác giả có thể quan trọng hơn cú pháp quen thuộc. Thử một màn đại diện, xuất bản chạy, sửa một tham số rồi đo thời gian từ thay đổi tới lần chơi lại. Giữ bảng luật và các ca kiểm thử để đối chiếu khi viết adapter mới; không giả định có thể chép nguyên mã API sang engine.

### Tách phần tính toán sau khi có phép đo

Nếu profiling chỉ ra một thuật toán tiêu phần đáng kể ngân sách, thử cải thiện dữ liệu, thuật toán và số lần gọi trước. Nếu vẫn cần một phần native hoặc WebAssembly, định nghĩa đầu vào/đầu ra thô, đơn vị, quyền sở hữu bộ nhớ và cách báo lỗi. Đo cả chi phí chuyển dữ liệu và tổng thời gian, không chỉ hàm bên trong module mới.

Làm nhiều ngôn ngữ sớm làm tăng bề mặt build, binding, debug và kiểm thử. Đó có thể là chi phí hợp lý cho một nhu cầu cụ thể, nhưng không phải phần thưởng mặc định cho dự án nhỏ.

## Lỗi thường gặp và cách sửa

| Cách nghĩ hoặc cách làm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| “Ngôn ngữ có benchmark nhanh nhất sẽ làm game nhanh nhất” | Bỏ qua thuật toán, asset, GPU, I/O và chi phí API | Chọn cảnh đại diện, đo từng phần cùng tổng khung; thử thay đổi nhỏ có đối chứng |
| Chọn theo máy phát triển mà chưa xuất bản dựng | SDK hoặc chức năng chạy trong Editor nhưng thất bại trên thiết bị đích | Đặt gate bản xuất ngay trong lát cắt đầu tiên |
| Coi API Editor giống API runtime | Có chức năng không tồn tại trong bản người chơi | Tách mã tác giả và mã chạy, kiểm tra bản phát độc lập |
| Có cả component, event bus và ECS chỉ vì muốn “kiến trúc tốt” | Thêm vòng đời và thứ tự ngầm trước khi có nhu cầu | Chọn nguồn chuẩn, luồng lệnh và trách nhiệm tối thiểu cho vòng chơi hiện tại |
| Để callback hiệu ứng sửa điểm hoặc năng lượng | Bỏ/đổi renderer có thể làm luật chạy khác | Chốt luật trước, trả sự kiện để hệ trình bày phản ứng |
| Thêm ngôn ngữ thứ hai nhưng không thử đường build sạch | Lỗi binding, ABI, dữ liệu và phiên bản khó tái hiện | Tạo một tích hợp nhỏ có kiểm thử, ghi toolchain và điều kiện đóng gói |

## Bài thực hành

### Bài 1. Chọn phương án cho đúng gate

Một nhóm hai người đã biết C#, chưa biết lập trình web. Trong hai ngày họ cần nguyên mẫu 2D chạy trên máy tính Windows của ba người thử; người thử được phép cài hoặc mở bản chạy, không bắt buộc trình duyệt. Có một dự án Unity sẵn, đã xuất được màn trống. Phương án A tiếp tục C# trong dự án đó; B tự xây bằng JavaScript và Canvas. Chưa có số liệu về thời gian tải hay hiệu năng của bản gameplay.

Nộp: ba điều kiện bắt buộc, ba tiêu chí so sánh sau gate, một phương án ưu tiên có lý do và hai bằng chứng phải lấy trước khi chốt. Không được kết luận phương án nào có FPS cao hơn chỉ từ tên ngôn ngữ.

### Bài 2. Đọc ranh giới trong nguyên mẫu

Từ ván mới của “Chuyến thư tám bước”, gửi `left`, `right`, `down`, `right`, rồi `restart`. Nộp bảng sau từng lệnh gồm vị trí, năng lượng, phase và sự kiện cuối. Chỉ rõ câu nào thuộc luật, câu nào thuộc adapter:

- “Ô `(2,1)` không cho đi vào.”
- “Nhấn ArrowRight phát lệnh `right`.”
- “Thông báo năng lượng được ghi vào phần tử `status`.”
- “Giao hàng trên bước hết năng lượng vẫn thắng.”

### Bài 3. Không đổi luật theo tốc độ màn hình

Nhóm sửa game lưới thành cách: trong mỗi callback `requestAnimationFrame`, nếu phím Phải đang giữ thì gọi `dispatch("right")`. Người A dùng màn hình có nhiều lần vẽ hơn người B trong cùng khoảng thời gian; giả sử hai người giữ phím và trình duyệt gọi callback bình thường trong tab đang nhìn thấy.

Nộp: giải thích vì sao số lượt có thể khác; một chính sách input phù hợp để giữ game theo lượt; một phép thử không cần đo FPS; một điều phải thiết kế lại nếu chuyển game sang di chuyển liên tục. Không chỉ thay lịch gọi bằng một số cố định rồi cho rằng mọi vấn đề đã được giải quyết.

### Bài 4. Bảo vệ ranh giới dữ liệu khi đổi cách trình bày

Một nhóm đã biết JavaScript cần nguyên mẫu web theo lượt “Bật hai đèn”; chưa cần engine. Trạng thái gồm hai cờ `left`, `right`, số lượt `remaining` và `phase`. Bắt đầu hai đèn tắt, còn 3 lượt. Lệnh `left` hoặc `right` đảo đúng đèn đó, tiêu 1 lượt. Sau lệnh hợp lệ, cả hai đèn bật thì thắng; nếu chưa thắng và còn 0 lượt thì thua. Đã kết thúc thì từ chối lệnh bật/tắt. Nút HTML và bàn phím phải gọi chung luật.

Nhóm muốn nhập bản lưu JSON phiên bản 1. Hợp đồng nhận dữ liệu của bài: object có đúng sáu field `version`, `left`, `right`, `remaining`, `phase` và `game`; `version === 1`, `game === "two-lights"`, hai cờ phải là boolean, `remaining` là số nguyên từ 0 đến 3. `phase` thuộc `playing/won/lost`. `playing` cần còn lượt và chưa bật cả hai; `won` cần cả hai đèn bật; `lost` cần hết lượt và chưa bật cả hai. Đây là kiểm tra kiểu, miền và sự nhất quán theo hợp đồng nhập, chưa chứng minh mọi bản lưu đã đi qua một lịch sử hợp lệ.

Bản mẫu hợp lệ:
```json
{"version":1,"game":"two-lights","left":true,"right":false,"remaining":2,"phase":"playing"}
```

Đầu ra cần nộp:
1. Chọn giữ JavaScript hay thêm TypeScript, nêu chi phí và phần bảo vệ không được suy ra từ lựa chọn ấy.
2. Chia trách nhiệm thành adapter nhập JSON, kiểm tra dữ liệu khi chạy, lõi luật và adapter trình bày. Nêu bước nào được thay trạng thái đang chơi; nhập lỗi phải giữ nguyên ván.
3. Viết bảng ít nhất sáu ca, phủ JSON sai cú pháp, sai kiểu, ngoài miền, trạng thái mâu thuẫn, nhập hợp lệ và lệnh sau kết thúc.
4. Chốt cách chạy khi Canvas không tạo được context và một gate phải thử trên trình duyệt đích trước khi mở rộng. Không biến mất hình ảnh thành tự động thắng, thua hay cộng lượt.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Điều kiện bắt buộc có thể là xuất bản Windows chạy độc lập, nhận đúng phương tiện điều khiển và hoàn tất được một vòng thắng/thua/chơi lại trên máy người thử. Tiêu chí sau gate: thời gian tích hợp gameplay, khả năng debug bản xuất, công sức sửa và bàn giao. A là ưu tiên hợp lý với dữ kiện đã cho vì nhóm có kỹ năng và một đường xuất chạy được; chưa đủ căn cứ để tuyên bố A nhanh hơn về hiệu năng. Cần thử gameplay đại diện trên máy đích và chứng minh có thể chỉnh luật rồi tái xuất trong quỹ thời gian. Việc B phù hợp cho ví dụ trong bài không làm nó thắng trong bối cảnh mới.

**Bài 2.**

| Lệnh | Vị trí | Năng lượng | Phase | Sự kiện cuối |
| --- | --- | --- | --- | --- |
| `left` | `(0,0)` | 8 | `playing` | `OutsideBoard` |
| `right` | `(1,0)` | 7 | `playing` | `Moved` |
| `down` | `(1,1)` | 6 | `playing` | `Moved` |
| `right` | `(1,1)` | 6 | `playing` | `BlockedCell` |
| `restart` | `(0,0)` | 8 | `playing` | `Restarted` |

Ô chắn và ưu tiên thắng thuộc luật. Ánh xạ phím và cập nhật DOM thuộc adapter. Hai adapter có thể gọi cùng `transition`; thay DOM bằng engine không được làm ô chắn tự trở thành đi được.

**Bài 3.** Mỗi callback tạo một lượt làm số lượt phụ thuộc lịch trình bày; giữ phím không còn mang cùng ý nghĩa giữa các lần chạy. Có thể giữ quy ước một lần nhấn không lặp tạo một lệnh, hoặc định nghĩa bộ đệm lệnh có xác nhận rõ cho từng lượt. Phép thử: dùng cùng danh sách bốn lệnh, cho renderer vẽ ngay trong lần A và chỉ vẽ sau khi xử lý cả bốn ở lần B; trạng thái luật cuối phải giống nhau. Nếu chuyển sang liên tục, cần định nghĩa tốc độ theo đơn vị/giây, bước mô phỏng, xử lý khoảng ngắt, va chạm và cách lấy mẫu input. Chỉ đổi callback không đủ.


**Bài 4.** Có thể giữ JavaScript cho lát cắt này vì nhóm đã biết nó và chưa có bằng chứng rằng thêm toolchain giải quyết rủi ro lớn nhất. Nếu chọn TypeScript, cần đưa bước kiểm tra kiểu, build và bản xuất vào quy trình. Cả hai lựa chọn đều phải kiểm tra JSON khi chạy: khai báo kiểu hoặc ép kiểu không làm chuỗi `"2"` trở thành số nguyên hợp lệ.

Đường nhận bản lưu: đọc chuỗi → thử parse, bắt lỗi → kiểm tra object không phải `null` hay mảng và đúng tập field → kiểm tra phiên bản/tên game, kiểu và miền → kiểm tra quan hệ giữa phase, lượt và đèn → tạo object mới từ các giá trị đã chấp nhận → thay trạng thái một lần → trình bày. Không sửa từng field trực tiếp lên ván hiện hành khi còn đang kiểm tra. Lõi luật chỉ nhận trạng thái hợp lệ cùng lệnh đã chuẩn hóa; Canvas/DOM chỉ đọc kết quả.

| Ca độc lập | Dữ kiện | Kết quả và lý do |
| --- | --- | --- |
| Sai cú pháp | Chuỗi `{"version":` | Từ chối, giữ ván cũ; parse chưa tạo được dữ liệu |
| Sai kiểu | Bản mẫu nhưng `remaining: "2"` | Từ chối, không tự ép kiểu; hợp đồng đòi số nguyên |
| Ngoài miền | Bản mẫu nhưng `remaining: -1` | Từ chối trước khi cập nhật vì dưới giới hạn |
| Mâu thuẫn | Bản mẫu nhưng `phase: "won"` | Từ chối vì đèn phải còn tắt |
| Hết lượt mà còn chơi | Hai đèn tắt, `remaining: 0`, `phase: "playing"`, đủ field khác | Từ chối; không thể tiếp tục theo hợp đồng nhập |
| Nhập hợp lệ | Bản JSON mẫu | Nhận toàn bộ: trái bật, phải tắt, còn 2, đang chơi |
| Lệnh kế tiếp | Sau bản mẫu, gửi `right` | Hai đèn bật, còn 1, `won`; thắng được chốt sau khi trừ một lượt |
| Sau kết thúc | Sau ca trên, gửi `left` | Từ chối và giữ trạng thái thắng; không đảo đèn hoặc trừ lượt |
| Phiên bản khác | Bản mẫu nhưng `version: 2` | Từ chối với lý do phiên bản chưa được hỗ trợ; không đoán cấu trúc |

Nếu Canvas không có context, giữ nút và mô tả bằng chữ cho từng đèn, lượt và kết quả; thông báo mất bản vẽ là giới hạn trình bày, không là sự kiện luật. Gate tối thiểu: trên trình duyệt đích, mở bản xuất, nhập được bản mẫu và một bản sai, hoàn tất thắng/thua/chơi lại bằng input đã chọn, rồi ép đường Canvas thất bại để đối chiếu cùng trạng thái luật. Cần thử khả năng sử dụng của bản chữ thật, không chỉ kiểm tra rằng trang không ném lỗi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nói “chọn C#” chưa đủ xác định API, engine và đường phát hành của game?
2. TypeScript có thay thế được việc kiểm tra bản lưu JSON từ ngoài chương trình không? Vì sao?
3. Một phương án chưa xuất được bản chạy trên thiết bị bắt buộc có thể được cứu bằng điểm benchmark cao không?
4. Vì sao hai adapter bàn phím và nút bấm không nên tự chứa hai bản sao của luật nhặt kiện?
5. `requestAnimationFrame` cung cấp lịch trình bày; điều gì có thể sai nếu coi một callback là một lượt gameplay?
6. Có component và một event bus đã đủ để gọi kiến trúc là ECS hay chưa? Cần hỏi thêm điều gì trước khi chọn?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Ngôn ngữ quyết định cách viết mã, còn API và runtime cung cấp hợp đồng thực thi, engine tổ chức công cụ/vòng đời, và bộ xuất đưa game tới thiết bị. Cùng C# trong hai môi trường có thể có API và yêu cầu đóng gói khác nhau, nên phải kiểm tra cả chuỗi.
2. Không. Kiểu tĩnh giúp phát hiện nhiều lỗi trong phần mã được kiểm tra, nhưng dữ liệu nhận khi chạy vẫn có thể sai kiểu, miền hoặc quan hệ. Cần kiểm tra tại ranh giới trước khi đưa dữ liệu vào lõi; ép kiểu không tạo bằng chứng hợp lệ.
3. Không nếu yêu cầu thiết bị vẫn là điều kiện bắt buộc. Benchmark là tiêu chí sau gate, không bù được việc người thử không mở được game. Nhóm phải sửa phương án hoặc công khai thay đổi yêu cầu.
4. Hai bản sao dễ lệch thứ tự, chi phí hoặc điều kiện thắng. Adapter nên chỉ dịch input thành lệnh chung; một lõi luật xác nhận kết quả rồi cả hai cách điều khiển trình bày cùng trạng thái.
5. Số lượt có thể phụ thuộc số callback, tab đang hiển thị và thiết bị. Với game theo lượt, lệnh xác định bước luật; với game liên tục cần chính sách thời gian/mô phỏng rõ, không đồng nhất khung hiển thị với luật.
6. Chưa. Cần xác định entity được định danh thế nào, dữ liệu component ở đâu, system truy vấn và cập nhật ra sao, ai xếp lịch, và lợi ích nào đáng công sức. Tên mẫu kiến trúc không thay cho nguồn chuẩn và thứ tự cập nhật.

</details>

## Checklist nghiệm thu lựa chọn kỹ thuật

- [ ] Ghi rõ thiết bị, cách phân phối và ít nhất một vòng thắng/thua/chơi lại cần chạy.
- [ ] Tách điều kiện bắt buộc khỏi tiêu chí có thể đánh đổi; không chấm điểm để che gate chưa đạt.
- [ ] Xác định ngôn ngữ, runtime/toolchain, API và engine nếu có bằng các vai trò riêng.
- [ ] Kiểm tra tài liệu và giới hạn bộ xuất của đúng phiên bản đang dùng.
- [ ] Ghi đơn vị, thời điểm gọi, kiểu thất bại và trách nhiệm giải phóng của API liên quan.
- [ ] Chỉ định nguồn trạng thái chuẩn và nơi duy nhất chấp nhận lệnh làm đổi trạng thái.
- [ ] Cho nhiều adapter input đi qua cùng luật, không sao chép điều kiện thắng hay chi phí.
- [ ] Đối chiếu kết quả luật khi thay nhịp vẽ hoặc khi renderer không khả dụng.
- [ ] Kiểm tra dữ liệu tệp/mạng tại lúc chạy trước khi thay ván hiện hành.
- [ ] Chạy lát cắt bản xuất trên thiết bị đích và ghi phần chưa được kiểm chứng, không suy hiệu năng từ ngôn ngữ.
- [ ] Ghi giả định, rủi ro còn mở và điều kiện khiến nhóm cần xem xét lại lựa chọn.

## Ghi nhớ khi chốt phương án

Một lựa chọn tốt cần giải thích được bằng chuỗi: **vòng chơi cần có → nền tảng và gate → ngôn ngữ/runtime → API → mô hình dữ liệu và quyền cập nhật → bằng chứng bản chạy**. Không cần chọn công nghệ mạnh nhất trên mọi trục; cần chọn một đường đi đủ rõ, đủ khả thi và có thể kiểm chứng cho phạm vi hiện tại.

Giữ hồ sơ quyết định ngắn cùng lát cắt có thể chạy lại. Khi yêu cầu đổi, hãy hỏi ràng buộc nào đã thay đổi và phần nào của bằng chứng cũ còn dùng được. Đó là cách tiến hóa dự án mà không biến mỗi vấn đề nhỏ thành một cuộc viết lại toàn bộ.

## Tài liệu tham khảo

- [Godot Engine — Scripting languages](https://docs.godotengine.org/en/stable/getting_started/step_by_step/scripting_languages.html): đối chiếu các hướng ngôn ngữ, tích hợp với engine và giới hạn theo bản xuất; đọc đúng phiên bản đang dùng trước khi cam kết nền tảng.
- [Unity — Introduction to programming in Unity, 6000.0](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/get-started/intro-to): tra vai trò của C#, API Editor và runtime, cùng bối cảnh thực thi của script; không áp dụng thông tin phiên bản này mặc định cho mọi bản Unity.
- [Epic Games — Programming with C++ in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/programming-with-cplusplus-in-unreal-engine): tra framework gameplay, reflection và các khái niệm C++ riêng của Unreal để phân biệt biết ngôn ngữ với biết engine.
- [TypeScript Handbook — TypeScript for the New Programmer](https://www.typescriptlang.org/docs/handbook/typescript-from-scratch.html): tìm hiểu kiểm tra kiểu tĩnh và quan hệ với JavaScript; dùng để xác định phần bảo vệ nào thuộc toolchain phát triển.
- [MDN — CanvasRenderingContext2D](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D): tham chiếu API vẽ hình, chữ và bề mặt canvas dùng trong adapter của ví dụ, không phải thư viện luật chơi.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra lịch callback vẽ, tính một lần và timestamp để tránh đồng nhất lịch hiển thị với bước gameplay.
- [MDN — WebAssembly concepts](https://developer.mozilla.org/en-US/docs/WebAssembly/Guides/Concepts): phân biệt đích biên dịch với JavaScript và Web APIs; đọc trước khi cân nhắc một module tính toán khác ngôn ngữ trong game web.
