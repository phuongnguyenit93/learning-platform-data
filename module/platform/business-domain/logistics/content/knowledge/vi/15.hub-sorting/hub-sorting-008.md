# Quản lý kiện tồn tại cửa chia và kiện chưa xác định được đích

> **Trọng tâm bài học:** Theo dõi từng kiện còn tại cửa chia hoặc chưa rõ đích bằng vị trí đã xác nhận, hồ sơ xử lý và người chịu trách nhiệm. **Nguyên tắc cốt lõi:** Chỉ giảm tồn theo chuyển động hoặc bàn giao được chấp nhận; xác minh được đích, chuyển ra cửa và rời hub là ba kết quả khác nhau, không được dùng thay nhau.

## Mục tiêu học tập

- Phân biệt kiện tồn tại cửa, kiện chưa xác định đích và kiện đã có đích nhưng còn bị giữ.
- Thiết kế dữ liệu vị trí, căn cứ xác minh và trách nhiệm để truy vết một kiện qua các lần chuyển nội bộ.
- Áp dụng quy tắc chấp nhận sự kiện khi quét trùng, cập nhật sai thứ tự hoặc đồng bộ sau mất kết nối.
- Tính và đối soát tồn theo mã kiện, phân biệt chênh lệch tổng với chênh lệch vị trí.
- Viết tiêu chí nghiệm thu cho xuất một phần, liên kết mã tạm và giải phóng kiện còn ngoại lệ độc lập.

## 1. Vấn đề cần kiểm soát tại hub

Một kiện đã được quét vào hub chưa chắc đã sẵn sàng lên chuyến. Kiện có thể đang nằm ở cửa chia nhưng hết chỗ trên chuyến gần nhất, bị chuyển nhầm cửa, thiếu thông tin định tuyến hoặc mang nhãn không đọc được. Nếu chỉ theo dõi trạng thái “đã đến hub”, bộ phận điều hành không biết kiện đang ở đâu, ai giữ, vì sao chưa đi và phải xử lý trước thời hạn nào.

Trong bài này, **kiện tồn tại cửa chia** là kiện đã được ghi nhận ở một cửa hoặc vùng chờ gắn với cửa nhưng chưa có sự kiện bàn giao ra hợp lệ. “Tồn” là sự hiện diện chưa được giải phóng, không tự động có nghĩa là quá hạn. **Kiện chưa xác định được đích** là kiện chưa có đủ căn cứ đáng tin cậy để chọn điểm xử lý kế tiếp. Hai tập hợp có thể giao nhau: kiện nằm ở cửa C07 vẫn có thể đang chờ xác minh đích, còn kiện có đích rõ ràng vẫn có thể tồn do thiếu tải vận chuyển.

Mục tiêu phân tích nghiệp vụ là thiết kế được quy trình mà tại mọi thời điểm:

- Mỗi kiện có một vị trí được xác nhận gần nhất, một bên chịu trách nhiệm và một tình trạng xử lý rõ ràng.
- Không lấy suy đoán về tuyến thay cho thông tin định tuyến đã được xác minh.
- Kiện không bị đếm thêm vì quét trùng, không “biến mất” vì chuyển vùng nội bộ và không được kết luận đã rời hub chỉ vì đã xếp vào danh sách dự kiến.
- Kiện chậm hoặc chưa rõ đích được ưu tiên, theo dõi và bàn giao qua ca cho đến khi có kết quả kiểm chứng được.

Các mã hub, cửa, kiện, thời hạn và số lượng dưới đây là ví dụ học tập. Doanh nghiệp phải xác nhận cấu hình thực tế; không coi chúng là chuẩn áp dụng chung.

## 2. Đối tượng nghiệp vụ và ranh giới trạng thái

### 2.1. Phân biệt đúng đơn vị theo dõi

| Đối tượng | Ý nghĩa trong xử lý tại hub | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu giao nhận hoặc giao dịch của khách hàng | Một kiện tồn không có nghĩa toàn bộ đơn chưa đến hub |
| Kiện hàng | Đơn vị vật lý được kiểm đếm, đặt tại cửa và bàn giao | Hai lần quét không có nghĩa có hai kiện |
| Vận đơn | Hồ sơ vận chuyển theo mô hình của doanh nghiệp, liên kết dịch vụ, người gửi, người nhận và các kiện | Mã vận đơn không mặc nhiên phân biệt được từng kiện của lô nhiều kiện |
| Chuyến/bao/lồng vận chuyển | Phương tiện hoặc đơn vị gom dùng để trung chuyển và bàn giao | Đã gán kiện vào chuyến không có nghĩa kiện đã được chất lên hoặc chuyến đã nhận |
| Lần giao | Một lần thực hiện giao tại chặng cuối, có kết quả và bằng chứng riêng | Đổi cửa tại hub không tạo một lần giao mới |

Nếu một vận đơn có ba kiện, hệ thống phải nhận diện được từng kiện hoặc từng đơn vị con theo quy tắc đã thống nhất. Nếu cả ba chỉ có cùng một mã mà không phân biệt được vật lý, BA phải ghi nhận giới hạn này trước khi thiết kế chống quét trùng hay báo cáo tồn theo kiện.

**Đích cần tìm tại hub là điểm đi tiếp**, chẳng hạn hub kế tiếp, bưu cục giao hoặc tuyến chia hợp lệ theo dịch vụ và thời điểm. Địa chỉ người nhận là một đầu vào, không phải lúc nào cũng chính là mã đích dùng trên cửa chia. Cửa C07 là vị trí xử lý; tuyến T12 là hướng vận hành. Khi đổi sơ đồ cửa theo ca, hai khái niệm này càng không được đồng nhất.

### 2.2. Tách các chiều thông tin

Không nên ép mọi tình huống vào một trường trạng thái duy nhất. Một kiện có thể đồng thời có:

| Chiều thông tin | Ví dụ giá trị | Câu hỏi trả lời |
|---|---|---|
| Vị trí xác nhận gần nhất | Hub HB01, cửa C07, ô chờ C07-B | Kiện được xác nhận ở đâu? |
| Trách nhiệm giữ kiện | Tổ chia ca đêm | Ai phải tìm và bàn giao kiện? |
| Mức xác định đích | Đã xác minh / chờ xác minh / xung đột | Có thể chọn hướng đi tiếp chưa? |
| Tiến trình tại hub | Chờ chia / chờ chuyến / đang xử lý ngoại lệ / đã bàn giao ra | Kiện đang ở bước nào? |
| Cờ ngăn xuất | Thiếu định danh, nhãn mâu thuẫn, yêu cầu giữ hợp lệ | Có được phép xuất khỏi hub không? |
| Mức cảnh báo | Bình thường / gần ngưỡng / quá ngưỡng | Cần ưu tiên đến đâu? |

Vị trí gần nhất không phải bảo đảm kiện đang ở đó mãi. Cần hiển thị cả thời điểm quét, độ mới của thông tin và dấu hiệu chưa đồng bộ. Cũng không được đồng nhất “đã xác minh đích” với “được phép xuất”: kiện còn cờ giữ hợp lệ vẫn phải chờ.

## 3. Phân loại tồn và tổ chức khu vực xử lý

### 3.1. Mã nguyên nhân phải dẫn đến hành động

| Nhóm nguyên nhân | Dấu hiệu | Hành động nghiệp vụ chính | Bên xử lý chính |
|---|---|---|---|
| Chờ năng lực chuyến | Đích hợp lệ, cửa đúng, không còn tải hoặc đã lỡ đợt gom | Xếp chuyến kế tiếp được phép, đánh giá nguy cơ trễ | Điều hành trung chuyển |
| Sai cửa hoặc sơ đồ cửa đã đổi | Tuyến hiện tại không khớp cửa | Xác minh phiên bản phân cửa, chuyển có xác nhận | Giám sát chia chọn |
| Chưa nhận diện được kiện | Mã không đọc được hoặc nhãn hỏng | Đưa vào vùng ngoại lệ, gắn mã tiếp nhận tạm và đối chiếu | Tổ xử lý ngoại lệ |
| Đã nhận diện nhưng thiếu đích | Có mã kiện, thiếu hoặc chưa đồng bộ dữ liệu tuyến | Tra cứu hồ sơ, kiểm tra nguồn dữ liệu, yêu cầu bộ phận có thẩm quyền xác nhận | Tổ ngoại lệ phối hợp dữ liệu vận hành |
| Nhiều đích mâu thuẫn | Nhãn ngoài khác dữ liệu, hai nhãn còn hiệu lực chưa rõ | Giữ kiện, đối chiếu lịch sử và xác nhận đích đúng | Giám sát được phân quyền |
| Có yêu cầu giữ khác | Chứng từ thiếu, bao bì cần kiểm tra hoặc chỉ thị giữ hợp lệ | Xử lý đúng quy trình ngoại lệ liên quan | Bên phụ trách nguyên nhân giữ |
| Không thấy kiện theo sổ | Hệ thống ghi tại cửa nhưng kiểm đếm không có | Mở tra soát chênh lệch, kiểm tra lần bàn giao gần nhất | Giám sát ca và bên giữ kiện |

