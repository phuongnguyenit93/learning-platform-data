# Phối hợp phóng đại, tương phản cao và cỡ chữ để kiểm tra giao diện trên màn hình nhỏ

Một giao diện có thể trông rõ ở cấu hình mặc định nhưng mất nhãn, che nút hoặc làm người dùng lạc vị trí khi họ cần chữ lớn và kính phóng đại. Trên máy trạm Ubuntu, kiểm tra khả năng tiếp cận phải đi cùng kiểm tra khả năng hoàn thành tác vụ, không chỉ kiểm tra ảnh chụp có đẹp hay không.

Bài này thuộc phạm vi quản trị máy trạm của **OPERATING_SYSTEM_LINUX**: dùng Ubuntu Desktop làm môi trường thực hành, thay đổi có kiểm soát các thiết lập trong phiên người dùng, quan sát lỗi và khôi phục cấu hình. Không cần quyền root, cài thêm gói, sửa nhân Linux hay thay cấu hình máy chủ.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt phóng đại màn hình, tăng cỡ chữ, tỷ lệ hiển thị và zoom trong ứng dụng.
- Kiểm tra riêng từng thiết lập rồi kiểm tra các tổ hợp để xác định nguyên nhân.
- Phân biệt nội dung bị mất thật với nội dung chỉ đang nằm ngoài vùng kính phóng đại.
- Lập báo cáo lỗi có thể tái hiện trên một máy trạm khác.

Hướng dẫn áp dụng cho Ubuntu Desktop dùng GNOME. Tên mục và cách bố trí Settings có thể khác giữa các bản Ubuntu hoặc ngôn ngữ giao diện; các nhãn tiếng Anh bên dưới giúp tìm đúng chức năng. Không áp dụng nguyên xi cho KDE, Xfce hoặc Ubuntu Server không có môi trường đồ họa.

Đây là một phép kiểm tra thực hành có giới hạn. Kết quả tốt không chứng minh giao diện tiếp cận được với mọi người, cũng không thay thế trải nghiệm của người dùng công nghệ hỗ trợ.

## 2. Hiểu đúng các lớp phóng to

| Lớp điều chỉnh | Câu hỏi cần trả lời khi kiểm tra | Không được nhầm với |
|---|---|---|
| **Large Text** của môi trường desktop | Chữ lớn hơn có khiến nhãn hoặc điều khiển thiếu chỗ không? | Phóng to mọi điểm ảnh của cả màn hình |
| **High Contrast** | Có nhận ra nhãn, ranh giới, lựa chọn và trạng thái không? | Tăng độ sáng đèn nền |
| **Desktop Zoom** | Người dùng có tìm và theo dõi được vùng đang thao tác không? | Ứng dụng tự bố trí lại nội dung |
| **Display Scale** trong Displays | Toàn bộ giao diện có kích thước phù hợp với mật độ màn hình không? | Chỉ thay cỡ chữ |
| Zoom của trình duyệt hoặc ứng dụng | Nội dung bên trong ứng dụng phản ứng thế nào? | Một thiết lập có hiệu lực giống nhau ở mọi ứng dụng |

