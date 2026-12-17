# Nhân viên giao ghi nhận kết quả khi thiết bị không có kết nối

> **Trọng tâm bài học:** Thiết kế việc ghi kết quả giao hàng ngoại tuyến sao cho vẫn xác định được từng kiện đã giao, hàng còn giữ, bằng chứng và tiền thực thu. **Nguyên tắc cốt lõi:** Giữ nguyên sự thật tại hiện trường, chỉ ghi tác động hàng và tiền một lần, đồng thời tách lưu trên thiết bị khỏi xác nhận nghiệp vụ của trung tâm.

## Mục tiêu học tập

- Phân biệt kết quả ở cấp kiện, vận đơn và lần giao với tình trạng gửi bản ghi ngoại tuyến.
- Xác định dữ liệu tối thiểu để tái dựng một lần giao, bằng chứng nhận hàng và trách nhiệm giữ hàng, giữ tiền.
- Thiết kế quy tắc xử lý quét trùng, gửi lại cùng bản ghi và kết quả đến sai thứ tự mà không nhân đôi COD.
- Tính số tiền đã thu, chưa thu và chênh lệch phải đối soát khi giao một phần trong lúc mất mạng.
- Viết tiêu chí nghiệm thu kiểm tra cả thiết bị, lịch sử kiện, bằng chứng và bảng kê thu hộ sau khi có kết nối.

Trong một ca giao hàng, nhân viên có thể tới khu vực sóng yếu, tầng hầm hoặc điểm nhận không có kết nối dữ liệu. Hàng vẫn được bàn giao và tiền vẫn có thể được thu, nhưng hệ thống điều hành chưa nhận được kết quả. Bài toán nghiệp vụ không phải là làm cho mọi màn hình lập tức hiện cùng một trạng thái. Bài toán là **giữ được sự thật đã xảy ra tại điểm giao, không ghi nhận trùng hàng hoặc tiền, và làm rõ phần nào còn chờ kiểm tra**.

Bài học này tập trung vào việc nhân viên giao ghi nhận kết quả trên thiết bị khi mất mạng và bộ phận vận hành tiếp nhận kết quả đó sau khi có kết nối. Phạm vi là các lô hàng thông thường, các khoảng mất kết nối lành tính và kiểm soát nghiệp vụ phòng ngừa sai sót. Không đi sâu vào giải pháp hạ tầng hay cơ chế truyền dữ liệu.

## 1. Xác định đúng đối tượng và ý nghĩa của kết quả ngoại tuyến

### Không dùng một từ “đơn” cho mọi đối tượng

| Đối tượng | Ý nghĩa trong nghiệp vụ giao nhận | Cần xác định khi ghi kết quả |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu thực hiện dịch vụ của khách hàng | Kết quả giao các phần hàng có đáp ứng yêu cầu của đơn hay chưa |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã và bàn giao | Kiện nào đã giao, kiện nào còn do nhân viên giữ, kiện nào phải chuyển trả |
| Vận đơn | Hồ sơ vận chuyển dùng để quản lý luồng hàng và các điều kiện dịch vụ | Các kiện thuộc vận đơn nào; điều kiện giao và thu hộ nào áp dụng |
| Lần giao | Một lượt thực hiện giao tại một điểm nhận theo phân công | Ai thực hiện, giao cho ai, kết quả gì, bằng chứng gì, thu bao nhiêu |
| Sự kiện ghi nhận | Một bản ghi về hành động hoặc kết quả đã được nhân viên xác nhận | Bản ghi thuộc lần giao nào, đã lưu trên máy hay đã được trung tâm tiếp nhận |

Một vận đơn có thể có nhiều kiện và nhiều lần giao. Một lần giao có thể kết thúc bằng giao thành công, giao một phần nếu dịch vụ cho phép, hoặc giao không thành công. Quét lại mã một kiện không tự tạo ra một lần giao mới. Mất mạng cũng không làm phát sinh một lần giao mới.

Trong thiết kế cụ thể, quan hệ giữa đơn hàng và vận đơn có thể khác nhau. BA phải xác nhận mô hình của doanh nghiệp thay vì mặc định một đơn hàng luôn tương ứng đúng một vận đơn và đúng một kiện.

### Tách sự thật vận hành khỏi tình trạng truyền kết quả

Hai câu dưới đây không đồng nghĩa:

- “Nhân viên đã giao kiện cho người nhận.”
- “Hệ thống trung tâm đã kiểm tra và chấp nhận kết quả giao kiện.”

Thiết bị có thể biết câu thứ nhất trước khi trung tâm biết. Vì vậy, nên phân biệt ba lớp thông tin:

1. **Kết quả tại hiện trường:** nhân viên khai báo đã giao, giao một phần hoặc chưa giao được.
2. **Tình trạng gửi bản ghi:** đã lưu trên thiết bị, đang chờ gửi, đã được trung tâm nhận hoặc chưa rõ đã nhận.
3. **Kết quả xử lý nghiệp vụ:** được chấp nhận, chờ đối soát hoặc bị từ chối với lý do cần xử lý.

Ví dụ, màn hình có thể hiển thị “Đã giao theo ghi nhận trên máy · Chờ đồng bộ”. Không nên chỉ hiện “Thành công” khiến nhân viên hiểu rằng nghĩa vụ báo cáo đã hoàn tất, cũng không nên hiện “Chưa giao” khiến họ quay lại giao thêm một lần.

Trạng thái “chờ đồng bộ” mô tả bản ghi, không mô tả vị trí kiện. Kiện có thể đã ở chỗ người nhận trong khi bản ghi vẫn đang chờ gửi.

## 2. Chốt chính sách trước khi cho phép làm việc mất mạng

Không phải mọi quyết định trên tuyến đều có thể được đưa ra khi thiếu thông tin từ trung tâm. BA cần làm rõ với điều phối, quản lý giao nhận, chăm sóc khách hàng và bộ phận thu hộ những quyền nào được giữ lại khi mất kết nối.

### Ma trận hành động ngoại tuyến

| Hành động | Hướng xử lý nghiệp vụ đề xuất | Điểm phải thống nhất trước khi triển khai |
|---|---|---|
| Xem danh sách kiện đã nhận bàn giao và thông tin giao cần thiết | Cho phép trong phạm vi dữ liệu đã chuẩn bị cho ca | Thông tin nào được mang theo, thời gian sử dụng và cách bảo vệ dữ liệu |
| Ghi nhận giao thất bại, kèm lý do và việc đang giữ hàng | Cho phép lưu tại hiện trường | Danh mục lý do, bằng chứng bắt buộc và người xử lý sau đó |
| Ghi nhận giao đủ với điều kiện đã được xác nhận trước ca | Cho phép nếu doanh nghiệp chấp thuận | Điều kiện nào phải có sẵn, trường hợp nào buộc liên hệ điều phối |
| Giao một phần | Chỉ cho phép với loại dịch vụ đã có quy tắc rõ | Kiện được giao, tiền phải thu, phí và hướng xử lý phần còn lại |
| Tự sửa địa chỉ, đổi người nhận hoặc bỏ yêu cầu xác minh | Không mặc định cho phép vì mất mạng | Luồng xin phép và kênh xử lý ngoại lệ đã được duyệt |
| Tự giảm COD, sửa số kiện hoặc mở lại lần giao đã chốt | Không cho phép như thao tác thông thường | Người có thẩm quyền, lý do và quy trình điều chỉnh có dấu vết |
| Xác nhận người nhận đã chuyển khoản chỉ từ thông báo trên điện thoại của họ | Không coi là xác nhận thanh toán của doanh nghiệp | Nguồn xác nhận thanh toán được chấp nhận và cách xử lý khi chưa kiểm tra được |

Đây là khung phân tích, không phải quyền mặc định áp dụng cho mọi đơn vị vận chuyển. Yêu cầu phải nêu cụ thể nhóm dịch vụ, địa bàn hoặc tuyến nào được áp dụng. Nếu một điều kiện bắt buộc không thể xác minh ngoại tuyến, nhân viên cần biết phải dừng thao tác nào và liên hệ ai; không được đoán kết quả để hoàn thành chỉ tiêu.