“Khác” chỉ nên là lựa chọn tạm có mô tả bắt buộc và người tiếp nhận, không phải nơi gom mọi tồn đọng. Có thể lưu một nguyên nhân chính để phân công và nhiều yếu tố phụ để phân tích. Khi nguyên nhân thay đổi, giữ lịch sử thay vì ghi đè khiến thời gian chậm ban đầu bị che mất.

### 3.2. Khu ngoại lệ là vị trí có kiểm soát

Hub nên có vùng chờ xác minh được đánh mã, có sức chứa và người quản lý. Kiện rời cửa để đưa vào vùng này phải có sự kiện chuyển vị trí, không chỉ có lời nhắn “đã chuyển tổ xử lý”. Trong bài, dùng mã **UX** cho vùng chờ xác minh tại HB01.

Đối với kiện mất nhãn, mã tiếp nhận tạm cần duy nhất trong phạm vi đã quy định, gắn được với vật lý và được ghi rõ là **chưa xác định danh tính chính thức**. Khi tìm thấy mã kiện thật, hệ thống liên kết hai mã, lưu người xác nhận và căn cứ. Không tạo thêm một kiện thương mại mới rồi bỏ lại hồ sơ tạm trong tồn.

Ảnh nhãn hoặc ảnh bao bì có thể hỗ trợ nhận diện nếu được phép. Chỉ thu thập thông tin cần thiết; màn hình theo dõi tồn chung không cần công khai toàn bộ số điện thoại hay địa chỉ người nhận. Không tự mở kiện chỉ để tìm đích; nếu cần kiểm tra bên trong thì phải theo quy trình và thẩm quyền riêng của doanh nghiệp.

## 4. Luồng xử lý từ phát hiện đến đóng hồ sơ

Sơ đồ sau tách việc ghi nhận quan sát, xác minh đích và bàn giao ra. Nhánh chưa được chấp nhận không được tự thay đổi tồn trung tâm, dù vận hành vẫn phải quản lý kiện thật tại vị trí đã di chuyển.

```mermaid
flowchart TD
    A["Quét kiện tại vị trí thực tế"] --> B{"Đủ dữ kiện để chấp nhận?"}
    B -->|Chưa đủ hoặc chưa đồng bộ| C["Giữ dấu vết, quản lý vị trí thực và giao đối soát"]
    C --> B
    B -->|Đủ| D{"Định danh và đích đã xác minh?"}
    D -->|Chưa| E["Tiếp nhận ngoại lệ tại UX, chỉ định chủ xử lý"]
    E --> F["Xác minh định danh, đích và căn cứ"]
    F --> D
    D -->|Rồi| G{"Còn cờ giữ hoặc cửa không phù hợp?"}
    G -->|Có| H["Tiếp tục giữ hoặc xác nhận chuyển đúng cửa"]
    H --> G
    G -->|Không| I["Chấp nhận chuyển vào cửa đúng, chờ chuyến"]
    I --> J["Đối chiếu danh sách kiện thực nhận khi bàn giao"]
    J --> K{"Bàn giao ra hợp lệ từng kiện?"}
    K -->|Có| L["Giảm tồn hub đúng các kiện đã được nhận"]
    K -->|Chưa| M["Giữ tồn, ghi chênh lệch và bàn giao việc còn mở"]
```

### Bước 1: Ghi nhận sự hiện diện và nhận diện vấn đề

Nhân viên quét mã tại vị trí đã chọn trên thiết bị. Hệ thống xác định kiện, kiểm tra vị trí hiện hành, dữ liệu đích và điều kiện cửa. Một lần quét không hợp lệ vẫn cần để lại dấu vết kiểm tra, nhưng không được tự động tăng số lượng tồn hay thay trạng thái chính thức.

Nếu không nhận diện được mã, tiếp nhận theo mã tạm tại vị trí thực tế. Nếu nhận diện được nhưng không có đích, mở hồ sơ ngoại lệ gắn với chính kiện đó. Cần phân biệt **không có dữ liệu do mất kết nối** với **đã tra cứu thành công nhưng dữ liệu thiếu**; hai trường hợp có đường xử lý khác nhau.

### Bước 2: Phân luồng và giao trách nhiệm

- Kiện có đích hợp lệ, đúng cửa, không có cờ giữ: chờ chuyến được phép.
- Kiện có đích hợp lệ nhưng sai cửa: chuyển đúng cửa theo sơ đồ đang hiệu lực, có ghi nhận bên giao và nhận theo quy trình hub.
- Kiện chưa rõ đích hoặc có mâu thuẫn: chuyển UX nếu quy trình yêu cầu, ghi vị trí con và người nhận xử lý.
- Kiện không còn thấy tại nơi hệ thống ghi nhận: mở tra soát vị trí, không chuyển thành “đã xuất” để làm sạch số tồn.

Hồ sơ phải có chủ xử lý, thời điểm tiếp nhận và hạn phản hồi. Giao việc cho một tổ không nên làm mất người hoặc ca chịu trách nhiệm giám sát cuối cùng.

### Bước 3: Xác minh đích bằng chứng cứ có thứ tự ưu tiên

Căn cứ có thể gồm hồ sơ vận chuyển đã xác thực, thông tin nhãn còn hiệu lực, phiên bản định tuyến, lịch sử quét và bảng kê bàn giao đầu vào. BA phải chốt nguồn có thẩm quyền khi chúng xung đột. Ví dụ học tập: dùng dữ liệu dịch vụ và địa chỉ đã được bộ phận có thẩm quyền xác nhận, sau đó tính điểm đi tiếp theo phiên bản tuyến hợp lệ; không cho nhân viên tự chọn tuyến chỉ vì tên địa phương tương tự.

Kết quả xác minh cần lưu:

1. Kiện hoặc mã tạm đang được xử lý.
2. Đích cũ nếu có, đích được xác nhận và phạm vi thay đổi.
3. Mã lý do, căn cứ tham chiếu, người xác nhận và thời điểm.
4. Phiên bản hoặc hiệu lực của quy tắc định tuyến.
5. Các cờ giữ còn lại và bước xử lý tiếp theo.

Nếu cần hỏi người gửi hoặc bộ phận chăm sóc khách hàng, chuyển yêu cầu qua kênh được doanh nghiệp cho phép, ghi thời điểm và người nhận. Không đánh dấu “đã xác minh” chỉ vì đã gửi yêu cầu.

### Bước 4: Giải phóng khỏi vùng xử lý ngoại lệ

Xác minh được đích chỉ giải quyết vấn đề định tuyến. Trước khi chuyển ra cửa, kiểm tra cờ giữ, tuyến đang hoạt động, sức chứa cửa và điều kiện chuyến. Quét chuyển phải cập nhật giảm UX và tăng đúng cửa một lần.

Ví dụ: kiện K017 được xác minh đi T12, cửa hiện hành là C09. C07 từng phục vụ T12 ở ca trước không phải lý do chuyển K017 về C07. Nếu dữ liệu thiết bị vẫn dùng sơ đồ cũ, hệ thống phải chặn hoặc yêu cầu xác nhận ngoại lệ theo quyền đã định, không âm thầm nhận kết quả sai.

### Bước 5: Bàn giao ra và đóng đúng việc

Cần phân biệt ba mốc:

- Đã có đích xác minh: được đóng yêu cầu tìm đích nếu đủ căn cứ.
- Đã chuyển ra cửa: kết thúc lưu tại UX nhưng kiện vẫn thuộc tồn của hub.
- Đã bàn giao ra hợp lệ: kiện mới ra khỏi tập tồn tương ứng tại hub theo mốc nghiệp vụ đã chốt.