Ubuntu mô tả **Large Text** là tăng tỷ lệ chữ lên **1,2 lần**. Không nên hiểu điều này là mọi vùng nội dung của mọi ứng dụng đều tăng đúng như nhau: hãy quan sát ứng dụng thực tế và ghi riêng cỡ chữ hoặc zoom mà ứng dụng tự quản lý. [Tài liệu Ubuntu về cỡ chữ](https://ubuntu.com/desktop/docs/en/latest/how-to/accessibility/change-text-size-on-the-screen/).

**High Contrast** thay đổi cách thể hiện những phần giao diện được hỗ trợ, không phải độ sáng toàn màn hình. Một ứng dụng tự vẽ giao diện có thể phản ứng khác ứng dụng dùng thành phần giao diện desktop. Vì vậy, kiểm tra chính ứng dụng đích thay vì suy ra từ việc Settings đã đổi màu. [Tài liệu Ubuntu về tương phản](https://help.ubuntu.com/stable/ubuntu-help/a11y-contrast.html.en).

**Desktop Zoom** giống kính phóng đại: chỉ một phần màn hình có thể nằm trong vùng nhìn hiện tại; nó không yêu cầu ứng dụng tự xuống dòng. Tài liệu Ubuntu cho phép điều chỉnh hệ số phóng đại, cách theo dõi chuột và vị trí vùng phóng đại. [Tài liệu Ubuntu về phóng đại](https://help.ubuntu.com/stable/ubuntu-help/a11y-mag.html.en).

**Display Scale** điều chỉnh kích thước các đối tượng để phù hợp mật độ màn hình. Giữ nó cố định trong lượt kiểm tra này; thay đổi đồng thời độ phân giải và tỷ lệ hiển thị sẽ làm khó xác định nguyên nhân. Không cần hạ độ phân giải để tạo tình huống cửa sổ nhỏ. [Tài liệu Ubuntu về độ phân giải và tỷ lệ hiển thị](https://help.ubuntu.com/stable/ubuntu-help/look-resolution.html).

### Ba loại “không nhìn thấy”

1. **Ngoài khung kính phóng đại:** nút vẫn tồn tại trong cửa sổ, nhưng phải dịch vùng nhìn mới thấy. Đây chưa phải bằng chứng bố cục bị cắt.
2. **Ngoài vùng nội dung đang cuộn:** nút vẫn truy cập được bằng cuộn hoặc điều hướng bàn phím. Cần kiểm tra đường truy cập đó có rõ ràng và sử dụng được không.
3. **Bị mất do bố cục:** nhãn hoặc nút bị che/cắt, không có cách hợp lý để truy cập nội dung đầy đủ. Đây là một phát hiện cần báo cáo.

Tắt Zoom tạm thời để phân biệt loại 1 với loại 3, rồi bật lại đúng mức đang thử. Việc tắt chỉ nhằm chẩn đoán, không phải giải pháp bắt người dùng từ bỏ hỗ trợ họ cần.

## 3. Chuẩn bị phép thử có thể lặp lại

### 3.1. Ghi cấu hình trước khi thay đổi

Dùng tài khoản thực hành riêng nếu có. Nếu đang dùng tài khoản cá nhân, ghi lại thiết lập hiện tại để phục hồi chính xác; không mặc định rằng tất cả hỗ trợ tiếp cận ban đầu đều tắt.

Mẫu hồ sơ môi trường:

| Thuộc tính | Ví dụ giả định cho bài thực hành |
|---|---|
| Hệ điều hành | Ubuntu Desktop, ghi thêm phiên bản thực tế |
| Môi trường/phiên | GNOME, ghi Wayland hoặc X11 nếu đã xác định |
| Màn hình | Một màn hình 1366 × 768 |
| Tỷ lệ hiển thị | 100%, giữ nguyên trong cả lượt |
| Ứng dụng | Files, ghi phiên bản thực tế nếu có |
| Cửa sổ | Không tối đa hóa; mục tiêu khoảng 900 × 600 |
| Ngôn ngữ | Ghi ngôn ngữ thực tế |
| Thiết lập riêng của ứng dụng | Kiểu danh sách; giữ nguyên mức zoom của Files |
| Cấu hình ban đầu | Ghi Large Text, High Contrast, Zoom và hệ số Zoom hiện tại |

Các số trong bảng là **dữ kiện ví dụ**, không phải yêu cầu Ubuntu phải có màn hình hay kích thước cửa sổ đó. Nếu ứng dụng không cho thu nhỏ đến kích thước mục tiêu, ghi kích thước nhỏ nhất đạt được. Không ép bằng công cụ can thiệp trình quản lý cửa sổ.

Giữ cố định các yếu tố khác: màn hình đang dùng, cách sắp xếp cửa sổ, dữ liệu, kiểu xem và tác vụ. Khi thử trên máy ảo hoặc máy tính từ xa, ghi thêm môi trường đó vì cách hiển thị và thu ảnh có thể khác máy trực tiếp.

### 3.2. Chuẩn bị đường quay về

Trước khi phóng đại, mở Settings và xác định cách trở lại Accessibility. Thử bật/tắt Zoom ở mức nhẹ trước khi tăng thêm.

Phím mặc định được tài liệu Ubuntu liệt kê cho bật/tắt Zoom là **Alt + Super + 8**; phím Super thường là phím có biểu tượng Windows. Kiểm tra phím tắt trong cấu hình bàn phím của máy vì người dùng có thể đã đổi nó. Không coi tổ hợp này là đường thoát duy nhất khi chưa thử. [Phím tắt Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/keyboard-shortcuts-set.html), [phím Super](https://help.ubuntu.com/stable/ubuntu-help/keyboard-key-super.html).

Không đặt lại toàn bộ cấu hình GNOME, không đăng xuất và không khởi động lại chỉ để kết thúc bài thử.

## 4. Bật từng hỗ trợ trong Settings

Mở Activities, tìm **Accessibility** và mở bảng thiết lập:

- Trong **Seeing**, bật/tắt **Large Text** theo ca thử.
- Trong **Seeing**, bật/tắt **High Contrast** theo ca thử.
- Trong **Zoom**, bật/tắt **Desktop Zoom**. Với ca có Zoom, chọn một mức vừa phải, chẳng hạn **2,0×**, và giữ nguyên cách theo dõi/vị trí vùng nhìn giữa các ca.

Các đường dẫn trên theo [hướng dẫn chữ lớn](https://ubuntu.com/desktop/docs/en/latest/how-to/accessibility/change-text-size-on-the-screen/), [hướng dẫn tương phản](https://help.ubuntu.com/stable/ubuntu-help/a11y-contrast.html.en) và [hướng dẫn phóng đại của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/a11y-mag.html.en). Nếu bản đang dùng bố trí khác, tìm chức năng theo nhãn thay vì chọn một mục gần giống.

Không bật thêm đảo màu, bộ lọc màu hoặc thay độ sáng trong cùng lượt. Đó là những biến khác cần ca thử riêng. Với người vốn cần hỗ trợ để thao tác, không buộc họ tắt hỗ trợ để tạo cấu hình chuẩn; dùng tài khoản thực hành khác hoặc ghi rõ cấu hình nền phù hợp với họ.

## 5. Ma trận phối hợp ba thiết lập

Ký hiệu:

- **T**: Large Text.
- **H**: High Contrast.
- **Z**: Desktop Zoom ở 2,0×.
- **0**: tắt trong tài khoản thực hành; **1**: bật.

| Ca | T | H | Z | Mục đích quan sát |
|---|---:|---:|---:|---|
| A | 0 | 0 | 0 | Mốc so sánh với cùng dữ liệu và cửa sổ |
| B | 1 | 0 | 0 | Phát hiện vùng chứa không thích nghi với chữ lớn |
| C | 0 | 1 | 0 | Phân biệt các trạng thái bằng đường nét, nhãn và dấu hiệu |
| D | 0 | 0 | 1 | Theo dõi vị trí thao tác trong vùng nhìn hẹp |
| E | 1 | 1 | 0 | Quan sát chữ lớn khi cách thể hiện giao diện đổi |
| F | 1 | 0 | 1 | Theo dõi tác vụ với chữ lớn và kính phóng đại |
| G | 0 | 1 | 1 | Nhận biết vị trí và trạng thái trong vùng nhìn hẹp |
| H | 1 | 1 | 1 | Thực hiện toàn bộ tác vụ với cả ba hỗ trợ |

Đây là ma trận thử nghiệm đề xuất cho bài học, không phải bộ chứng nhận do Ubuntu quy định.

Với **mỗi ca**:

1. Đặt chính xác cả ba giá trị trong hàng, không chỉ bật thêm tính năng so với ca trước.
2. Đưa ứng dụng về cùng vị trí, kích thước và trạng thái nội dung.
3. Thực hiện cùng một tác vụ từ đầu đến cuối.
4. Ghi kết quả, bước gây trở ngại và cách truy cập thay thế nếu có.
5. Nếu có lỗi, thử lại ca nền và ca chỉ khác một thiết lập để khoanh vùng.

Ví dụ: lỗi xuất hiện ở F và H nhưng không có ở B hoặc D là dấu hiệu cần điều tra **tương tác** giữa T và Z. Chưa đủ để kết luận lỗi thuộc về GNOME, trình điều khiển đồ họa hay ứng dụng.

Không nhân 1,2 × 2,0 rồi kết luận ứng dụng đã được kiểm tra “240%” theo một chuẩn tiếp cận. Hai thiết lập tác động ở các lớp khác nhau; kết quả nhìn lớn hơn không tự chứng minh bố cục thích nghi hoặc chữ trong trang web đã được tăng đúng yêu cầu.

## 6. Ví dụ an toàn: kiểm tra Files với tên tệp dài

### 6.1. Tình huống

Bạn quản trị một máy trạm Ubuntu màn hình nhỏ. Người dùng cần chữ lớn và phóng đại nhưng vẫn phải chọn đúng tài liệu có tên dài, đọc thông tin của nó rồi trở lại danh sách.

Dùng hai tệp giả, không mở thư mục tài liệu thật để tránh lộ thông tin trong ảnh chụp. Ví dụ chỉ tạo dữ liệu trong thư mục tạm mới, không dùng sudo và không thay đổi cấu hình hệ thống.

Nếu cần tạo dữ liệu mẫu, chạy đoạn sau trong Terminal của chính phiên thực hành:

```bash
LAB_DIR="$(mktemp -d /tmp/ubuntu-a11y.XXXXXX)" &&
printf '%s\n' 'Tài liệu giả để kiểm tra giao diện. Không có dữ liệu thật.' \
  > "$LAB_DIR/01-huong-dan-sao-luu-may-tram-ubuntu-truoc-khi-nang-cap-LTS.txt" &&
printf '%s\n' 'Ghi chú giả cho bài thực hành.' \
  > "$LAB_DIR/02-ghi-chu.txt" &&
printf 'Thu muc thuc hanh: %s\n' "$LAB_DIR"
```

Chỉ tiếp tục nếu lệnh in ra đường dẫn thư mục thực hành. Chép đường dẫn đó, mở Files, dùng **Ctrl + L**, dán đường dẫn rồi Enter. Không gõ tên mẫu có `XXXXXX`: `mktemp` đã thay phần đó bằng tên riêng.

### 6.2. Tác vụ cố định cho mọi ca

1. Chọn kiểu xem danh sách, rồi thu cửa sổ về kích thước mục tiêu đã ghi.
2. Tìm và chọn tệp bắt đầu bằng `01-`.
3. Mở menu của tệp, chọn **Properties** và tìm thông tin tên tệp.
4. Kiểm tra khả năng đọc tên đầy đủ; nếu phiên bản này không trình bày đầy đủ tại đó, ghi nhận và thử đường xem tên khác mà ứng dụng cung cấp.
5. Đóng hộp thoại để trở lại đúng tệp đang chọn. Không sửa tên, quyền truy cập hoặc ứng dụng mặc định.
6. Lặp lại bằng bàn phím: dùng Tab/Shift + Tab giữa các vùng điều khiển, phím mũi tên trong danh sách, và quan sát vị trí focus khi mở/đóng menu.

Tên dài xuất hiện dấu ba chấm trong một cột hẹp chưa tự động là lỗi. Điều cần kiểm tra là người dùng có phân biệt được tệp, tìm được tên đầy đủ bằng một đường truy cập sử dụng được, rồi quay về tác vụ hay không. Đường truy cập chỉ hoạt động khi rê chuột nhưng không thể dùng bằng bàn phím vẫn là một hạn chế cần ghi nhận.

Khi Z bật, thử chuyển từ danh sách đến menu và hộp thoại. Quan sát xem vùng nhìn có cho phép tìm lại vị trí thao tác không. Đừng chỉ di chuột qua một vùng tĩnh rồi kết luận đạt.

### 6.3. Phiếu ghi kết quả

| Ca | Tìm/chọn đúng tệp | Đọc đủ thông tin | Theo dõi focus | Quay về danh sách | Ghi chú |
|---|---|---|---|---|---|
| A | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |
| B | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |
| C | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |
| D | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |
| E | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |
| F | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |
| G | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |
| H | Chưa thử | Chưa thử | Chưa thử | Chưa thử | |

Dùng ba mức: **hoàn thành**, **hoàn thành nhưng khó**, **không hoàn thành**. Không điền sẵn “đạt”: kết quả phụ thuộc phiên bản ứng dụng và máy thực tế.

### 6.4. Tự đối chiếu

Một kết quả có ích phải cho biết:

- Đã chạy đủ tám cấu hình hay còn ca chưa thử.
- Trở ngại nằm ở chữ, cách phân biệt trạng thái, bố cục hay định hướng khi phóng đại.
- Cách xem tên đầy đủ có thực sự dùng được trong cấu hình đang thử.
- Vị trí sau khi đóng hộp thoại có giúp tiếp tục công việc không.

Nếu ca H khó dùng nhưng bạn phải tắt Zoom mới làm xong, ghi “không hoàn thành với cấu hình H”, không ghi “đạt nhờ tắt Zoom”. Nếu ứng dụng cho xem tên đầy đủ theo cách khác, ghi rõ thao tác và mức khó, không mặc định mọi tên rút gọn đều là mất dữ liệu.

## 7. Những gì phải kiểm tra ngoài kích thước chữ

### Bố cục

- Nhãn không đè lên ô nhập hoặc nút khác.
- Nội dung dài có cách xem đầy đủ hợp lý.
- Menu và hộp thoại không che thao tác quan trọng mà không có cách tiếp cận.
- Có thể tiếp tục tác vụ khi nội dung cần cuộn; không yêu cầu mọi thứ phải cùng hiện trên một màn hình.

### Trạng thái và tương phản

- Phân biệt được mục đang chọn với mục chỉ đang được trỏ chuột tới.
- Có dấu hiệu focus khi dùng bàn phím.
- Trạng thái quan trọng không chỉ dựa vào một màu duy nhất.
- Chữ, biểu tượng và đường viền cần thiết vẫn nhận ra được.

High Contrast là một điều kiện quan sát bổ sung, **không phải phép đo tỷ lệ tương phản** của giao diện mặc định. Không dùng câu “đã bật tương phản cao nên ứng dụng đạt chuẩn màu sắc”. Đánh giá định lượng cần một phép kiểm tra riêng trên màu thực tế và trạng thái tương ứng.

### Định hướng và thao tác

- Người dùng tìm được vùng đang có focus, kể cả sau khi hộp thoại xuất hiện.
- Có thể đọc phản hồi của thao tác mà không mất dấu vị trí làm việc.
- Không bị kẹt trong menu hoặc hộp thoại.
- Cách dùng chuột và bàn phím đều được thử; không suy ra cách này tốt thì cách kia cũng tốt.

## 8. Nếu đối tượng là giao diện web

Giữ bài kiểm tra desktop ở trên, nhưng bổ sung phép thử riêng trong trình duyệt:

1. Tắt riêng Desktop Zoom khi đo phản ứng bố cục của trang, nếu điều kiện thực hành cho phép; ghi cấu hình nền.
2. Kiểm tra zoom của trình duyệt hoặc cơ chế tăng chữ phù hợp với đối tượng.
3. Ghi chiều rộng vùng nội dung trang, không lấy chiều rộng cả màn hình thay cho viewport.
4. Sau đó mới quay lại tổ hợp hỗ trợ mà người dùng thực sự cần.

Theo WCAG 2.2, tiêu chí **1.4.4 Resize Text** yêu cầu chữ tăng được đến 200% mà không mất nội dung/chức năng, với các ngoại lệ được tiêu chí nêu, và không dựa vào công nghệ hỗ trợ như kính phóng đại màn hình. Do đó, Large Text 1,2× cùng Desktop Zoom không thay cho phép kiểm tra này. [W3C: Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html).

Tiêu chí **1.4.10 Reflow** xét nội dung cuộn dọc ở chiều rộng tương đương 320 CSS pixel, có ngoại lệ cho phần cần bố cục hai chiều như bảng dữ liệu hoặc bản đồ. Kính phóng đại desktop không tự làm viewport CSS hẹp lại và không chứng minh trang đã reflow. [W3C: Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).

Các mốc WCAG ở đây dành cho phép thử nội dung web tương ứng. Không gắn nhãn “Files đạt WCAG” chỉ vì Files hoàn thành bài thực hành.

## 9. Chẩn đoán và báo cáo phát hiện

| Hiện tượng | Phép kiểm tra tiếp theo |
|---|---|
| Mất nhãn ngay khi bật T | So với A, kiểm tra vùng chứa và cách truy cập nhãn đầy đủ |
| Đổi H nhưng một vùng không đổi | Ghi đúng vùng và ứng dụng; không vội kết luận hệ thống bỏ qua thiết lập |
| Không thấy nút khi bật Z | Dịch vùng nhìn, thử bàn phím, rồi tắt Z tạm để kiểm tra bố cục gốc |
| Chỉ tổ hợp T + Z gây khó | Giữ một biến, thay biến còn lại; ghi đường đi focus và hộp thoại |
| Cửa sổ không thu nhỏ được | Ghi giới hạn kích thước thực tế; không báo đã thử kích thước nhỏ hơn |
| Ảnh chụp không giống vùng đang phóng đại | Kiểm tra cơ chế thu ảnh; bổ sung mô tả hoặc video ngắn không chứa dữ liệu riêng |

Không cài driver, đổi Wayland/X11 hoặc đặt lại hồ sơ người dùng như bước đầu tiên của lỗi đọc giao diện. Trước hết cần một quy trình tái hiện nhỏ, ổn định và ít thay đổi.

Mẫu báo cáo, **chỉ là minh họa, không phải lỗi đã xác nhận của Files**:

```text
Tieu de: Nhan trong hop thoai mau bi cat khi bat Large Text
Moi truong: Ubuntu ..., GNOME ..., ung dung ..., ngon ngu ...
Man hinh/scale: 1366x768, 100%
Cua so: kich thuoc thuc te ...
Cau hinh: ca B; Large Text on; High Contrast off; Desktop Zoom off
Buoc:
  1. Mo du lieu gia ...
  2. Mo hop thoai ...
Mong doi: Doc du nhan va truy cap duoc dieu khien.
Thuc te: Phan cuoi nhan bi cat; chua tim thay cach xem day du.
So sanh: Ca A khong gap; ca B lap lai ... lan.
Bang chung: Anh cua so + mo ta vi tri; khong co du lieu ca nhan.
Anh huong: Khong phan biet duoc hai lua chon ...
```

Ảnh là bằng chứng bổ sung. Với lỗi liên quan chuyển focus hoặc dịch vùng nhìn, mô tả chuỗi thao tác quan trọng hơn một ảnh tĩnh. Không mặc định công cụ chụp ảnh sẽ ghi lại đúng hiệu ứng phóng đại mà mắt đang thấy.

## 10. Kết thúc và khôi phục

- Đóng menu/hộp thoại thử nghiệm, không chấp nhận các thay đổi ngoài bài.
- Trả T, H, Z, hệ số Zoom và các tùy chọn Zoom về **giá trị ban đầu đã ghi**, không nhất thiết về tắt.
- Nếu có đổi kiểu xem hoặc kích thước cửa sổ ứng dụng, phục hồi nếu cần.
- Xác nhận có thể đọc và thao tác bình thường sau khôi phục.
- Thư mục `/tmp/ubuntu-a11y.…` chỉ chứa dữ liệu giả vừa tạo. Nếu dọn thủ công, kiểm tra đúng đường dẫn đã in; không dùng lệnh xóa đệ quy hay ký tự đại diện trên `/tmp`.
- Lưu phiếu kết quả và các ca còn chưa thử, tách rõ quan sát thực tế với suy đoán nguyên nhân.

## 11. Câu hỏi tự kiểm tra

1. Vì sao Large Text và Desktop Zoom không thay thế nhau?
2. Một nút biến khỏi vùng nhìn khi bật Z. Bạn kiểm tra gì trước khi báo lỗi bố cục?
3. Vì sao cần giữ Display Scale và zoom riêng của ứng dụng cố định?
4. Một nhãn bị rút gọn nhưng có thể đọc đầy đủ bằng bàn phím có giống một nhãn mất hẳn không?
5. Vì sao hoàn thành ca H không đủ để tuyên bố một trang web đạt Resize Text hoặc Reflow?

**Gợi ý đối chiếu:** phân biệt lớp tác động; kiểm tra dịch vùng nhìn và đường bàn phím; kiểm soát biến; đánh giá khả năng truy cập nội dung đầy đủ; và dùng đúng phép thử cho từng tiêu chí.

## Kết luận

Trên màn hình nhỏ, mục tiêu không phải bật nhiều hỗ trợ nhất rồi nhìn lướt qua. Cách làm hữu ích là giữ điều kiện ổn định, thử từng hỗ trợ, kiểm tra các tổ hợp, hoàn thành một tác vụ thật và ghi rõ trở ngại. Với quản trị máy trạm Ubuntu, một thay đổi tốt còn phải có đường quay về và không làm xáo trộn cấu hình của người dùng.