### Chuẩn bị trước khi rời điểm xuất phát

Trước ca, hệ thống và nhân viên cần hoàn thành tối thiểu:

- Xác nhận danh sách vận đơn, các kiện thực tế đã nhận và người đang chịu trách nhiệm giữ hàng.
- Nhận điều kiện giao đã được duyệt: có được giao một phần không, cần những loại bằng chứng nào, hình thức thanh toán nào hợp lệ.
- Nhận số tiền phải thu và căn cứ phân bổ cho từng phần giao nếu có. Không chỉ nhận một tổng COD rồi để nhân viên tự chia.
- Nhận thông tin liên hệ và thông tin người nhận ở mức cần thiết cho tuyến đang phụ trách.
- Hiển thị thời điểm cập nhật gần nhất và các cảnh báo đã biết, chẳng hạn vận đơn đang có yêu cầu tạm giữ.
- Biết cách xử lý khi thiết bị không thể lưu thêm bản ghi, pin không đủ hoặc dữ liệu phân công còn thiếu.

Tải được danh sách đầu ca không có nghĩa là mọi thay đổi sau đó đều đã có trên máy. Khi điều kiện có thể thay đổi trên trung tâm, BA cần xác định khoảng thời gian được dùng dữ liệu cũ và cơ chế chuyển sang xử lý ngoại lệ. Không có một ngưỡng thời gian chung phù hợp với mọi tuyến.

## 3. Thiết kế một bản ghi đủ để tái dựng việc giao hàng

Mục tiêu của dữ liệu ngoại tuyến là để bộ phận vận hành trả lời được: **ai đã làm gì, với kiện nào, trong lần giao nào, kết quả ra sao, hàng và tiền hiện do ai giữ**.

### Bộ dữ liệu nghiệp vụ tối thiểu

| Nhóm | Nội dung cần có | Lý do cần |
|---|---|---|
| Nhận diện bản ghi | Mã sự kiện duy nhất, mã lần giao, mã nhân viên và thiết bị | Phân biệt một kết quả với nhiều lần gửi lại cùng kết quả |
| Liên kết hàng hóa | Mã vận đơn, danh sách mã kiện liên quan, phần được giao và phần chưa giao | Không biến một thao tác quét thành kết quả cho toàn bộ vận đơn |
| Phân công | Tuyến, ca và tham chiếu lần bàn giao hàng cho nhân viên | Xác định trách nhiệm giữ hàng khi bản ghi đến muộn |
| Kết quả | Loại kết quả, lý do, tình trạng kiện, bước xử lý tiếp theo | Điều phối giao lại, giữ hàng hoặc chuyển trả đúng việc |
| Thời gian | Thời điểm ghi nhận tại thiết bị; thời điểm trung tâm nhận bổ sung sau | Phân biệt lúc xảy ra nghiệp vụ với lúc hệ thống biết được |
| Thứ tự trong lần giao | Tham chiếu các hành động liên quan, như kiện đã xác nhận và kết quả cuối lần giao | Đối chiếu khi dữ liệu đến không cùng thứ tự |
| Bằng chứng giao hàng | Loại bằng chứng và liên kết đến ảnh, xác nhận nhận hàng hoặc tài liệu theo chính sách | Chứng minh kết quả ở mức dịch vụ yêu cầu |
| Thu hộ | Phải thu theo điều kiện được duyệt, thực thu, phương thức và tham chiếu thu tiền | Lập bảng kê COD, tránh cộng tiền nhiều lần hoặc thu thiếu không rõ lý do |
| Dữ liệu làm căn cứ | Phiên bản hoặc thời điểm điều kiện giao được dùng khi nhân viên thao tác | Giải thích vì sao hiện trường và trung tâm có thể đưa ra nhận định khác nhau |
| Theo dõi xử lý | Tình trạng gửi, tình trạng bằng chứng và quyết định nghiệp vụ từ trung tâm | Phân biệt đã gửi thông tin với đã đủ điều kiện đóng việc |

Mã sự kiện cần ổn định qua những lần gửi lại. Mã lần giao giữ nguyên trong suốt lần giao đó. Nếu nhân viên quay lại vào một lần giao khác theo phân công mới thì dùng mã lần giao mới, vẫn liên kết cùng vận đơn và các kiện chưa hoàn tất.

Với ghi nhận giao thất bại, không nên buộc nhập tiền thực thu nếu thực tế không thu. Với giao thành công có COD, không được để trường tiền trống rồi suy ra bằng số phải thu. “Chưa nhập”, “không thu” và “đã thu 0 đồng theo điều kiện được duyệt” là những ý nghĩa khác nhau.

### Không dùng đồng hồ thiết bị làm nguồn quyết định duy nhất

Thời điểm trên thiết bị giúp tái dựng diễn biến nhưng có thể lệch do cài đặt hoặc môi trường sử dụng thông thường. Thời điểm trung tâm nhận dữ liệu lại phản ánh lúc kết nối trở lại, không nhất thiết phản ánh lúc giao.

Vì vậy:

- Giữ riêng hai mốc, không ghi đè một mốc bằng mốc còn lại.
- Đánh giá thứ tự dựa trên quan hệ nghiệp vụ, mã lần giao, các kiện liên quan và dấu vết bàn giao, không chỉ xếp tất cả theo giờ nhận.
- Khi lệch giờ ảnh hưởng đến phân loại đúng hạn hoặc trách nhiệm, chuyển sang đối soát theo quy tắc đã chốt.
- Quy định rõ mốc nào dùng cho báo cáo giao hàng, báo cáo nhận dữ liệu và đối soát cuối ca. Không tự động tính cả ba theo một mốc.

## 4. Luồng nhân viên giao từ lúc mất mạng đến khi có xác nhận

Sơ đồ dưới đây phân biệt việc lưu trên máy với quyết định của trung tâm. Nhánh cần bổ sung vẫn giữ bản ghi đã nhận; không yêu cầu nhân viên tạo một kết quả giao mới cho cùng sự việc.

```mermaid
flowchart TD
    A["Mở lần giao và đối chiếu các kiện"] --> B["Kiểm tra điều kiện giao đã có trên máy"]
    B --> C{"Đủ điều kiện ngoại tuyến?"}
    C -->|Không| D["Dừng quyết định chưa được phép và báo điều phối"]
    C -->|Có| E["Ghi kết quả từng kiện, bằng chứng và thực thu"]
    E --> F{"Đã lưu đủ trên thiết bị?"}
    F -->|Không| G["Báo phần chưa lưu và xử lý theo quy trình dự phòng"]
    F -->|Có| H["Hiện hàng chờ và giữ nguyên mã sự kiện"]
    H --> I["Có kết nối: gửi các bản ghi chưa được xác nhận"]
    I --> J{"Trung tâm kiểm tra bản ghi"}
    J -->|Đã có cùng sự kiện| K["Trả quyết định hiện có, không cộng lại hàng hoặc tiền"]
    J -->|Thiếu hoặc mâu thuẫn| L["Giao người bổ sung bằng chứng hoặc đối soát"]
    J -->|Đủ và phù hợp| M["Chấp nhận kết quả và cập nhật đúng cấp đối tượng"]
    L --> N["Bổ sung hồ sơ gắn bản ghi gốc để kiểm tra lại"]
    N --> J
    K --> O["Đối chiếu hàng giữ, tiền thu và bàn giao cuối ca"]
    M --> O
```

### Bước 1: Chọn đúng lần giao và các kiện đang xử lý

Nhân viên mở lần giao được phân công, đối chiếu mã kiện và điều kiện giao đang có trên máy. Nếu vận đơn có ba kiện, việc quét một kiện chỉ xác nhận kiện đó đang được xử lý. Ứng dụng cần cho thấy rõ còn hai kiện chưa được chọn, không tự đánh dấu toàn bộ vận đơn đã giao.