Việc tạo bảng kê dự kiến hoặc quét “xếp chuyến” chưa đủ để kết luận đã bàn giao. Doanh nghiệp cần chốt mốc chấp nhận, chẳng hạn quét xuất theo danh sách thực nhận cùng xác nhận nhận bàn giao của bên vận chuyển. Nếu có giai đoạn trung gian trên sân chờ, phải mô hình hóa vị trí và trách nhiệm đó thay vì buộc kiện ở lại cửa trên màn hình.

Bằng chứng giao hàng ở chặng cuối là bằng chứng của một lần giao, không thay thế chứng từ bàn giao tại hub. Một kiện đã đến hub cũng không phải là bằng chứng khách đã nhận hàng.

## 5. Dữ liệu, nhật ký quét và các quy tắc chuyển trạng thái

### 5.1. Dữ liệu tối thiểu để vận hành và tra soát

| Nhóm | Trường cần làm rõ |
|---|---|
| Định danh | Mã kiện, liên kết vận đơn/đơn hàng, mã tạm nếu có, số kiện thuộc lô |
| Vị trí | Hub, vùng/cửa/ô, vị trí trước và sau, thời điểm xác nhận gần nhất |
| Định tuyến | Đích kế tiếp, tuyến, phiên bản sơ đồ cửa, căn cứ xác minh |
| Ngoại lệ | Mã hồ sơ, nguyên nhân chính, cờ giữ, chủ xử lý, hạn phản hồi, kết quả |
| Bàn giao | Bên giao, bên nhận, bảng kê/chuyến, số lượng thực nhận, chênh lệch |
| Dấu vết | Mã sự kiện, thiết bị, người thực hiện, thời điểm xảy ra, thời điểm máy chủ nhận, trạng thái chấp nhận |

Tập tối thiểu không đồng nghĩa mọi trường luôn có giá trị ngay. Ví dụ một kiện mất nhãn chưa có mã kiện thật; hệ thống phải biểu diễn được tình trạng chưa biết, thay vì ép nhập mã giả vào trường chính thức.

### 5.2. Quy tắc kiểm soát cốt lõi

| Mã | Quy tắc | Kết quả cần thấy |
|---|---|---|
| QT01 | Một kiện chỉ có một vị trí hiện hành đã được chấp nhận trong cùng phạm vi quản lý | Không cùng lúc tính vào hai cửa; lịch sử vẫn giữ đủ các lần chuyển |
| QT02 | Tiếp nhận sự kiện và chấp nhận chuyển trạng thái là hai việc khác nhau | Sự kiện sai điều kiện có lý do từ chối hoặc chờ xử lý |
| QT03 | Thiếu đích hoặc đích xung đột thì chưa được gán chuyến xuất thông thường | Đưa vào luồng xác minh, không chọn ngẫu nhiên cửa mặc định |
| QT04 | Chuyển cửa/vùng phải ghi nguồn, đích và bên nhận trách nhiệm | Không có thao tác chỉ giảm tồn nguồn mà không ghi tăng đích |
| QT05 | Đích xác minh phải phù hợp sơ đồ cửa có hiệu lực tại bước xử lý | Phát hiện và xử lý trường hợp thiết bị giữ cấu hình cũ |
| QT06 | Sửa đích không xóa lịch sử đích và các lần xử lý trước | Có thể giải thích vì sao kiện đã vào cửa sai |
| QT07 | Sự kiện gửi lại cùng mã không được gây thêm tác động | Trả kết quả đã xử lý, không tăng/giảm tồn lần nữa |
| QT08 | Hai sự kiện khác mã cho cùng kiện chưa chắc là hai tác nghiệp khác nhau | Kiểm tra trạng thái và điều kiện chuyển để phân biệt quét lại với chuyển thật |
| QT09 | Không đóng hồ sơ tìm kiện chỉ bằng điều chỉnh số liệu | Cần sự kiện tìm thấy, bàn giao được xác minh hoặc kết luận theo quy trình được phê duyệt |
| QT10 | Chỉ kiện thực tế đủ điều kiện và được nhận bàn giao mới ra khỏi tồn | Xuất một phần không kéo toàn bộ lô ra khỏi hub |

### 5.3. Quét trùng, sai thứ tự và mất kết nối

**Quét trùng.** K017 đã được chuyển từ UX sang C09. Thiết bị gửi lại cùng sự kiện vì chưa nhận phản hồi. Máy chủ trả kết quả trước đó và không trừ UX lần hai. Nếu nhân viên quét lại bằng sự kiện mới khi kiện đã ở C09, hệ thống có thể ghi nhận lần kiểm tra hiện diện nhưng không coi đó là một lần chuyển UX → C09 nữa. Tuy nhiên, nếu kiện đã thực sự được chuyển trở lại UX rồi mới quay về C09, đó là một vòng chuyển hợp lệ, không được loại chỉ vì trùng mã kiện trong ngày.

**Cập nhật sai thứ tự.** Thiết bị A gửi chậm sự kiện “đặt tại C07” sau khi hệ thống đã chấp nhận bàn giao kiện lên chuyến. Không được dùng bản tin đến sau để kéo kiện trở lại C07. Cần đối chiếu chuỗi nghiệp vụ, vị trí trước/sau, mã bàn giao và quan hệ sự kiện; nếu còn mâu thuẫn thì đưa vào hàng chờ đối soát. Không chỉ dựa vào giờ trên thiết bị vì đồng hồ có thể lệch.

**Mất kết nối.** Có thể cho thiết bị lưu quét cục bộ theo chính sách hub, nhưng phải hiện rõ “chưa đồng bộ”, lưu mã sự kiện ổn định và cảnh báo cấu hình tuyến đã cũ. Cần chốt tác nghiệp nào được làm khi ngoại tuyến. Ví dụ doanh nghiệp có thể cho ghi nhận hiện diện tạm nhưng không cho giải phóng kiện đang bị giữ hoặc tự sửa đích khi chưa kiểm tra được dữ liệu trung tâm.

Khi có mạng trở lại, gửi lại an toàn và đối soát từng kết quả. Kiện chưa được máy chủ chấp nhận không được âm thầm coi là hoàn tất trong báo cáo trung tâm. Nếu kiện đã được di chuyển vật lý trong lúc mất mạng, phải ghi nhận chênh lệch và xác nhận lại trách nhiệm; từ chối bản tin không làm kiện tự quay về vị trí cũ.

Một sự kiện minh họa ở mức nghiệp vụ:

```text
Mã sự kiện: EVT-017-UX-C09
Kiện: K017
Tác nghiệp: chuyển vị trí sau xác minh đích
Nguồn: HB01/UX/U02
Đích: HB01/C09/B01
Tham chiếu xác minh: EX-017
Tuyến đã xác minh: T12
Phiên bản phân cửa: MAP-CA-02
Người giao / người nhận: NV-A / NV-B
Thời điểm xảy ra: được thiết bị ghi nhận
Thời điểm tiếp nhận: được máy chủ ghi nhận riêng
Kết quả: chấp nhận hoặc chờ đối soát, kèm lý do
```

Mẫu này dùng để làm rõ dữ kiện cần có, không quy định công nghệ triển khai. Tác động vận hành quan trọng là lần bàn giao có thể kiểm chứng, không phải định dạng bản tin được chọn.

## 6. Đối soát số tồn và xử lý bàn giao một phần

### 6.1. Đối soát theo sự kiện đã được chấp nhận

Trong cùng phạm vi và cùng mốc chốt:

```text
Tồn cuối = Tồn đầu + Nhận vào hợp lệ - Bàn giao ra hợp lệ
```

Với một cửa cụ thể, nhận vào và ra gồm cả chuyển nội bộ. Với toàn hub, chuyển giữa cửa và UX không làm thay đổi tổng tồn. Không cộng số lượt quét để suy ra số kiện; cần đếm các đơn vị vật lý định danh duy nhất theo trạng thái đã được chấp nhận.

Ví dụ chốt một ca tại HB01, giả định không có phát sinh nào khác:

| Diễn biến | Cửa C07 | Vùng UX | Tổng hai vùng |
|---|---:|---:|---:|
| Tồn đầu ca | 18 | 5 | 23 |
| Nhận thêm từ ngoài hub vào C07 | +9 | 0 | +9 |
| Bàn giao ra khỏi hub từ C07 | -12 | 0 | -12 |
| Chuyển C07 sang UX để xác minh | -3 | +3 | 0 |
| Xác minh xong, chuyển UX về C07 theo sơ đồ hiện hành | +2 | -2 | 0 |
| Tồn cuối theo sự kiện | **14** | **6** | **20** |

Kết quả C07 là 18 + 9 - 12 - 3 + 2 = 14. UX là 5 + 3 - 2 = 6. Tổng là 23 + 9 - 12 = 20. Hai kiện quay về C07 trong ví dụ đã được xác minh có tuyến phù hợp C07, không suy ra mọi kiện xử lý xong đều quay về cửa cũ.

Giả sử có bốn lần gửi lại bản tin chuyển nội bộ nhưng không có chuyển vật lý mới, tổng cuối vẫn là 20. Nếu kiểm đếm thực tế thấy C07 có 13 kiện và UX có 7, tổng hai vùng đúng 20 nhưng vẫn có chênh lệch vị trí. Không được kết luận “khớp tổng nên không có lỗi”. Cần so danh sách mã: một kiện có thể đang ở UX mà lần chuyển chưa được ghi nhận hoặc có hai sai lệch bù nhau.

### 6.2. Mốc chốt và chênh lệch

Mỗi báo cáo cần ghi rõ mốc chốt, phạm vi, trạng thái đồng bộ và cơ sở thời gian. Bản tin xảy ra trước mốc chốt nhưng đến sau có thể làm thay đổi báo cáo theo thời điểm nghiệp vụ. Doanh nghiệp phải chọn cách trình bày: báo cáo đã chốt kèm điều chỉnh, hoặc phiên bản tính lại có dấu hiệu cập nhật. Không được sửa ngầm số đã dùng bàn giao ca.

Đối soát theo mã kiện tạo ba tập cần xử lý:

- Có trên hệ thống, không thấy thực tế: tìm tại cửa lân cận, vùng đệm và bàn giao gần nhất; mở hồ sơ thiếu theo quy trình.
- Có thực tế, chưa có trên hệ thống: xác minh định danh, dữ liệu ngoại tuyến và bảng kê nhận; tiếp nhận theo quy trình, không bỏ khỏi kiểm đếm.
- Có cả hai nhưng sai vị trí, đích hoặc trách nhiệm: xác minh và lập sự kiện điều chỉnh có lý do, giữ vết cũ.

### 6.3. Xuất một phần và liên hệ với COD

Vận đơn VD-A có ba kiện A1, A2, A3. A1 và A2 đủ điều kiện được nhận bàn giao lên chuyến; A3 còn ở UX vì nhãn mâu thuẫn. Kết quả cần thể hiện hai kiện đã xuất, một kiện còn tại hub và hồ sơ A3 chưa đóng. Trạng thái tổng hợp vận đơn phải theo quy tắc “một phần” đã chốt, không được cập nhật cả ba đã xuất chỉ vì cùng vận đơn.

Không tự mở một lần giao thất bại cho A3 vì kiện chưa ra khỏi hub. Khi hàng được giao ở chặng cuối, từng lần giao và bằng chứng giao hàng được quản lý theo nghiệp vụ giao nhận riêng.

COD cũng không được chia cơ học theo số kiện. Nếu hệ thống phát hiện số tiền COD giữa hồ sơ và dữ liệu liên quan mâu thuẫn, cần chuyển xác minh theo chính sách tài chính và dịch vụ. Cờ lệch tiền phải có người xử lý riêng; tìm được đích không tự xóa cờ đó. Bảng kê thu hộ phản ánh tiền thực thu và bàn giao tiền, không chứng minh kiện đã được chuyển đúng cửa. Nếu doanh nghiệp cho phép vận chuyển trong khi chờ sửa dữ liệu COD, điều kiện cho phép và quyền phê duyệt phải được quy định rõ, không để nhân viên chia chọn tự quyết.

## 7. Ưu tiên xử lý, cảnh báo và bàn giao ca

### 7.1. Đo tuổi tồn đúng mục đích

Nên tách ít nhất ba đồng hồ:

- **Tuổi lưu tại hub:** từ mốc tiếp nhận hub được chấp nhận đến khi bàn giao ra.
- **Tuổi lưu tại vị trí:** từ lần vào cửa/vùng hiện tại đến khi rời vị trí đó.
- **Tuổi ngoại lệ:** từ khi phát hiện vấn đề đến khi có kết quả đủ điều kiện đóng.

Chuyển từ C07 sang UX không khởi động lại tuổi lưu hub. Đổi người xử lý không xóa tuổi ngoại lệ. Nếu chính sách cho dừng tính một thời hạn dịch vụ trong lúc chờ bổ sung thông tin, phải lưu khoảng dừng và lý do; tuổi lưu vật lý vẫn tiếp tục để vận hành không mất dấu kiện.

Ví dụ nội bộ có thể yêu cầu phân công hồ sơ chưa rõ đích trong 15 phút và báo giám sát khi sau 60 phút chưa có kết quả. Đây là tham số minh họa; BA cần xác nhận riêng theo ca, dịch vụ, giờ làm việc và thời điểm chuyến. Một kiện còn 20 phút đến hạn lên chuyến có thể cần ưu tiên hơn kiện đã ở cửa lâu nhưng còn nhiều thời gian phục vụ.

### 7.2. Bảng theo dõi phải giúp ra quyết định

Màn hình vận hành nên cho phép lọc theo hub, cửa, vùng ngoại lệ, tuyến, tuổi tồn, mức rủi ro lỡ chuyến, nguyên nhân, chủ xử lý và trạng thái đồng bộ. Mỗi dòng cần mở được danh sách kiện, không chỉ biểu đồ tổng.

Các chỉ số có thể dùng:

| Chỉ số | Cách hiểu và giới hạn |
|---|---|
| Số kiện đang tại cửa | Số kiện duy nhất có vị trí hiện hành ở cửa; không phải số lần quét |
| Số kiện chưa rõ đích | Đếm theo mức xác định đích, dù đang ở UX hay vị trí khác |
| Tỷ lệ quá ngưỡng | Số kiện quá ngưỡng chia số kiện thuộc tập theo dõi tại mốc chốt; nêu rõ ngưỡng |
| Thời gian xác minh đích | Từ mở đến kết quả xác minh hợp lệ; tách thời gian chờ và tuổi hồ sơ còn mở |
| Tỷ lệ tái mở ngoại lệ | Hồ sơ bị mở lại sau khi tưởng đã xử lý xong; dùng để tìm nguyên nhân, không chỉ đánh giá tốc độ |
| Chênh lệch kiểm đếm | Tách thiếu, thừa và sai vị trí; không bù trừ các loại để cho về không |

Cần tránh khuyến khích đóng hồ sơ sớm để đẹp chỉ số. Báo cáo nên thể hiện cả kiện tồn hiện tại lẫn kết quả xử lý trong kỳ; chỉ nhìn thời gian của hồ sơ đã đóng sẽ bỏ sót các kiện bị treo lâu nhất.

### 7.3. Bàn giao ca không chỉ là bàn giao một con số

Ca giao và ca nhận đối chiếu danh sách kiện theo vị trí, hồ sơ chưa rõ đích, các cờ giữ, việc đang chờ phản hồi và sự kiện chưa đồng bộ. Ghi người nhận tiếp, hạn tiếp theo, chênh lệch chưa giải quyết và bằng chứng liên quan. Nếu kiểm đếm không khớp, ghi nhận chênh lệch cùng trách nhiệm tra soát, không ép xác nhận “đủ” để kết ca.

Đặc biệt, một kiện đã xác minh đích nhưng chưa được chuyển ra cửa vẫn phải có trong danh sách bàn giao của vị trí đang giữ. Hồ sơ công việc và vị trí vật lý phải khớp nhau ở điểm này.

## 8. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây là đầu vào cho trao đổi giữa BA, vận hành và nhóm triển khai. Mỗi tiêu chí kiểm tra cả thay đổi dữ liệu lẫn người có thể tiếp tục công việc.