Nếu không có thông tin cần thiết hoặc xuất hiện khác biệt với hàng thực tế, nhân viên ghi nhận ngoại lệ theo quy trình. Việc mất mạng không phải căn cứ để tự tạo thêm kiện hay sửa cấu trúc vận đơn.

### Bước 2: Ghi sự thật tại điểm giao

Nhân viên chọn kết quả, ghi các kiện đã bàn giao, lý do cho phần chưa giao và thu thập bằng chứng bắt buộc. Kết quả “giao một phần” phải gắn với danh sách cụ thể, không chỉ là một nhãn chung.

Với COD, màn hình cần nêu số phải thu cho chính phần đang giao. Nhân viên ghi số thực nhận và phương thức. Nếu số tiền không khớp điều kiện, luồng phải chỉ rõ không được hoàn tất thông thường, hoặc được lưu ngoại lệ chờ người có thẩm quyền xử lý theo chính sách đã duyệt. Không tự cân bằng chênh lệch bằng phí khác.

### Bước 3: Xác nhận lưu trên thiết bị

Chỉ báo “Đã lưu trên thiết bị” sau khi dữ liệu cần thiết thực sự được lưu. Nếu có lỗi lưu ảnh hoặc bản ghi, phải nói rõ phần nào chưa lưu. Nhân viên không nên rời điểm giao với niềm tin rằng tất cả bằng chứng đã an toàn khi ứng dụng chỉ mới đóng biểu mẫu.

Bản ghi đã xác nhận cần có trên danh sách chờ gửi cùng các dấu hiệu dễ hiểu:

- Kết quả và số kiện liên quan.
- Số tiền đã ghi nhận thu, nếu có.
- Bằng chứng đã lưu hay còn thiếu.
- Tình trạng gửi và thao tác xử lý tiếp theo.

Nếu nhân viên mở lại ứng dụng sau khi bị gián đoạn, kết quả đã lưu phải vẫn hiện đúng. Hướng dẫn thao tác không được khuyến khích xóa dữ liệu hoặc cài lại ứng dụng để giải quyết một hàng chờ chưa gửi hết.

### Bước 4: Có mạng và gửi lại những gì chưa được xác nhận

Khi kết nối trở lại, các bản ghi được gửi đến trung tâm. Một khoảng mất kết nối ngắn trong lúc gửi có thể khiến thiết bị chưa biết trung tâm đã nhận hay chưa. Lúc này, tình trạng đúng là “chưa có xác nhận”, không phải chắc chắn “gửi thất bại” và cũng không phải chắc chắn “đã hoàn tất”.

Việc gửi lại cùng bản ghi không được tạo thêm một lần giao, một lần thu tiền hay một kết quả mới. Nhân viên không cần tự nhập lại kết quả để ép màn hình đổi trạng thái.

### Bước 5: Trung tâm trả quyết định xử lý

Trung tâm cần trả kết quả ở mức từng bản ghi hoặc từng phần có thể xử lý độc lập. Một đợt gửi có mười bản ghi không nên bị hiển thị “đã xong” nếu chỉ chín bản được nhận.

Có thể phân loại kết quả trả về như sau:

| Kết quả xử lý | Ý nghĩa | Việc nhân viên hoặc vận hành cần làm |
|---|---|---|
| Đã chấp nhận | Bản ghi phù hợp các điều kiện nghiệp vụ cần kiểm tra | Theo dõi phần hàng, tiền hoặc bàn giao cuối ca còn mở |
| Đã có bản ghi này | Đây là lần nhận lại cùng một sự kiện đã xử lý | Giữ tham chiếu kết quả cũ, không nhập lại |
| Chờ bổ sung bằng chứng | Nội dung kết quả đã đến nhưng chưa đủ hồ sơ theo chính sách | Hoàn tất phần bằng chứng còn chờ hoặc xử lý ngoại lệ |
| Chờ đối soát | Có mâu thuẫn về kiện, phân công, thời gian, tiền hoặc điều kiện giao | Chuyển đúng nhóm phụ trách, có người nhận việc và hạn xử lý |
| Không chấp nhận | Dữ liệu không đáp ứng quy tắc đã công bố | Hiện lý do và luồng điều chỉnh, không âm thầm xóa sự thật nhân viên đã báo |

“Đã chấp nhận kết quả giao” không nhất thiết đồng nghĩa “đã quyết toán COD” hoặc “đã hoàn tất trả kiện”. Những nghĩa vụ đó có luồng và bằng chứng riêng.

## 5. Quy tắc xử lý trùng, sai thứ tự và xung đột sau khi có mạng

### Cùng sự kiện gửi nhiều lần khác với hai kết quả độc lập

Nếu cùng mã sự kiện được nhận nhiều lần, trung tâm phải trả về kết quả đã có và không lặp tác động nghiệp vụ. Nhưng hai bản ghi khác mã cùng nói “đã giao kiện A” chưa chắc chỉ là gửi trùng. Đó có thể là nhân viên nhập lại, hai nhân viên cùng ghi nhận hoặc hai lần giao bị nhầm đối tượng.

BA nên yêu cầu:

1. Nhận diện lại cùng một sự kiện mà không tạo tác động lần hai.
2. Phát hiện các kết quả khác nhau nhưng trùng kiện và trùng nghĩa vụ giao.
3. Không cộng COD từ cả hai bản ghi trước khi làm rõ.
4. Lưu dấu vết và chuyển mâu thuẫn cho người có trách nhiệm, thay vì bỏ bản ghi sau một cách im lặng.

Quét trùng cũng cần được hiểu đúng. Nếu nhân viên quét một kiện hai lần trong cùng thao tác chọn hàng, số kiện được chọn vẫn là một. Nhật ký quét có thể giữ cả hai lượt để đối chiếu, nhưng không được biến thành hai kiện hoặc hai lần bàn giao.

### Không cho bản ghi đến muộn tự động kéo lùi trạng thái

Giả sử trung tâm đã nhận kết quả giao một kiện, sau đó mới nhận lượt quét “đang đi giao” của chính kiện trong cùng lần giao. Bản ghi quét là một phần của diễn biến trước đó, không phải yêu cầu đưa kiện trở lại “đang đi giao”.

Ngược lại, không được luôn giữ trạng thái “cao nhất” theo một bảng xếp hạng đơn giản. Một kết quả giao thành công có thể đang bị khiếu nại hoặc cần điều chỉnh có thẩm quyền. Quyết định sửa sai phải dựa trên hồ sơ và quy trình, không phải chọn nhãn có vẻ tiến xa nhất.

| Tình huống trung tâm nhận được | Cách xử lý nghiệp vụ |
|---|---|
| Kết quả cuối lần giao đến trước một lượt quét liên quan | Lưu kết quả và kiểm tra hồ sơ; lượt quét đến sau bổ sung diễn biến, không tự tạo lại lần giao |
| Bằng chứng đến sau dữ liệu kết quả | Theo dõi rõ hồ sơ chưa đủ; không báo đã có bằng chứng trước khi nhận được |
| Ghi nhận giao thất bại và giao thành công cùng kiện, cùng lần giao | Kiểm tra có phải luồng điều chỉnh hợp lệ không; nếu không, giữ trạng thái tranh chấp và giao người xử lý |
| Kết quả của lần giao cũ đến sau khi đã phân công lần giao mới | Đối soát hàng thực tế và hồ sơ bàn giao trước khi tiếp tục điều phối; không tự áp kết quả cũ sang lần giao mới |
| Kết quả được ghi theo điều kiện cũ trong lúc trung tâm đã tạm giữ vận đơn | Giữ cả thời điểm và căn cứ của hai phía; đưa vào xử lý ngoại lệ theo chính sách, không xóa lịch sử |

### Điều chỉnh phải có dấu vết

Nếu nhân viên phát hiện chọn nhầm kết quả sau khi đã xác nhận, cần có luồng báo sai hoặc điều chỉnh liên kết bản ghi gốc. Luồng này nêu rõ nội dung cần sửa, lý do, người đề nghị, người có quyền quyết định và ảnh hưởng tới hàng, tiền, báo cáo.