### TH1: Đã nhận diện được kiện nhưng thiếu đích

- **Cho trước:** K101 được quét tại C07; tra cứu thành công nhưng không có đích kế tiếp hợp lệ.
- **Khi:** Nhân viên xác nhận tiếp nhận ngoại lệ và chuyển vào UX.
- **Thì:** K101 có một hồ sơ chờ xác minh, vị trí UX, chủ xử lý và hạn phản hồi; C07 giảm một, UX tăng một, tổng hub không đổi; chưa được gán xuất thông thường.

### TH2: Gửi lại sự kiện và quét lại tại cùng vị trí

- **Cho trước:** Sự kiện chuyển K101 từ C07 sang UX đã được chấp nhận.
- **Khi:** Thiết bị gửi lại cùng mã sự kiện, rồi nhân viên quét kiểm tra K101 tại UX.
- **Thì:** Không phát sinh lần chuyển thứ hai; tồn không đổi; có thể xem kết quả xử lý và lịch sử kiểm tra hiện diện.

### TH3: Đích được sửa nhưng còn cờ giữ

- **Cho trước:** K102 ở UX, đã có hồ sơ nhãn mâu thuẫn và một cờ giữ độc lập còn hiệu lực.
- **Khi:** Người được phân quyền xác minh đúng đích.
- **Thì:** Lưu căn cứ và đích mới, đóng phần việc tìm đích theo quy tắc; không tự xóa cờ giữ hoặc cho xuất; màn hình thể hiện rõ bước còn chờ.

### TH4: Bản tin đến chậm sau bàn giao

- **Cho trước:** K103 đã có bàn giao ra hợp lệ; bản tin cũ ghi đặt K103 tại C07 chưa được đồng bộ.
- **Khi:** Máy chủ nhận bản tin cũ.
- **Thì:** Không kéo K103 về tồn C07; ghi nhận bản tin và kết quả kiểm tra; nếu dữ kiện mâu thuẫn không thể kết luận thì tạo việc đối soát có chủ xử lý.

### TH5: Xuất một phần lô nhiều kiện

- **Cho trước:** VD-A gồm A1, A2, A3; chỉ A1, A2 đủ điều kiện nhận lên chuyến.
- **Khi:** Hoàn tất bàn giao thực tế hai kiện.
- **Thì:** Chỉ A1, A2 giảm khỏi tồn hub; A3 còn đúng vị trí và hồ sơ ngoại lệ; trạng thái tổng hợp không được biểu diễn toàn lô đã xuất.

### TH6: Ngoại tuyến và sơ đồ cửa cũ

- **Cho trước:** Thiết bị lưu sơ đồ cũ, tuyến T12 đã chuyển từ C07 sang C09; thiết bị mất mạng.
- **Khi:** Nhân viên ghi nhận một lần hiện diện theo khả năng ngoại tuyến đã được phép, sau đó đồng bộ.
- **Thì:** Hiện rõ dữ liệu chưa đồng bộ trước khi gửi; không tự coi lựa chọn C07 là đích hợp lệ hiện hành; trả kết quả kiểm tra, hướng xử lý sai cửa và lưu dấu vết cả phần đã thực hiện vật lý.

### TH7: Khớp tổng nhưng lệch vị trí

- **Cho trước:** Sổ ghi C07 có 14, UX có 6; thực đếm C07 có 13, UX có 7.
- **Khi:** Ca nhận đối soát.
- **Thì:** Không kết luận khớp chỉ vì cùng tổng 20; có danh sách chênh lệch theo mã, việc tra soát và người chịu trách nhiệm trước khi điều chỉnh vị trí.

### TH8: Nhận diện lại kiện có mã tạm

- **Cho trước:** Một kiện mất nhãn đang ở UX với mã TMP-01 và được xác minh là K104.
- **Khi:** Người có quyền xác nhận liên kết.
- **Thì:** Còn một kiện vật lý trong tồn, tra cứu được cả mã tạm và mã thật, giữ lịch sử nhận diện và hồ sơ liên quan; không để TMP-01 và K104 cùng được đếm thành hai kiện.

## 9. Sản phẩm mẫu: hồ sơ xử lý một lô ba kiện đến bàn giao một phần

### Bối cảnh và dữ kiện đầu vào

Tại HB01, vận đơn VD-B gồm K201, K202, K203, mỗi kiện có mã riêng. Phạm vi mẫu chỉ gồm ba kiện này, không có phát sinh khác. Đầu ca, C07 giữ K201 và K202; UX giữ K203; C09 chưa giữ kiện nào của lô. Tổ chia đang chịu trách nhiệm C07, tổ ngoại lệ chịu trách nhiệm UX. Sơ đồ MAP-CA-02 đang có hiệu lực quy định T12 đi C09, không còn đi C07.

- K201 có đích T12 đã xác minh nhưng nằm sai cửa.
- K202 có định danh hợp lệ nhưng chưa có đích; hồ sơ EX-202 do tổ ngoại lệ tiếp nhận.
- K203 đang chờ xác minh đích trong EX-203 và có cờ giữ COD độc lập: hồ sơ vận chuyển ghi 600.000 đồng, dữ liệu yêu cầu đối chiếu ghi 650.000 đồng. Chưa có tiền thực thu hoặc bảng kê nộp tiền; đây là xung đột dữ liệu, không được suy diễn thành thất thoát tiền.
- Chính sách giả định của mẫu: còn cờ giữ COD thì chưa được xuất; chỉ bộ phận tài chính/dịch vụ được phân quyền mới được xác nhận xử lý cờ này. Tổ ngoại lệ không có quyền chia số COD theo số kiện hay tự bỏ cờ giữ.
- Riêng việc đối chiếu COD của mẫu: NV-TC01 nhận xử lý lúc 08:20, hạn phản hồi 09:00 cùng ngày; giám sát ngoại lệ NV-X01 theo dõi hạn và tổ ngoại lệ tiếp tục giữ K203. Đây là phân công và thời hạn giả định của ca mẫu, không phải mức dịch vụ mặc định.

### Sản phẩm đầu ra: sổ xử lý, kết quả tồn và tiêu chí nghiệm thu

Sổ dưới đây là bộ kết quả nghiệp vụ đủ để vận hành và nhóm triển khai cùng kiểm tra. Mỗi lần chuyển có bên giao/nhận theo vùng và mã kiện cụ thể; việc xác minh dùng căn cứ tham chiếu, không dùng lời nhắn chưa được xác nhận.

| Bước / mã tham chiếu | Hành động và căn cứ | Kết quả được chấp nhận | Tồn C07 / UX / C09 / toàn hub trong phạm vi mẫu |
|---|---|---|---|
| Đầu ca | Danh sách kiểm đếm ba kiện đã xác nhận | K201, K202 tại C07; K203 tại UX | 2 / 1 / 0 / 3 |
| E201 | Tổ chia bàn giao K201 từ C07 sang C09; T12 khớp MAP-CA-02, tổ C09 nhận | K201 chờ chuyến tại C09 | 1 / 1 / 1 / 3 |
| E202 | Chuyển K202 từ C07 vào UX, tổ ngoại lệ nhận EX-202 | K202 chờ xác minh; không được gán xuất | 0 / 2 / 1 / 3 |
| EX-202, E203 | Người có quyền xác minh K202 đi T12 bằng hồ sơ vận chuyển đã xác thực; kiểm tra không còn cờ giữ, chuyển UX sang C09 có tổ C09 nhận | EX-202 đóng phần tìm đích; K202 chờ chuyến tại C09 | 0 / 1 / 2 / 3 |
| EX-203 | Xác minh K203 cũng đi T12, lưu người xác nhận và MAP-CA-02 | Đóng phần tìm đích nhưng K203 còn cờ giữ COD; tổ ngoại lệ vẫn giữ kiện, việc đối chiếu chuyển bộ phận có quyền | 0 / 1 / 2 / 3 |
| DS-B | Lập danh sách dự kiến ba kiện | K203 bị loại khỏi danh sách đủ điều kiện xuất; danh sách dự kiến không làm giảm tồn | 0 / 1 / 2 / 3 |
| BG-B, E204 | Bên vận chuyển xác nhận thực nhận K201 và K202, đối chiếu mã kiện với bảng kê bàn giao | Chỉ hai kiện rời tồn hub; BG-B ghi rõ K203 chưa nhận do còn giữ | 0 / 1 / 0 / 1 |
| Gửi lại E203 | Thiết bị chưa nhận phản hồi nên gửi lại đúng mã sự kiện | Trả kết quả E203 đã xử lý; không chuyển K202 lần nữa, không tạo tồn âm tại UX | 0 / 1 / 0 / 1 |

Hồ sơ bàn giao ca cuối cùng phải thể hiện:

| Đối tượng | Kết quả cuối | Trách nhiệm hoặc việc còn mở |
|---|---|---|
| K201, K202 | Đã bàn giao ra, tham chiếu BG-B, không còn trong tồn hub | Bên vận chuyển đã nhận theo bằng chứng BG-B |
| K203 | Vị trí HB01/UX, đích T12 đã xác minh, còn cờ giữ COD | Tổ ngoại lệ giữ kiện; NV-TC01 đối chiếu COD, hạn 09:00 cùng ngày; NV-X01 giám sát việc còn mở |
| VD-B | Đã bàn giao ra một phần: 2/3 kiện | Không tạo kết quả giao khách hay bằng chứng giao hàng cho bất kỳ kiện nào từ sự kiện này |
| EX-203 | Phần tìm đích đã có kết quả, phần xử lý cờ COD chưa hoàn tất | Bàn giao việc mở cùng căn cứ 600.000/650.000 đồng; không tự kết luận số đúng |

Hạn phản hồi trong triển khai phải được cấu hình theo chính sách doanh nghiệp và hiển thị bằng một mốc cụ thể, không để trống hoặc ghi chung “xử lý sau”. Không áp dụng máy móc thời hạn của ca mẫu cho nghiệp vụ thực tế.

**Ba tiêu chí nghiệm thu của sản phẩm mẫu:**

1. **Cho trước** BG-B chỉ xác nhận K201, K202; **khi** chấp nhận bàn giao; **thì** tồn hub trong phạm vi mẫu giảm từ 3 xuống 1, K203 còn ở UX và VD-B hiển thị một phần. Điều này kiểm chứng bằng danh sách mã, không chỉ tổng số.
2. **Cho trước** E203 đã được chấp nhận và K202 đã bàn giao ra; **khi** nhận lại E203; **thì** kết quả cũ được trả lại, tồn vẫn là 1 và không đổi trách nhiệm hiện hành. Nhật ký tiếp nhận phải giải thích vì sao bản gửi lại không tạo chuyển động mới.
3. **Cho trước** K203 có đích hợp lệ nhưng cờ COD chưa được giải quyết; **khi** tổ ngoại lệ yêu cầu đưa lên chuyến; **thì** yêu cầu bị chặn theo chính sách mẫu, giữ nguyên vị trí và trách nhiệm, chỉ rõ bên có quyền xử lý cờ. Xác minh tuyến không thay cho phê duyệt tài chính.

### Vì sao chọn thiết kế này và xử lý nhánh biên

1. **Tách đích khỏi cửa:** lưu cả T12 và MAP-CA-02 để lý giải vì sao K201 phải rời C07. Chỉ lưu cửa sẽ không kiểm tra được sơ đồ cũ sau khi đổi ca.
2. **Tách kết quả xác minh khỏi cờ giữ:** cho phép ghi nhận công việc tìm đích đã hoàn tất nhưng không bỏ mất việc COD. Nếu dùng một trạng thái “đã xử lý” cho cả hai, K203 dễ được xuất sai thẩm quyền.
3. **Bàn giao theo từng mã kiện thực nhận:** BG-B chỉ giải phóng K201, K202. Cách này giữ được K203 trong tồn và không cho trạng thái vận đơn kéo cả lô ra ngoài hub.
4. **Giữ mã sự kiện và quan hệ nghiệp vụ:** E203 gửi lại không có tác động mới. Không loại mọi lần quét K202 trong ngày, vì một lượt kiểm tra hoặc vòng chuyển thật sau đó vẫn có thể hợp lệ.

**Nhánh biên đến muộn:** sau E204, thiết bị khác gửi bản tin cũ ghi “K201 đặt tại C07”. Hệ thống lưu bản tin và đối chiếu chuỗi bàn giao BG-B; không kéo K201 về tồn chỉ vì bản tin đến sau. Nếu không đủ căn cứ xác nhận bản tin cũ, giao một việc đối soát có chủ xử lý, đối chiếu người nhận BG-B và vị trí vật lý. Không sửa ngầm lịch sử; việc đối soát vẫn phải được bàn giao nếu chưa xong. Còn K203 tiếp tục ở UX cho đến khi cờ được giải quyết và có chuyển động mới hợp lệ, không được tự động xuất theo kết quả xác minh đích trước đó.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đếm số lượt quét làm số kiện tồn | Gửi lại bản tin hoặc quét kiểm tra làm phình tồn, dẫn đến tìm kiện không tồn tại | Đếm mã kiện theo vị trí hiện hành đã chấp nhận; cùng mã sự kiện chỉ có một tác động. Ví dụ 1 kiện quét 3 lần vẫn chỉ tính 1 kiện |
| Chọn cửa mặc định khi thiếu đích | Muốn làm sạch UX nhưng che mất ngoại lệ, gây chuyển sai tuyến | Giữ tại vùng được quản lý, mở hồ sơ thiếu đích có chủ và hạn; chỉ chuyển ra cửa theo đích đã xác minh và sơ đồ có hiệu lực |
| Đóng mọi cờ khi xác minh được tuyến | Gộp các vấn đề vào một trạng thái khiến cờ giữ COD hoặc bao bì biến mất | Đóng đúng phần tìm đích; giữ từng cờ độc lập. Ví dụ “T12 đã xác minh, COD đang chờ” thay cho “đã xử lý xong” |
| Dùng danh sách dự kiến làm bằng chứng đã xuất | Nhầm kế hoạch với thực nhận, mất dấu kiện chưa được nhận lên chuyến | Chỉ giảm tồn theo các mã kiện có bằng chứng bàn giao hợp lệ; ghi phần chưa nhận và lý do trên bảng kê |
| Ghi đè vị trí bằng bản tin đến sau | Thiết bị mất mạng hoặc lệch giờ có thể gửi quan sát cũ sau khi đã bàn giao ra | Lưu cả thời điểm xảy ra, tiếp nhận và quan hệ bàn giao; không hồi chuyển tự động, đưa mâu thuẫn vào đối soát có người xử lý |
| Kết luận đủ khi tổng kiểm đếm bằng tổng sổ | Hai vùng lệch ngược chiều có thể bù nhau, nên kiện vẫn ở sai nơi và sai người giữ | So danh sách mã theo từng vị trí; tách thiếu, thừa, sai vị trí. Chỉ điều chỉnh bằng căn cứ xác minh, không tạo chuyển động giả để cân tổng |
| Cộng mã tạm và mã thật thành hai kiện | Không liên kết nhận diện sau khi tìm thấy nhãn khiến tồn và tuổi hồ sơ bị nhân đôi | Liên kết hai mã vào cùng đơn vị vật lý, lưu người/căn cứ xác nhận, giữ tuổi lưu hub và lịch sử; tìm bằng mã nào cũng thấy một kiện hiện hành |

## Bài thực hành

Các bài độc lập; số liệu chỉ dùng trong từng bài, không cộng dồn giữa các bài.

### Bài 1. Phân loại trạng thái và trách nhiệm

**Đầu vào:** tại HB01 có K301 ở C07 đã xác minh đi T12 nhưng T12 hiện đi C09; K302 ở UX chưa có đích, không có cờ giữ khác; K303 ở UX đã xác minh đi T12 nhưng còn cờ giữ COD. Mỗi kiện có định danh riêng. Chính sách cho xuất chỉ khi đã có đích hợp lệ, đúng cửa và không còn cờ giữ.

**Yêu cầu:** lập bảng cho ba kiện gồm vấn đề, hành động tiếp theo, bên xử lý và điều kiện trước khi được xuất. Chỉ rõ chuyển nào làm đổi tổng tồn hub, chuyển nào chỉ đổi vị trí; không giả định bất kỳ kiện nào đã bàn giao ra.

### Bài 2. Đối soát nhật ký gửi lại và sai thứ tự