Không nên cho nhân viên sửa trực tiếp bản ghi cũ rồi coi như chưa có gì xảy ra. Đặc biệt, việc giảm tiền đã ghi nhận thu phải được đối soát, không chỉ là thao tác sửa một ô số.

## 6. Sản phẩm mẫu: giao một phần trong lúc mất kết nối

Dữ kiện dưới đây là tình huống minh họa độc lập cho bài học, không phải quy tắc giá hay quy trình mặc định của doanh nghiệp.

### Dữ kiện và chính sách đã được xác nhận

- Đơn hàng `DH-410` được giao qua vận đơn `VD-410`, gồm hai kiện `K-410-A` và `K-410-B`.
- Nhân viên Lan đã nhận cả hai kiện theo bảng kê đầu ca và thực hiện lần giao `LG-410-1`.
- Dịch vụ cho phép người nhận nhận từng kiện. Kiện A có COD 420.000 đồng; kiện B có COD 280.000 đồng. Tổng phải thu nếu giao cả hai là 700.000 đồng.
- Không có phí phát sinh hay điều chỉnh nào trong tình huống này. Nếu chỉ giao A thì chỉ thu 420.000 đồng, không thu tiền của B.
- Mỗi kiện đã giao cần bằng chứng nhận hàng theo chính sách; kiện chưa giao phải có lý do và giữ nguyên trách nhiệm bảo quản cho đến bàn giao tiếp theo.
- Điểm giao không có kết nối. Người nhận đồng ý nhận A, chưa nhận B vì chưa bố trí được chỗ nhận. Theo quy trình minh họa, B được đưa về điểm giao nhận và chỉ lên lịch giao tiếp sau khi điều phối xác nhận.

### Diễn biến tại hiện trường

| Bước | Hành động | Dữ liệu và tác động đúng |
|---|---|---|
| 1 | Lan mở `LG-410-1`, quét A hai lần do chưa chắc lần đầu đã nhận | Danh sách chọn vẫn chỉ có một kiện A; không sinh thêm kiện |
| 2 | Lan xác nhận giao A, thu tiền mặt 420.000 đồng và lưu bằng chứng | Ghi A đã bàn giao theo khai báo, thực thu 420.000 đồng, bằng chứng của A |
| 3 | Lan ghi B chưa giao, chọn lý do phù hợp | B còn do Lan giữ; có hướng đưa về điểm giao nhận |
| 4 | Lan chốt kết quả lần giao và thiết bị báo đã lưu ngoại tuyến | Lần giao có kết quả giao một phần; A và B có kết quả riêng, chưa báo đồng bộ hoàn tất |
| 5 | Có mạng, dữ liệu kết quả đến trung tâm trước ảnh bằng chứng | Hồ sơ kết quả đã nhận nhưng bằng chứng A còn chờ; không thông báo đã đủ hồ sơ |
| 6 | Cùng bản ghi kết quả được gửi lại vì thiết bị chưa nhận được xác nhận đầu tiên | Trung tâm trả kết quả đã có; không cộng thêm 420.000 đồng |
| 7 | Ảnh được nhận và liên kết đúng; lượt quét A đến muộn cũng được nhận | Hoàn tất kiểm tra bằng chứng theo quy tắc; không đưa A trở lại đang đi giao |

### Kết quả cần nhìn thấy sau xử lý

**Ở cấp kiện:** A đã giao theo kết quả được chấp nhận; B chưa giao và vẫn phải có người chịu trách nhiệm giữ. Chỉ khi điểm giao nhận kiểm đếm và xác nhận nhận B thì trách nhiệm mới chuyển từ Lan sang bên nhận bàn giao. Đồng bộ kết quả không tự tạo ra việc bàn giao vật lý.

**Ở cấp vận đơn:** không được hiển thị “đã giao đủ”. Vận đơn còn nghĩa vụ xử lý B. Nếu hệ thống dùng nhãn “giao một phần”, màn hình phải mở ra được danh sách phần đã và chưa giao.

**Ở cấp lần giao:** `LG-410-1` đã có kết quả cuối là giao một phần. Việc đóng lần giao không làm đóng toàn bộ vận đơn. Nếu điều phối tổ chức giao B sau đó, đó là lần giao khác.

**Ở cấp COD:** bảng kê của Lan ghi nhận 420.000 đồng đã thu cho phần giao trong `LG-410-1`, đúng một lần. Số 280.000 đồng của B là khoản chưa thu cho phần chưa giao, không mặc định là tiền Lan thu thiếu. Tổng 700.000 đồng là điều kiện thu nếu giao cả hai, không phải khoản tiền mặt Lan phải nộp trong ca này.

Nếu Lan thực nộp 400.000 đồng cho khoản tiền mặt 420.000 đồng đã thu thì phát sinh chênh lệch 20.000 đồng cần đối soát. Không sửa kết quả thu ban đầu xuống 400.000 đồng để làm bảng kê tự khớp. Nếu ca còn các khoản khác thì phải đối chiếu từng khoản và tổng ca, không dùng ví dụ này thay cho toàn bộ sổ ca.

### Bộ quy tắc và hồ sơ đầu ra của tình huống

Đặt mã bản ghi kết quả là `SK-410-01` và tham chiếu khoản thu là `TH-410-1`. Đây là mã minh họa bổ sung cho đúng tình huống trên, không tạo thêm lần giao hoặc khoản thu. Sản phẩm BA bàn giao gồm bảng quyết định sau và các tiêu chí AC-03, AC-05, AC-06, AC-07, AC-10 ở mục 8.

| Quy tắc | Điều kiện quan sát | Kết quả bắt buộc |
|---|---|---|
| QT-01 | `SK-410-01` mới lưu trên máy | `LG-410-1`: giao một phần theo ghi nhận; A đã bàn giao theo khai báo, B còn do Lan giữ; trạng thái gửi là chờ xác nhận |
| QT-02 | Trung tâm nhận `SK-410-01` lần đầu, chưa nhận ảnh của A | Lưu nội dung; hồ sơ A chờ bổ sung bằng chứng; ghi khoản thực thu `TH-410-1` là 420.000 đồng đúng một lần trong bảng theo dõi, chưa coi đã quyết toán |
| QT-03 | Trung tâm nhận lại đúng `SK-410-01` với cùng nội dung | Trả kết quả xử lý đã có; không tạo khoản thu thứ hai, không tăng số kiện đã giao |
| QT-04 | Ảnh của A đã nhận, liên kết đúng và đạt điều kiện | Chấp nhận kết quả giao A; vận đơn vẫn giao một phần, B chưa giao; nghĩa vụ nộp tiền và bàn giao B vẫn theo dõi riêng |
| QT-05 | Lượt quét A trước khi giao đến sau kết quả đã chấp nhận | Bổ sung nhật ký quét của `LG-410-1`; không chuyển A về đang đi giao |
| QT-06 | Lan nộp 400.000 đồng và điểm giao nhận chưa xác nhận nhận B | Khoản thu gốc giữ 420.000 đồng; mở đối soát thiếu nộp 20.000 đồng cho bộ phận COD; Lan vẫn là người chịu trách nhiệm B cho đến xác nhận bàn giao |

**Ảnh chụp hồ sơ nghiệp vụ cuối chuỗi, với nhánh cuối ca ở QT-06:** `DH-410` còn phần chưa hoàn tất; `VD-410` giao một phần; `LG-410-1` đã có kết quả cuối; A được chấp nhận đã giao; B chưa giao và chờ xác nhận bàn giao về điểm. `TH-410-1` thực thu 420.000 đồng, thực nộp 400.000 đồng, chênh lệch 20.000 đồng đang đối soát; 280.000 đồng của B chưa đến nghĩa vụ thu trong lần này. Trưởng ca phụ trách xác nhận hàng về, bộ phận COD phụ trách chênh lệch; mỗi việc phải có người nhận cụ thể theo phân công doanh nghiệp trước khi cho chốt ca có điều kiện.

Ba quyết định thiết kế cần giải thích khi nghiệm thu:

1. **Tách kết quả từng kiện khỏi kết quả lần giao:** cho phép chốt lần giao một phần mà không làm B biến mất khỏi danh sách hàng còn giữ. Trách nhiệm B chỉ chuyển bằng xác nhận bàn giao, không chuyển khi đồng bộ.
2. **Dùng mã sự kiện ổn định và tham chiếu khoản thu:** một bản ghi gửi lại vẫn là một sự việc; bảng kê không cộng thành 840.000 đồng. Nếu cùng mã nhưng nội dung khác, đưa vào kiểm tra mâu thuẫn thay vì coi là một lần gửi lại giống hệt.
3. **Theo dõi bằng chứng và quyết toán riêng:** ảnh đến chậm làm hồ sơ giao A chưa đủ, nhưng không xóa việc Lan đã khai thu tiền. Số đã thu, số đã nộp và số còn phải thu cho kiện B được đối chiếu riêng, tránh che chênh lệch tiền mặt.

Nhánh ngoại lệ của mẫu là ảnh đến sau và chênh lệch nộp tiền. Nếu ảnh không đạt yêu cầu, hồ sơ A tiếp tục chờ xử lý có người phụ trách; không tự yêu cầu khách trả tiền hoặc nhận hàng lần hai. Các giá trị thời hạn cụ thể cần được doanh nghiệp phê duyệt trước triển khai, không được suy ra từ ví dụ này.

## 7. Hàng chờ, trách nhiệm cuối ca và các ngoại lệ vận hành

### Không để kết quả ngoại tuyến biến thành công việc vô chủ

Hàng chờ cần phục vụ ít nhất hai nhóm:

- Nhân viên giao thấy việc gì đã lưu, việc gì còn thiếu và phải làm gì trước khi kết thúc ca.
- Điều phối hoặc trưởng ca thấy tuyến nào chưa báo đủ, bản ghi nào đang vướng và có kiện hoặc tiền nào cần chốt trách nhiệm.

Không có dữ liệu gửi về không chứng minh nhân viên chưa đi giao. Báo cáo điều hành nên phân biệt “chưa có kết quả tại trung tâm” với “đã xác nhận chưa thực hiện”. Khi có thông tin mất kết nối, điều phối cần cách đánh dấu tình trạng chờ cập nhật thay vì tự động phân công trùng.

### Checklist nghiệp vụ trước khi chốt ca

- Số lần giao có kết quả trên máy đã được trung tâm xác nhận đến đâu?
- Có bản ghi chưa rõ đã gửi được hay chưa, ảnh chưa nhận đủ hoặc kết quả bị từ chối không?
- Số kiện nhân viên còn giữ có khớp với phần chưa giao, phần đưa về và biên bản bàn giao thực tế không?
- Các khoản tiền mặt đã thu đã lên bảng kê COD đúng một lần chưa?
- Các khoản không phải tiền mặt đang ở tình trạng xác nhận nào và có bị cộng nhầm vào tiền mặt phải nộp không?
- Ai nhận xử lý từng ngoại lệ, cần bằng chứng gì và thời hạn phản hồi là khi nào?

Nếu doanh nghiệp cho phép chốt ca có điều kiện khi còn bản ghi chờ, cần có danh sách ngoại lệ và người nhận trách nhiệm. “Chốt ca có điều kiện” không có nghĩa là xóa hàng chờ hoặc mặc nhiên chấp nhận mọi kết quả chưa được kiểm tra.

### Ngoại lệ thường gặp

| Ngoại lệ | Yêu cầu nghiệp vụ cần có |
|---|---|
| Máy tắt sau khi đã lưu kết quả | Khi mở lại, khôi phục đúng bản ghi và tình trạng gửi; không yêu cầu nhập lại từ đầu |
| Không đủ dung lượng lưu bằng chứng | Báo rõ chưa lưu đủ, không đưa ra xác nhận hoàn tất gây hiểu nhầm; chuyển luồng được duyệt |
| Thiết bị hỏng hoặc thất lạc trước khi gửi | Báo ngay cho người phụ trách, đối chiếu bảng kê hàng, tiền và bằng chứng khả dụng; không coi phần chưa gửi là chưa phát sinh |
| Nhân viên chuyển thiết bị giữa ca | Đối soát bản ghi còn trên máy cũ, phân công và hàng đang giữ; không mặc định máy mới có toàn bộ lịch sử chưa gửi |
| Cần hỗ trợ bằng biểu mẫu dự phòng | Chỉ dùng nếu doanh nghiệp có quy trình được duyệt; khi nhập bổ sung phải liên kết nguồn, người nhập và kiểm tra tránh ghi hai lần |
| Người nhận báo đã trả tiền nhưng hồ sơ chưa lên | Chăm sóc khách hàng tra tình trạng chờ và phối hợp xác minh; không yêu cầu trả thêm chỉ vì trung tâm chưa nhận dữ liệu |

Thông báo cho khách hàng cũng phải theo mức xác nhận. Chẳng hạn, không gửi hai thông báo “đã giao” vì cùng một sự kiện được nhận lại. Nếu hồ sơ cần kiểm tra, nội dung không nên khẳng định đã hoàn tất toàn bộ nghĩa vụ của vận đơn.

Dữ liệu người nhận và bằng chứng chỉ nên xuất hiện cho người cần xử lý tuyến hoặc ngoại lệ tương ứng. Mất kết nối không phải lý do để sao chép ảnh hay thông tin giao hàng sang tài khoản cá nhân ngoài quy trình được duyệt. Chính sách giữ và xóa dữ liệu trên thiết bị cần được xác định cùng bộ phận có trách nhiệm, đặc biệt sau khi hồ sơ đã được trung tâm tiếp nhận đầy đủ.

## 8. Chuyển quy tắc thành tiêu chí nghiệm thu quan sát được

Tiêu chí nghiệm thu cần kiểm tra đồng thời màn hình nhân viên, lịch sử kiện, bảng điều hành và bảng kê thu hộ. Chỉ thấy một thông báo “đồng bộ thành công” là chưa đủ.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Đã có phân công và điều kiện giao hợp lệ trên máy; thiết bị mất mạng; nhân viên ghi giao đủ | Bản ghi và bằng chứng cần thiết được lưu, hiện chờ gửi; trung tâm không bị trình bày như đã xác nhận |
| AC-02 | Nhân viên quét cùng mã kiện hai lần khi chọn kiện trong một lần giao | Số kiện duy nhất không tăng; không tạo thêm lần giao hay tiền phải thu |
| AC-03 | Dùng dữ kiện `VD-410`, ghi nhận chỉ giao A | A đã giao theo khai báo, B chưa giao và còn người giữ; tiền phải thu cho phần giao là 420.000 đồng, không phải 700.000 đồng |
| AC-04 | Bản ghi đã lưu rồi ứng dụng bị đóng và mở lại khi vẫn mất mạng | Nội dung và mã bản ghi còn nguyên; nhân viên nhìn thấy việc đang chờ, không phải nhập lại |
| AC-05 | Trung tâm đã nhận kết quả nhưng thiết bị chưa nhận được xác nhận, sau đó gửi lại | Trả cùng kết quả xử lý; số lần giao, số kiện đã giao và COD không tăng lần hai |
| AC-06 | Kết quả đến trước bằng chứng | Trạng thái hồ sơ chỉ rõ thiếu bằng chứng; không khẳng định hồ sơ đầy đủ và không làm mất bản ghi kết quả |
| AC-07 | Lượt quét đang đi giao đến sau kết quả giao đã được chấp nhận trong cùng lần giao | Lưu thêm diễn biến nhưng không kéo kiện về đang đi giao, không phát sinh giao lại tự động |
| AC-08 | Hai bản ghi khác mã cùng khai đã giao một kiện trong cùng nghĩa vụ giao | Phát hiện khả năng trùng hoặc xung đột; không tự cộng đôi tiền; có hồ sơ để người phụ trách xử lý |
| AC-09 | Nhân viên nhập thực thu khác số phải thu cho phần giao | Thực thi đúng luồng không cho chốt thông thường hoặc lưu ngoại lệ được duyệt; không tự sửa số phải thu để khớp |
| AC-10 | B được đưa về điểm giao nhận sau `LG-410-1` | Chỉ chuyển trách nhiệm giữ B khi có xác nhận bàn giao thực tế; thao tác gửi kết quả không thay thế xác nhận đó |
| AC-11 | Một đợt gửi có bản ghi được chấp nhận và bản ghi phải đối soát | Hiển thị riêng từng kết quả; phần cần xử lý không bị che bởi thông báo thành công của cả đợt |
| AC-12 | Người có thẩm quyền chấp nhận điều chỉnh một kết quả sai | Truy ra bản ghi gốc, nội dung điều chỉnh, người quyết định và tác động tới kiện, COD, báo cáo |