**Đầu vào:** K401 có đúng một kiện vật lý, đầu ca ở UX. E41 chuyển UX → C09 đã được chấp nhận; E42 có bằng chứng nhận bàn giao ra khỏi hub sau E41 và cũng đã được chấp nhận. Sau đó máy chủ nhận ba bản tin: bản gửi lại E41 cùng mã; E43 là lần quét kiểm tra K401 tại C09 được thực hiện trước E42 nhưng gửi trễ; E44 khai chuyển K401 từ C09 vào UX mà không có bên nhận và chưa xác minh được thời điểm thực hiện. Không có xác nhận vật lý mới sau E42.

**Yêu cầu:** ghi kết quả xử lý từng bản tin, tác động tồn và việc tra soát cần giao. Tính tồn hub của K401 sau các bản tin theo dữ kiện được chấp nhận; không dùng thứ tự máy chủ nhận làm thứ tự chuyển thực tế.

### Bài 3. Nhận diện lại mã tạm và vận hành ngoại tuyến

**Đầu vào:** TMP-11 là một kiện mất nhãn đã tiếp nhận hợp lệ tại UX, đầu ca tổng tồn của phạm vi này là 1. Người có quyền xác minh TMP-11 chính là K501, lưu căn cứ và liên kết thành công; không có tiếp nhận vật lý mới. Thiết bị ngoại tuyến chỉ được ghi quan sát tạm, không được giải phóng cờ giữ hay xác nhận chuyển chính thức. Sau đó nhân viên đưa kiện sang C09 trong lúc mất mạng dù việc này chưa được phép, lưu một bản tin chưa đồng bộ; chưa có bên C09 nhận trách nhiệm. Khi kết nối lại, hệ thống vẫn ghi UX, bản tin chưa được chấp nhận.

**Yêu cầu:** nêu cách tính tồn sau liên kết mã; phân biệt vị trí chính thức với vị trí thực tế cần kiểm chứng; thiết kế ít nhất ba tiêu chí Cho trước–Khi–Thì cho liên kết mã, đồng bộ bản tin và giải quyết chênh lệch trách nhiệm. Không giả tạo hai kiện hay tự coi chuyển trái quy trình là đã hợp lệ.

### Bài 4. Tổng hợp tồn và bàn giao ca

**Đầu vào:** tại HB01, đầu ca cửa C07 có 18 kiện, UX có 5 kiện. Trong ca nhận mới 9 kiện vào C07, bàn giao ra khỏi hub 12 kiện từ C07, chuyển 3 kiện từ C07 sang UX và chuyển 2 kiện đã xác minh từ UX về C07. Tất cả chuyển động này đã được chấp nhận; không có chuyển động nào khác.

Sau đó phát hiện:

1. Hai sự kiện chuyển C07 → UX bị thiết bị gửi lại cùng mã sự kiện.
2. Một trong ba kiện chuyển UX thuộc vận đơn ba kiện; hai kiện còn lại đã được nhận bàn giao trên chuyến trong số 12 kiện nói trên.
3. Có yêu cầu chọn đại một cửa cho kiện thiếu đích để giảm số tồn UX.
4. Kiểm đếm cuối ca ghi C07 có 13 kiện, UX có 7 kiện.

**Yêu cầu:** xác định số tồn theo hệ thống trước điều chỉnh; tác động của quét gửi lại; trạng thái cần thể hiện cho vận đơn ba kiện; và việc cần làm trước khi kết ca. Lập danh sách tối thiểu các trường bàn giao cho ca nhận. Không cộng thêm hai kiện đã xuất một lần nữa vì chúng đã nằm trong số 12.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

| Kiện | Vấn đề và bước kế tiếp | Trách nhiệm và điều kiện xuất |
|---|---|---|
| K301 | Sai cửa; kiểm tra sơ đồ hiệu lực, chuyển C07 → C09 có ghi bên giao/nhận | Tổ chia và tổ C09 xác nhận; chỉ xuất khi không còn giữ và có nhận bàn giao ra hợp lệ |
| K302 | Chưa rõ đích; giữ tại UX, giao hồ sơ tìm đích có hạn và căn cứ cần tra cứu | Tổ ngoại lệ phối hợp người có quyền xác minh; cần đích hợp lệ, hết cờ giữ nếu phát sinh, chuyển đúng cửa rồi mới bàn giao |
| K303 | Đích đã rõ nhưng COD còn giữ; không yêu cầu xác minh tuyến lại để thay cho giải quyết COD | Tổ ngoại lệ giữ vật lý, bộ phận được phân quyền xử lý cờ COD; chưa được xuất cho đến khi cờ được giải quyết và đủ điều kiện bàn giao |

Chưa có kiện nào được bàn giao ra nên tổng tồn vẫn là 3. Chuyển K301 giữa cửa hoặc chuyển kiện từ UX ra cửa sau này chỉ phân bố lại tồn nội bộ, không giảm tổng hub. Xác minh đích là thay đổi thông tin, không phải chuyển động vật lý.

### Đáp án Bài 2

1. **Bản gửi lại E41:** trả kết quả đã xử lý, không trừ UX hoặc tăng C09 lần nữa; tác động tồn bằng 0 vì cùng một sự kiện.
2. **E43:** lưu quan sát lịch sử trước E42, không cập nhật nó thành vị trí hiện hành. K401 đã rời hub theo bằng chứng bàn giao được chấp nhận; thời điểm nhận bản tin không đảo được chuỗi đó.
3. **E44:** chưa chấp nhận chuyển trạng thái vì thiếu căn cứ thời điểm và bên nhận. Giao giám sát đối soát với người ghi nhận, bên nhận E42 và kiểm tra vị trí vật lý; không tự đóng bằng cách ghi K401 về UX. Nếu tìm ra một chuyển động thực sau bàn giao, phải theo quy trình xác nhận lại trách nhiệm và ghi sự kiện phù hợp, không xóa E42.

Tồn hub của K401 là **0**, do 1 đầu kỳ − 1 bàn giao E42; E41 chỉ chuyển nội bộ. Đây là kết quả theo sự kiện đã được chấp nhận, kèm việc E44 còn mở, không phải cam kết bỏ qua dấu hiệu mâu thuẫn vật lý.

### Đáp án Bài 3

Tồn vẫn là **1** vì TMP-11 và K501 là hai cách tra cứu một kiện đã liên kết, không có nhận mới. Vị trí hiện hành đã chấp nhận vẫn là UX; thông tin “đã đưa C09” phải được hiển thị là di chuyển được báo cáo nhưng chưa xác nhận. Không được che giấu thực tế này hoặc kết luận kiện còn ở UX chỉ vì màn hình ghi vậy.

Ba tiêu chí có thể dùng:

1. **Cho trước** TMP-11 tồn tại hợp lệ và có căn cứ nhận diện; **khi** người có quyền liên kết với K501; **thì** tìm được bằng cả hai mã nhưng đếm một kiện, giữ lịch sử và tuổi lưu hub. Liên kết định danh không tạo chuyển vật lý.
2. **Cho trước** bản tin ngoại tuyến chưa được chấp nhận và chính sách không cho chuyển chính thức; **khi** đồng bộ; **thì** lưu bản tin, chỉ rõ lý do chưa chấp nhận, tổng vẫn là một, không tự giải phóng trách nhiệm UX hoặc tạo một kiện khác. Gửi lại bản tin không sinh tác động tồn mới.
3. **Cho trước** thực tế được báo cáo tại C09 nhưng sổ còn UX, chưa có bên nhận; **khi** giám sát tra soát; **thì** có người kiểm tra mã và vị trí, ghi bên chịu trách nhiệm trong lúc chờ. Chỉ sau khi có xác nhận theo quy trình mới lập chuyển/điều chỉnh có lý do, ghi bên nhận và giữ vết vi phạm ngoại tuyến; không sửa ngầm lịch sử để biến thao tác sai thành đúng.

Nhờ vậy, việc từ chối sự kiện không làm mất kiện thật và không tự chuyển trách nhiệm cho người chưa nhận.

### Đáp án Bài 4