Các ngưỡng như số phút được làm việc với dữ liệu cũ, thời hạn bổ sung bằng chứng và thời hạn giải quyết chênh lệch cần có chủ sở hữu phê duyệt. Không để đội phát triển tự suy ra các giá trị này từ tên trạng thái hoặc từ thời gian gửi dữ liệu trung bình.

Một số cách diễn đạt cần sửa ngay trong yêu cầu:

- “Có mạng thì cập nhật trạng thái mới nhất” → nêu rõ cách nhận diện bản ghi, quan hệ lần giao và xử lý sự kiện đến muộn.
- “Giao thành công thì đóng đơn” → xác định thành công ở cấp kiện, vận đơn hay lần giao; còn kiện, COD hoặc bàn giao nào chưa xong.
- “Đã thu tiền thì tự lên bảng kê” → nêu điều kiện ghi bảng kê, cách không ghi trùng, phân biệt tiền mặt với các phương thức khác và luồng điều chỉnh.
- “Gửi lỗi thì nhập lại” → phân biệt chưa gửi, chưa rõ đã nhận và bị từ chối nghiệp vụ; dùng lại bản ghi đã lưu nếu đó vẫn là cùng sự kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Hiện “Hoàn tất” ngay khi đóng biểu mẫu ngoại tuyến | Gộp lưu tại máy với được trung tâm chấp nhận; nhân viên có thể chốt ca khi ảnh chưa lưu hoặc hồ sơ chưa gửi | Chỉ xác nhận đã lưu sau kiểm tra lưu đủ; hiển thị riêng “Chờ gửi”, “Chờ bằng chứng”, “Đã chấp nhận” và phần việc tiếp theo |
| Mỗi lần gửi lại sinh mã sự kiện mới và cộng thêm COD | Coi lần truyền là một lần thu; tiền phải nộp bị nhân đôi | Gửi lại giữ nguyên mã sự kiện của bản ghi đã lưu; cùng sự kiện chỉ có một tác động hàng, một khoản thu và cùng tham chiếu kết quả |
| Lấy bản ghi đến trung tâm sau cùng làm kết quả hiện tại | Nhầm giờ nhận với diễn biến giao; lượt quét cũ có thể đưa kiện đã giao trở lại đang đi giao | Đối chiếu lần giao, loại hành động, hồ sơ bàn giao và kết quả đã chấp nhận; lưu lượt quét muộn vào lịch sử, không tự kéo lùi trạng thái |
| Giao một phần nhưng vẫn tính toàn bộ COD của vận đơn là tiền nhân viên phải nộp | Không có phân bổ khoản thu đã duyệt cho phần giao; phần chưa thu bị biến thành thất thoát | Tách COD phần đã giao, phần chưa giao, thực thu và thực nộp. Với mẫu `VD-410`: phải đối soát 420.000 đồng đã thu, không phải 700.000 đồng |
| Nhận dữ liệu kết quả là mặc định ảnh đã đủ | Bằng chứng có thể đến sau; chăm sóc khách hàng nhìn thấy một hồ sơ được báo hoàn chỉnh sai thực tế | Quản lý trạng thái bằng chứng độc lập; liên kết đúng kiện và lần giao, chỉ xác nhận đủ sau kiểm tra theo chính sách |
| Đồng bộ xong là tự chuyển trách nhiệm kiện chưa giao về kho | Nhầm chuyển thông tin với chuyển hàng vật lý; không ai chịu trách nhiệm khi thiếu kiện | Giữ người chịu trách nhiệm cũ cho đến xác nhận bên nhận bàn giao; đối chiếu số kiện thực nhận và biên bản bàn giao |
| Sửa số đã thu cho bằng số đã nộp để bảng kê hết lệch | Xóa dấu vết thu thực tế và che khoản thiếu nộp; khó xác định trách nhiệm cuối ca | Giữ khoản thu gốc, ghi số nộp theo chứng từ; mở chênh lệch và luồng điều chỉnh có thẩm quyền. 420.000 − 400.000 = 20.000 đồng cần xử lý, không sửa thành đã thu 400.000 đồng |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với `VD-410`; không cộng hàng hoặc tiền giữa các bài. Các chính sách nêu trong từng đề chỉ dùng cho bài đó.

### Bài 1. Tách kết quả giao khỏi tình trạng gửi

**Đầu vào:** `DH-610` có một vận đơn `VD-610`, một kiện `K-610`, không có COD. Nhân viên Minh nhận kiện theo bảng kê và thực hiện `LG-610-1`. Điều kiện giao có sẵn, cho phép ghi ngoại tuyến; người nhận đã nhận kiện, ký nhận hợp lệ. Bản ghi `SK-610-1` và bằng chứng đã lưu trên thiết bị nhưng chưa gửi về trung tâm.

**Yêu cầu đầu ra:** Lập bảng bốn dòng mô tả kết quả tại hiện trường, tình trạng gửi, tình trạng xử lý ở trung tâm và người giữ kiện thực tế. Viết một thông báo trên thiết bị và liệt kê ít nhất sáu nhóm dữ liệu cần bảo toàn để vận hành kiểm chứng sau khi có mạng. Không suy từ “không có COD” thành thiếu trường xác định nghĩa vụ thu.

### Bài 2. Kiểm soát quét trùng và gửi lại

**Đầu vào:** `VD-620` có `K-620-A` và `K-620-B`, giao đủ trong `LG-620-1`. COD của A là 160.000 đồng, B là 240.000 đồng; nhân viên nhận đủ 400.000 đồng tiền mặt. Nhật ký chọn kiện ghi A, A, B. Kết quả và bằng chứng đều đầy đủ, hợp lệ, mang mã `SK-620-1`. Trung tâm nhận cùng bản ghi này hai lần với nội dung không đổi vì thiết bị chưa nhận được xác nhận lần đầu.

**Yêu cầu đầu ra:** Tính số lượt quét giữ trong nhật ký, số kiện duy nhất, số lần giao, số sự kiện kết quả có tác động và tổng COD ghi nhận. Viết hai tiêu chí Given–When–Then cho quét trùng và gửi lại; nêu cách xử lý nếu sau đó xuất hiện mã sự kiện khác cũng khai giao A trong chính nghĩa vụ này.

### Bài 3. Phân tích dữ liệu đến muộn

**Đầu vào:** `VD-630` chỉ có `K-630`, không có COD. Lần giao `LG-630-0` hôm trước đã giao thất bại, hàng được bàn giao lại điểm giao nhận. Hôm nay có bàn giao hợp lệ để thực hiện `LG-630-1`. Bảng sau là dữ kiện mô phỏng nghiệp vụ, không phải hướng dẫn can thiệp đồng hồ:

| Bản ghi | Thời điểm nghiệp vụ được ghi nhận | Thời điểm trung tâm nhận | Nội dung |
|---|---|---|---|
| `SK-630-KQ` | Hôm nay 15:05 | Hôm nay 15:20 | Giao thành công ở `LG-630-1`, bằng chứng đã kiểm tra đạt và trung tâm chấp nhận |
| `SK-630-Q` | Hôm nay 14:40 | Hôm nay 15:30 | Quét đang đi giao của `LG-630-1` |
| `SK-630-CU` | Hôm trước 16:10 | Hôm nay 15:35 | Giao thất bại của `LG-630-0`, không phải yêu cầu điều chỉnh |

**Yêu cầu đầu ra:** Xác định trạng thái hiện tại của kiện và kết quả từng lần giao sau cả ba lượt nhận. Giải thích cách giữ hai mốc thời gian và quan hệ bàn giao; viết một tiêu chí nghiệm thu ngăn phân công giao lại chỉ vì hai bản ghi cũ tới muộn.

### Bài 4. Thiết kế nghiệm thu giao một phần và chênh lệch cuối ca

**Đầu vào:** `VD-640` có A, B, C tương ứng các mã `K-640-A`, `K-640-B`, `K-640-C`; COD đã duyệt lần lượt là 180.000, 270.000 và 150.000 đồng, không có phí. Nhân viên Hòa đã nhận cả ba kiện, được phép giao từng kiện trong `LG-640-1`. Hòa giao A và B, nhận đủ 450.000 đồng tiền mặt; C chưa giao vì người nhận chưa nhận phần này. Kết quả `SK-640-1` được lưu và gửi lại cùng nội dung hai lần. Trung tâm đã nhận ảnh A đạt yêu cầu, ảnh B còn chờ; C còn do Hòa giữ. Cuối ca Hòa nộp 420.000 đồng có chứng từ.

**Chính sách áp dụng trong đề:** Kết quả giao được kiểm tra riêng từng kiện; thiếu ảnh B không ngăn chấp nhận A. Số tiền đã khai thu được ghi đúng một lần vào bảng kê tạm dù hồ sơ bằng chứng chưa đủ, chưa coi là quyết toán. Chỉ chuyển trách nhiệm C khi điểm giao nhận xác nhận nhận hàng. Chốt ca khi có ngoại lệ chỉ được phép sau khi trưởng ca nhận xử lý phần hàng, bộ phận COD nhận chênh lệch và người quản lý hồ sơ nhận việc bổ sung ảnh.

**Yêu cầu đầu ra:** Lập bảng kết quả từng kiện, bảng đối chiếu phải thu cho phần giao/thực thu/thực nộp/chênh lệch/phần chưa thu. Đề xuất năm quy tắc và bốn tiêu chí Given–When–Then bao phủ gửi lại, ảnh chậm, hàng còn giữ và chênh lệch; chỉ rõ điều kiện nào chưa đủ để kết thúc toàn bộ hồ sơ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Góc nhìn | Kết quả đúng |
|---|---|
| Hiện trường | `K-610` đã bàn giao cho người nhận theo ghi nhận trong `LG-610-1` |
| Gửi dữ liệu | `SK-610-1` và bằng chứng đã lưu trên máy, đang chờ gửi |
| Xử lý trung tâm | Chưa tiếp nhận, chưa đưa ra quyết định chấp nhận |
| Giữ kiện thực tế | Người nhận đang giữ kiện; không hiển thị kiện vẫn nằm trên xe chỉ vì chưa đồng bộ |

Thông báo phù hợp: “Đã lưu kết quả giao K-610 và ký nhận trên thiết bị. Chờ gửi về trung tâm.” Cần bảo toàn: mã sự kiện/lần giao; liên kết vận đơn/kiện; nhân viên và tham chiếu phân công, bàn giao; kết quả giao; thời điểm ghi nhận; bằng chứng; căn cứ điều kiện giao và chỉ dấu không có nghĩa vụ COD; tình trạng gửi. Không nhập lại cùng sự việc khi có mạng, vì bản ghi gốc đã tồn tại.

### Bài 2

- Có **3 lượt quét**, **2 kiện duy nhất**, **1 lần giao**, **1 sự kiện kết quả có tác động**; COD là **400.000 đồng**, không phải 800.000 đồng.
- **Given** A đã có trong danh sách chọn của `LG-620-1`, **When** quét lại A, **Then** danh sách vẫn có một A; lịch sử có thể giữ thêm lượt quét để đối chiếu.
- **Given** `SK-620-1` đã được xử lý, **When** nhận lại cùng mã và nội dung, **Then** trả quyết định đã có, số kiện giao vẫn là hai và COD vẫn là 400.000 đồng.
- Mã sự kiện khác cùng khai giao A cần được phát hiện là khả năng trùng nghĩa vụ hoặc xung đột. Giữ cả dấu vết, chưa cộng thêm tiền hay số kiện và giao người kiểm tra; khác mã không chứng minh đã có thêm một lần giao thật.

### Bài 3

`K-630` giữ kết quả đã giao được chấp nhận. `LG-630-1` giao thành công; `LG-630-0` vẫn giao thất bại trong lịch sử. `SK-630-Q` chỉ bổ sung diễn biến trước kết quả hôm nay; `SK-630-CU` thuộc lần giao khác đã có bàn giao trung gian. Không có yêu cầu điều chỉnh được duyệt để đảo ngược kết quả hiện tại.

Giữ riêng thời điểm nghiệp vụ và thời điểm nhận cho cả ba bản ghi. Thứ tự đến không thay thế quan hệ giữa hai lần giao và hồ sơ bàn giao; khi phát hiện lệch thời gian gây mâu thuẫn thì đối soát, không tự sửa mốc.

**Given** kiện đã giao được chấp nhận trong `LG-630-1` và lịch sử bàn giao hợp lệ, **When** nhận lượt quét cũ của lần này rồi nhận kết quả thất bại của `LG-630-0`, **Then** lưu vào đúng lịch sử lần giao, không kéo kiện về chưa giao và không tự phân công một lần giao mới.

### Bài 4

| Kiện | Kết quả hiện trường | Xử lý trung tâm và trách nhiệm |
|---|---|---|
| A | Đã giao | Bằng chứng đủ, chấp nhận kết quả; người nhận giữ kiện |
| B | Đã giao theo khai báo | Hồ sơ chờ ảnh, không coi chưa giao chỉ vì ảnh chưa đến; theo dõi người nhận theo khai báo và giao việc bổ sung hồ sơ |
| C | Chưa giao | Hòa còn chịu trách nhiệm đến khi có xác nhận nhận bàn giao |

| Khoản đối chiếu | Số tiền |
|---|---:|
| COD toàn vận đơn nếu giao đủ | 600.000 đồng |
| Phải thu cho A và B đã giao | 450.000 đồng |
| Thực thu ghi bảng kê tạm đúng một lần | 450.000 đồng |
| Thực nộp theo chứng từ | 420.000 đồng |
| Chênh lệch thực thu trừ thực nộp | 30.000 đồng |
| Chưa thu do C chưa giao | 150.000 đồng |

Năm quy tắc: (1) kết quả lần giao là giao một phần, không đóng vận đơn; (2) cùng `SK-640-1` chỉ ghi một khoản thu; (3) xử lý bằng chứng theo kiện, A được chấp nhận còn B chờ ảnh; (4) giữ trách nhiệm C ở Hòa đến khi có xác nhận bàn giao; (5) giữ số thu 450.000 đồng, ghi số nộp 420.000 đồng và mở đối soát 30.000 đồng. Không đưa 150.000 đồng của C vào khoản thiếu nộp.

Bốn tiêu chí nghiệm thu:

1. **Given** đã nhận `SK-640-1`, **When** nhận lại cùng bản ghi, **Then** COD tạm vẫn là 450.000 đồng, không tăng thành 900.000 đồng.
2. **Given** ảnh A đạt và ảnh B chưa tới, **When** kiểm tra hồ sơ, **Then** A được chấp nhận, B chờ bằng chứng; khoản đã khai thu vẫn tồn tại, chưa quyết toán.
3. **Given** C chưa giao và chưa được điểm giao nhận xác nhận nhận lại, **When** đồng bộ hoàn tất, **Then** Hòa vẫn chịu trách nhiệm C, có việc bàn giao còn mở.
4. **Given** thu 450.000 đồng và nộp 420.000 đồng, **When** đối chiếu cuối ca, **Then** giữ hai số gốc, mở chênh lệch 30.000 đồng; chỉ cho chốt ca có điều kiện khi các bên được nêu trong đề đã nhận việc tương ứng.