- Tồn theo sự kiện là C07: 18 + 9 − 12 − 3 + 2 = **14**; UX: 5 + 3 − 2 = **6**; tổng: **20**. Hai bản tin gửi lại không đổi số tồn vì không tạo chuyển động mới.
- Vận đơn ba kiện có hai kiện đã xuất và một kiện còn tại UX. Chưa đủ căn cứ đánh dấu toàn vận đơn đã rời hub hay tạo kết quả cho một lần giao cuối. Hai kiện đã xuất nằm trong số 12 nên không trừ lại.
- Không chọn cửa ngẫu nhiên. Giữ kiện ở vùng quản lý được, giao chủ xử lý, thu thập căn cứ xác minh và theo dõi hạn. Dịch chuyển vật lý chỉ để giảm chỉ số không giải quyết thiếu đích.
- Tổng thực đếm bằng tổng sổ nhưng sai phân bố. Cần so danh sách mã, kiểm tra bản tin chưa đồng bộ và bàn giao nội bộ; ghi chênh lệch, người tra soát và người nhận tiếp. Chỉ cập nhật điều chỉnh khi có căn cứ, không tự tạo một chuyển C07 → UX giả để cân số. Chưa biết danh sách mã thì không thể khẳng định chỉ có đúng một kiện chuyển sai; có thể có nhiều sai lệch bù nhau.
- Bàn giao tối thiểu gồm: mã kiện/mã tạm liên kết; vị trí sổ và vị trí kiểm chứng kèm thời điểm; nguyên nhân/cờ giữ; hồ sơ và căn cứ; chủ giữ vật lý và chủ xử lý; hạn/bước tiếp theo; chênh lệch chưa giải quyết; mã bản tin chưa đồng bộ hoặc đang chờ đối soát; người ca nhận xác nhận tiếp. Danh sách này giữ được việc còn mở, không chỉ một tổng tồn.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao kiện tồn tại cửa không nhất thiết là kiện quá hạn hoặc chưa xác định được đích?
2. Nếu chỉ biết mã vận đơn của lô nhiều kiện mà không phân biệt được từng kiện vật lý, điều gì chưa thể bảo đảm khi chống quét trùng?
3. Đã xác minh được đích khác với đã chuyển ra cửa và đã bàn giao ra khỏi hub như thế nào?
4. Vì sao chỉ sắp xếp bản tin theo giờ thiết bị hoặc giờ máy chủ nhận đều chưa đủ để khôi phục vị trí đúng?
5. Khi đổi người xử lý hoặc chuyển kiện từ C07 vào UX, đồng hồ tuổi nào được bắt đầu lại và đồng hồ nào phải giữ liên tục?
6. Bằng chứng giao hàng và bảng kê thu hộ COD có thể thay thế bằng chứng bàn giao kiện tại hub không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. “Tồn tại cửa” mô tả sự hiện diện chưa có bàn giao ra hợp lệ. Kiện có thể có đích rõ và đang chờ chuyến trong hạn; quá hạn là kết quả so với ngưỡng thời gian, còn chưa rõ đích là chất lượng thông tin định tuyến. Ba chiều này không đồng nhất.
2. Chưa thể bảo đảm hai lần quét cùng vận đơn là gửi lại cho một kiện hay hai kiện khác nhau. Cần chốt cách nhận diện đơn vị con hoặc ghi rõ giới hạn trước khi cam kết chống đếm trùng theo kiện; không loại mọi lần quét cùng vận đơn.
3. Xác minh đích hoàn thành phần việc thông tin; chuyển ra cửa thay vị trí nội bộ nhưng còn tồn hub; bàn giao ra hợp lệ mới giảm tồn theo đúng kiện thực nhận. Cờ giữ độc lập vẫn có thể ngăn bước tiếp theo dù đã biết đích.
4. Đồng hồ thiết bị có thể lệch; giờ nhận bị ảnh hưởng bởi mất kết nối và gửi lại. Cần quan hệ trước/sau của sự kiện, vị trí nguồn/đích, bằng chứng bàn giao và trạng thái hiện hành; mâu thuẫn chưa giải được phải chuyển đối soát, không chỉ lấy bản tin có giờ lớn nhất.
5. Chuyển vào UX bắt đầu tuổi tại vị trí UX khi chuyển được chấp nhận, nhưng không đặt lại tuổi lưu hub hoặc tuổi ngoại lệ đang mở. Đổi người xử lý không đặt lại các tuổi này. Một ngoại lệ thực sự mới có thể có tuổi riêng nhưng vẫn phải liên kết lịch sử, tránh che thời gian lưu cũ.
6. Không. Bằng chứng giao hàng chứng minh kết quả của một lần giao ở chặng cuối; bảng kê thu hộ chứng minh tiền thực thu và bàn giao tiền theo phạm vi của nó. Chúng không chứng minh đúng mã kiện đã được bên vận chuyển nhận tại cửa hub, cũng không tự giải quyết chênh lệch vị trí hoặc cờ COD đang chờ xác minh.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện có định danh riêng hoặc giới hạn nhận diện của lô được ghi rõ; liên kết mã tạm không tạo thêm kiện tồn.
- [ ] Màn hình hiển thị vị trí được chấp nhận, thời điểm xác nhận, chủ giữ vật lý và trạng thái đồng bộ; không mô tả dữ liệu cũ như vị trí chắc chắn hiện tại.
- [ ] Chưa rõ đích, xung đột đích và còn cờ giữ được tách riêng; xử lý một vấn đề không tự xóa vấn đề còn lại.
- [ ] Chuyển cửa/UX ghi đủ nguồn, đích, mã kiện, bên giao/nhận và kết quả chấp nhận; tổng tồn hub không đổi khi chỉ chuyển nội bộ.
- [ ] Chọn cửa dựa trên đích đã xác minh và sơ đồ hiệu lực; thử được tình huống thiết bị giữ sơ đồ cũ.
- [ ] Gửi lại cùng mã sự kiện không gây tác động tồn lần hai; quét lại với mã mới vẫn được kiểm tra điều kiện chuyển chứ không loại theo mã kiện cả ngày.
- [ ] Bản tin đến muộn sau bàn giao không tự kéo kiện về hub; có kết quả xử lý, lý do và chủ đối soát khi còn mâu thuẫn.
- [ ] Tác nghiệp được phép khi ngoại tuyến đã được chốt; mọi bản tin chưa đồng bộ hiển thị rõ, có đối soát cả di chuyển vật lý chưa được chấp nhận.
- [ ] Danh sách dự kiến không giảm tồn; bàn giao một phần chỉ giải phóng đúng các mã kiện thực nhận và giữ kiện còn lại trong danh sách ca.
- [ ] Đối soát theo mã và từng vị trí, tách thiếu/thừa/sai vị trí; không bù chênh lệch bằng tổng hoặc sự kiện giả.
- [ ] Bàn giao ca có hồ sơ đang mở, cờ giữ, chủ xử lý, hạn tiếp theo và người nhận tiếp; chuyển vùng hoặc đổi ca không xóa tuổi lưu hub.
- [ ] Kiểm thử được trường hợp đích đã rõ nhưng cờ COD chưa giải quyết; không dùng bảng kê tiền hay bằng chứng giao khách để thay bàn giao hub, và không lộ thông tin khách không cần thiết trên bảng tồn chung.

## Ghi nhớ

**Điểm chốt:** quản lý tồn tại cửa chia không phải là làm cho số tồn nhỏ đi trên màn hình. Đó là giữ được quan hệ giữa kiện thật, vị trí thật, đích có căn cứ và trách nhiệm qua mỗi lần bàn giao, cho đến khi kiện được tiếp tục hành trình một cách kiểm chứng được.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tra cấu trúc sự kiện truy xuất, thời điểm xảy ra/ghi nhận, vị trí và các bên liên quan để mô tả nhật ký kiện. Chuẩn hỗ trợ trao đổi sự kiện, không tự quyết định điều kiện chấp nhận xuất tại từng hub.
- [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): tra từ vựng bước nghiệp vụ, tình trạng và ngữ cảnh sự kiện dùng cùng EPCIS; đối chiếu khi đặt nghĩa cho nhận, chia chọn, giữ và xuất, tránh các bên hiểu một nhãn trạng thái khác nhau.
- [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): tra định danh đơn vị logistics khi thiết kế nhận diện kiện/bao/lồng và liên kết bàn giao. Doanh nghiệp phải chốt đơn vị nào được gán mã; không coi mọi vận đơn hiện hữu là SSCC hoặc tự đổi mã kiện sang SSCC.