Chưa thể kết thúc toàn bộ hồ sơ vì B thiếu ảnh, C chưa hoàn tất xử lý và bàn giao, chênh lệch COD chưa được giải quyết. Chốt ca có điều kiện chỉ chuyển việc có trách nhiệm rõ ràng, không xóa các nghĩa vụ này.

</details>

## Câu hỏi tự kiểm tra

Vẫn sử dụng đúng dữ kiện `VD-410` ở mục 6, không cộng thêm một ca độc lập:

1. Lan đã giao A và thu 420.000 đồng. Máy ghi “Đã lưu trên thiết bị”, còn trung tâm chưa có kết quả. Điều phối có được kết luận A chưa giao và phân công người khác giao A ngay không? Cần nhìn thêm thông tin nào?
2. Trung tâm nhận hai lần cùng một bản ghi kết quả rồi mới nhận ảnh. Trước và sau khi có ảnh, phần nào của hồ sơ thay đổi? Khoản thu trên bảng kê phải là bao nhiêu?
3. Một lượt quét A cũ đến muộn. Có được đưa A trở lại danh sách kiện chưa giao không? Vì sao?
4. Lan bàn giao B tại điểm giao nhận nhưng chưa có xác nhận của người nhận bàn giao. Có thể kết luận Lan đã hết trách nhiệm giữ B chỉ từ việc ứng dụng đã đồng bộ không?
5. Cuối ca, Lan nộp 400.000 đồng cho khoản thu tiền mặt 420.000 đồng này. Phần 280.000 đồng của B có nằm trong chênh lệch tiền mặt phải đối soát của lần giao này không?
6. “Chờ đồng bộ” mô tả kiện đang ở đâu hay tình trạng của bản ghi? Vì sao không nên dùng nhãn đó thay cho kết quả giao của A?
7. Khi có mạng lại, vì sao phải giữ nguyên mã sự kiện và mã lần giao của kết quả đã lưu? Khi nào mới có một mã lần giao khác?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không được suy từ thiếu dữ liệu trung tâm thành chưa giao. Cần kiểm tra tình trạng kết nối, bản ghi trên máy, phân công và tình trạng hàng trước khi quyết định giao tiếp. Nếu có nguy cơ phân công trùng, điều phối phải làm rõ trước.
2. Hai lần nhận cùng bản ghi chỉ tạo một tác động. Khi chưa có ảnh, phải thấy rõ bằng chứng còn thiếu; khi ảnh đến và đáp ứng quy tắc mới hoàn tất phần kiểm tra tương ứng. COD ghi nhận cho phần đã giao vẫn là 420.000 đồng, không tăng thành 840.000 đồng.
3. Không. Lượt quét bổ sung lịch sử của cùng lần giao, không đảo ngược kết quả đã được chấp nhận.
4. Không. Cần xác nhận bàn giao vật lý để chuyển trách nhiệm theo quy trình. Gửi dữ liệu chỉ chuyển thông tin.
5. Chênh lệch của khoản đã thu là 420.000 − 400.000 = 20.000 đồng. Khoản 280.000 đồng chưa thu do B chưa giao không phải chênh lệch tiền mặt đã thu của Lan trong tình huống này.
6. Đây là tình trạng bản ghi, không phải vị trí kiện. A có thể đã ở chỗ người nhận trong khi thông tin còn trên máy; dùng nhãn này thay kết quả giao sẽ gây nhầm là hàng chưa được bàn giao.
7. Giữ nguyên để trung tâm nhận diện đúng cùng sự việc và không nhân đôi kết quả hoặc tiền. Chỉ khi điều phối tổ chức một lần giao khác theo phân công mới thì mới dùng mã lần giao khác; gửi lại vì kết nối gián đoạn không phải lần giao mới.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận phạm vi dịch vụ được ghi ngoại tuyến và những quyết định phải dừng để xin xử lý ngoại lệ khi thiếu thông tin.
- [ ] Kiểm tra dữ liệu đầu ca có kiện thực nhận, điều kiện giao, căn cứ COD cho từng phần giao và thời điểm cập nhật gần nhất.
- [ ] Chọn, quét lặp một mã kiện trong cùng lần giao không làm tăng số kiện duy nhất, số lần giao hoặc khoản phải thu.
- [ ] Sau xác nhận lưu và mở lại ứng dụng khi vẫn mất mạng, mã bản ghi, kết quả, tiền và bằng chứng đã lưu còn nguyên.
- [ ] Lỗi lưu bản ghi hoặc ảnh được thông báo đúng phần chưa lưu; không xuất hiện thông báo hoàn tất gây hiểu nhầm.
- [ ] Nhận lại cùng sự kiện không tăng hàng đã giao, COD hay số thông báo giao thành công; mã khác trùng nghĩa vụ được đưa vào kiểm tra.
- [ ] Nhận kết quả trước ảnh tạo tình trạng chờ bằng chứng, không làm mất kết quả và không báo hồ sơ đủ trước khi kiểm tra ảnh.
- [ ] Lượt quét cũ và kết quả của lần giao cũ được lưu đúng lịch sử, không tự kéo lùi trạng thái hiện tại hoặc tự tạo phân công giao lại.
- [ ] Giao một phần hiển thị rõ kiện đã giao, kiện chưa giao, người còn trách nhiệm giữ và COD áp dụng cho chính phần đã giao.
- [ ] Bảng kê phân biệt thực thu, thực nộp, phần chưa đến nghĩa vụ thu và chênh lệch; điều chỉnh có tham chiếu bản gốc, lý do và người quyết định.
- [ ] Chỉ chuyển trách nhiệm kiện khi có xác nhận bàn giao; chốt ca có điều kiện có danh sách việc mở và người nhận xử lý hàng, tiền, bằng chứng.
- [ ] Màn hình, bảng điều hành và dữ liệu bằng chứng chỉ cho người phụ trách xem phần cần thiết; việc giữ và xóa dữ liệu thiết bị theo chính sách đã duyệt.

## Ghi nhớ

Điểm cốt lõi là thiết kế để **không mất sự thật hiện trường, không nhân đôi tác động và không đánh đồng đã gửi dữ liệu với đã hoàn tất trách nhiệm**. Khi ba điều này được thể hiện rõ ở cấp kiện, vận đơn, lần giao và COD, mất mạng trở thành một trạng thái vận hành có kiểm soát thay vì nguồn phát sinh sai lệch âm thầm.

## Tài liệu tham khảo

1. [GS1 EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/2.0.0/)  
   Tra mô hình sự kiện chuỗi cung ứng, nhận diện đối tượng, `eventTime`, `recordTime` và khai báo sửa sai; dùng để phân biệt lúc nghiệp vụ xảy ra với lúc hệ thống ghi nhận. Chuẩn không tự quyết định chính sách COD hoặc quyền giao ngoại tuyến của doanh nghiệp.
2. [GS1 Core Business Vocabulary Standard 2.0](https://ref.gs1.org/standards/cbv/2.0.0/)  
   Tra từ vựng bước nghiệp vụ và tình trạng đối tượng khi chuẩn hóa nhật ký quét, nhận hàng, chuyển giao; đối chiếu ý nghĩa thay vì dùng một thứ hạng trạng thái đơn giản cho mọi sự kiện.
3. [Android Developers: Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)  
   Tra sự khác biệt giữa dữ liệu cục bộ và dữ liệu mạng, hàng chờ cập nhật và giải quyết xung đột; BA dùng để đặt yêu cầu vận hành về lưu bền, chờ gửi và xác nhận, không coi tài liệu là quy định giao nhận hoặc quyết toán tiền.
