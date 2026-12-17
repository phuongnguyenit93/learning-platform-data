# Gom điểm lấy theo tải xe, quãng đường và điều kiện tiếp cận

> Một cụm điểm gần nhau trên bản đồ chưa chắc tạo thành một chuyến lấy hàng thực hiện được. Phải kiểm tra đồng thời tải trên từng chặng, loại xe có thể vào đúng điểm bàn giao và lịch thực hiện đủ để hàng về nơi nhận tiếp theo; quãng đường chỉ là một tiêu chí lựa chọn sau khi các điều kiện bắt buộc đã được đáp ứng.

## Mục tiêu học tập

- Phân biệt công việc lấy, chuyến lấy, kiện, vận đơn và lần giao để không gom nhầm phạm vi.
- Tính tải kg và m³ trước/sau từng điểm, chỉ giải phóng năng lực theo bàn giao thực tế được xác nhận.
- Kiểm chứng lịch từ đầu chuyến đến nhận kho, bao gồm thời gian chờ, phục vụ và điều kiện tiếp cận.
- Lập phương án khả thi có xe, thứ tự dừng, tập kiện, dữ kiện còn thiếu và lý do không gán; không tuyên bố tối ưu khi thiếu dữ liệu.
- Xử lý đổi phân công, nhận từng phần và sự kiện ngoại tuyến mà không tạo quyền lấy kép hoặc nhầm kết quả POD/COD.

Bài học tập trung vào sản phẩm phân tích nghiệp vụ của kế hoạch lấy hàng: tập công việc được gom, căn cứ chọn xe, thứ tự dừng, tải dự kiến, bằng chứng nhận giữ và cách xử lý khi thực tế khác kế hoạch. Không hướng dẫn xây bộ tối ưu hoặc coi kết quả của phần mềm bản đồ là quyết định vận hành đã được chấp thuận.

Toàn bộ địa điểm, mã, sức chứa, lịch, thời gian và số tiền trong ví dụ là dữ liệu giả định của một dịch vụ học tập. Năng lực được dùng trong kế hoạch thật phải do đơn vị có trách nhiệm xác nhận theo xe, tuyến, ca và quy trình áp dụng; không lấy con số minh họa dưới đây làm giới hạn kỹ thuật hay pháp lý.

## 1. Gom đúng công việc trước khi gom địa điểm

Một địa chỉ có thể chứa nhiều yêu cầu lấy, nhiều thời điểm sẵn sàng và nhiều bên bàn giao. Ngược lại, một đơn có thể được lấy ở hai kho khác nhau. Vì vậy, đối tượng được gán vào chuyến không nên chỉ là tên khách hoặc một chấm tọa độ.

Một **công việc lấy hàng** cần có ít nhất: mã công việc, bên gửi, địa điểm bàn giao đã xác minh, khung thời gian, tập kiện hoặc phần hàng dự kiến, điều kiện nhận, đích bàn giao tiếp theo và phiên bản chỉ dẫn đang hiệu lực. Khi chưa biết mã kiện cuối cùng, kế hoạch phải ghi rõ số kiện/khối lượng/thể tích đang là ước lượng và quy tắc kiểm lại tại điểm, không giả vờ đã có kết quả thực nhận.

Phân biệt các đối tượng sau trong cùng một hồ sơ:

| Đối tượng | Vai trò trong kế hoạch lấy | Điều không được suy ra |
|---|---|---|
| Đơn hàng | Nhu cầu hoặc cam kết thương mại cần được thực hiện | Một đơn luôn là một điểm lấy hoặc một chuyến |
| Kiện hàng | Đơn vị vật lý cần nhận, xếp, giữ và bàn giao | Số lần quét bằng số kiện; nhận một kiện là nhận đủ đơn |
| Vận đơn | Phạm vi dịch vụ vận chuyển được theo dõi và liên kết với kiện | Tạo vận đơn là đã nhận hàng; mã vận đơn thay được danh sách kiện |
| Công việc lấy | Phân công thực hiện lấy đúng phần hàng tại một điểm/khung giờ | Đã phân công là tài xế đã nhận giữ hàng |
| Chuyến lấy | Nguồn lực và chuỗi dừng được điều phối trong một lần thực hiện | Mọi công việc trên chuyến đã thành công khi xe về kho |
| Lần giao | Lượt thực hiện giao đến người nhận trong công đoạn giao sau đó | Số lần tài xế ghé lấy hàng là số lần giao cuối |

Ví dụ, đơn `DH-A` có sáu kiện tại kho `WH-A`. Nếu ca sáng chỉ sẵn sàng bốn kiện và dịch vụ cho phép lấy tách, có thể có hai công việc lấy khác thời điểm nhưng cùng liên kết đơn. Cả hai công việc vẫn phải chỉ ra tập kiện không trùng nhau. Nếu dịch vụ không cho lấy tách, không tự tách chỉ để làm vừa xe.

**Sản phẩm đầu ra của bước gom** là một phương án có thể kiểm chứng: xe nào, nhận công việc nào, theo thứ tự nào, tải biến động ra sao, khi nào hoàn tất bàn giao tại kho nhận và công việc nào chưa được gán cùng lý do/người xử lý. Một danh sách điểm đã sắp theo khoảng cách chưa phải sản phẩm hoàn chỉnh.

## 2. Ba lớp ràng buộc cần xét độc lập

### 2.1. Tải xe là nhiều đại lượng, không phải một tỷ lệ chung

Cần kiểm riêng các giới hạn có ý nghĩa đối với nguồn lực đang dùng: khối lượng hàng được phép nhận, thể tích khả dụng, vị trí pallet hoặc số đơn vị chứa nếu áp dụng. Không cộng kg với mét khối thành một “tải tổng”. Không lấy khối lượng quy đổi dùng tính cước để thay khối lượng thực xếp trên xe.

| Đại lượng | Dữ kiện phải làm rõ | Sai lầm thường gặp |
|---|---|---|
| Khối lượng | Cả bì hay tịnh, đã gồm bao gói/đơn vị chứa nào, đo hay khai | Dùng lượng tịnh khi xe phải chở cả bao bì |
| Thể tích | Kích thước ngoài sau đóng gói, đơn vị, phiên bản | Dùng thể tích sản phẩm chưa đóng gói |
| Khả năng bố trí | Có được chồng, xoay, đặt cạnh nhau; cửa xếp có phù hợp không | Tổng mét khối nhỏ nên kết luận chắc chắn xếp được |
| Dư địa vận hành | Năng lực đã được điều độ phê duyệt, tải đang có hoặc đã giữ chỗ | Mỗi kế hoạch cùng dùng toàn bộ năng lực một xe |
| Thời gian | Ca, dừng phục vụ, chờ, di chuyển và bàn giao kho | Chỉ tính thời gian xe chạy |

Tổng thể tích là điều kiện cần, không phải bằng chứng hình học rằng các kiện sẽ vừa cửa và xếp được an toàn. Khi thông tin hình dạng, giới hạn chồng hoặc cách xếp chưa rõ, chuyển người phụ trách khai thác xác nhận phương án; không tự cho qua bằng cách tăng một hệ số tùy ý.

### 2.2. Tiếp cận là khả năng vào đúng nơi nhận hàng

Địa chỉ bưu chính và tọa độ tòa nhà không đủ mô tả điểm tài xế thực sự bàn giao. Hồ sơ điểm lấy cần thể hiện cổng vào, vị trí đỗ được chấp thuận, loại xe phục vụ, khung tiếp cận, đầu mối liên hệ và đoạn đưa hàng từ nơi chuẩn bị tới xe nếu có.

Ví dụ, khách nằm cạnh đường lớn nhưng chỉ bàn giao tại cổng sau trong ngõ; xe lớn không được phép phục vụ cổng này theo cấu hình đã xác minh. Không gán xe lớn rồi mặc định người gửi sẽ đưa hàng ra đường. Nếu cần phương án điểm hẹn, xe nhỏ chuyển tải hoặc đổi cổng, phải có bên chấp thuận, phạm vi nhận giữ và công việc chuyển tiếp rõ ràng.

Có ba kết luận khác nhau:

- **Không phù hợp với xe đã chọn:** đổi nguồn lực hoặc phương án đã được duyệt; không nhất thiết ngoài vùng dịch vụ.
- **Chưa đủ dữ kiện tiếp cận:** chưa thể cam kết thực hiện; giao đầu mối xác minh.
- **Không được phục vụ theo cấu hình hiện tại:** cần quyết định ngoại lệ hoặc từ chối đúng phạm vi, không tự đổi nhãn thành “khách không có hàng”.

### 2.3. Thời gian phải nối từ điểm đầu đến bàn giao cuối chuyến

Cần chốt khung giờ tại điểm đang ràng buộc **giờ đến, giờ bắt đầu phục vụ hay giờ kết thúc bàn giao**. Một xe đến lúc 09:29 trong khung kết thúc 09:30 nhưng cần 20 phút kiểm nhận không thể được coi đạt chỉ vì GPS ghi xe tới trước giờ đóng.

Thời gian phục vụ có thể gồm chờ đến lượt, đối chiếu giấy tờ, kiểm đếm, xác nhận bất thường, bốc xếp và ký bàn giao. Phần nào đã nằm trong thời gian chuẩn cần ghi rõ để không tính hai lần. Phần nào biến động mạnh phải có quy tắc dự phòng hoặc cách xử lý, không tự coi bằng không.

Ngoài giờ khách đóng hàng còn có giờ kho nhận cuối chuyến, thời gian dỡ/kiểm tại kho, ca tài xế và các điều kiện vận hành được phê duyệt. Xe về cổng kho trước giờ chốt nhưng chưa được tiếp nhận đủ kiện có thể chưa hoàn tất nghĩa vụ của chuyến.

## 3. Kiểm tải theo từng chặng và theo phiên bản

Với một chuyến chỉ lấy hàng rồi trả về kho, tải thường tăng sau mỗi điểm nhận và giảm khi có bàn giao xuống hàng. Nếu có cả giao và lấy, tải có thể tăng giảm nhiều lần. Cần lưu bảng tải theo chặng, không chỉ kiểm tổng hàng của cả ngày.

Có thể diễn đạt phép kiểm nghiệp vụ cho từng đại lượng riêng như sau:

```text
Tải sau một điểm = tải trước điểm + phần đã nhận/xếp lên - phần đã bàn giao xuống

Tải trước/sau từng điểm phải nằm trong năng lực được chấp thuận.
Giảm tải chỉ có hiệu lực khi đã có sự việc bàn giao xuống phù hợp,
không phải vì kế hoạch dự kiến sẽ ghé kho.
```

Bảng tải dự kiến dùng để duyệt kế hoạch; bảng tải thực tế dùng để theo dõi sau nhận hàng. Hai bảng liên kết qua công việc, tập kiện, số đo và thời điểm nhưng không ghi đè lên nhau. Nếu mã kiện được thay do đổi nhãn thì cần liên kết danh tính vật lý; không coi nhãn mới là một kiện thêm hoặc làm mất lượng đã nhận.

Các kiểm tra tối thiểu:

1. Năng lực còn lại đã trừ phần đang có trên xe và phần giữ chỗ cho công việc đã được giao, theo quy tắc điều độ.
2. Mọi phần hàng có nguồn dữ liệu, đơn vị và phiên bản; lượng khai chưa kiểm khác lượng cân/đo được chấp nhận.
3. Tại mỗi điểm, dùng tập kiện duy nhất cho phép tính tải; bản tin gửi lại không cộng tải lần nữa.
4. Bàn giao xuống phải ghi đích, bên chấp nhận và phạm vi; hẹn dỡ ở kho không tự giải phóng năng lực.
5. Một công việc bị chuyển chuyến phải mất quyền thực hiện ở chuyến cũ theo điều kiện thu hồi đã xác minh, rồi mới giao nguồn lực mới.

Nếu chỉ biết khối lượng mà chưa biết thể tích của hàng cồng kềnh, không kết luận “còn 200 kg nên nhận được”. Đầu ra hợp lý là một phần năng lực chưa xác minh, với hạn bổ sung và người phụ trách, thay vì một tuyến nhìn có vẻ đầy đủ nhưng không thể chạy.

## 4. Gom cụm và chọn thứ tự bằng quy tắc có thể giải thích

Một quy trình phân tích thực dụng có thể đi từ điều kiện bắt buộc tới so sánh phương án:

```mermaid
flowchart TD
    A["Chốt tập công việc và phiên bản dữ liệu"] --> B["Xác minh điểm lấy, lịch và đích bàn giao"]
    B --> C["Lọc xe theo tiếp cận và đặc tính kiện"]
    C --> D["Gom các công việc tương thích"]
    D --> E["Đề xuất thứ tự và lịch từng điểm"]
    E --> F["Kiểm tải và thời gian trên từng chặng"]
    F --> G{"Phương án thực hiện được?"}
    G -->|Không| H["Tách chuyến, đổi xe hoặc xin điều chỉnh có thẩm quyền"]
    H --> D
    G -->|Có| I["So sánh quãng đường và mục tiêu đã chốt"]
    I --> J["Duyệt và phát hành phân công duy nhất"]
    J --> K["Nhận hàng, theo dõi thực tế và ngoại lệ"]
    K --> L["Bàn giao kho, đối chiếu tập kiện và phần việc mở"]
```

**Bước lọc xe** không cần chờ tìm đường ngắn nhất. Nếu một cổng chỉ nhận xe nhỏ, loại xe không phù hợp khỏi ứng viên của điểm đó trước. Nếu một kiện không qua cửa xe nhỏ theo hồ sơ được xác nhận, điểm đó cần nguồn lực khác; không gộp chỉ vì cùng phường.

**Bước gom cụm** ưu tiên công việc có thể đi chung: hướng tuyến hợp lý, khung chuẩn bị tương thích, đích nhận không làm phát sinh vòng đi không được chấp thuận và không có điều kiện hàng hóa mâu thuẫn. Cụm chỉ là đề xuất; vẫn phải thử lịch và tải sau khi chọn thứ tự.

**Bước so sánh** cần thứ tự mục tiêu rõ. Ví dụ: không vi phạm điều kiện an toàn/tiếp cận; không bỏ phần hàng đã cam kết khi chưa có quyết định; sau đó giảm quãng đường và thời gian. Một công việc chưa được gán phải xuất hiện trong danh sách ngoại lệ. Không tối ưu chỉ số km bằng cách âm thầm bỏ điểm khó.

Quãng đường dùng cho kế hoạch phải phù hợp loại xe, chiều đi và thời điểm. Khoảng cách đường chim bay hoặc khoảng cách từ tâm vùng chỉ phù hợp sàng lọc thô, không thay được căn cứ thực hiện. Dữ liệu dự báo giao thông, cổng và lịch đều có thời điểm cập nhật; khi thay đổi sau phát hành, cần đánh giá lại phần kế hoạch còn có thể thay, không viết lại lịch sử nhận hàng đã xảy ra.

Kết quả gợi ý của công cụ không tự tạo quyền điều khiển tác nghiệp. Điều độ vẫn phải phê duyệt phương án, xác minh những giả định quan trọng và lưu lý do chọn/từ chối. Người phân tích nghiệp vụ mô tả dữ liệu và cổng kiểm này thay vì đưa tên thuật toán vào thay cho quy tắc vận hành.

## 5. Ví dụ hoàn chỉnh: bốn điểm, hai xe và một cổng chỉ nhận xe nhỏ

### 5.1. Đầu vào đã được chốt

Trong ngày minh họa `D`, kho `H` muốn nhận xong hàng của ca trước 11:15. “Nhận xong” trong ví dụ nghĩa là xe đã dỡ, kho kiểm và xác nhận phạm vi thực nhận; không chỉ xe đã tới cổng. Hai xe xuất phát rỗng tại `H` lúc 08:00. Mọi điểm đều là hàng thông thường, tương thích đi chung trong phạm vi khai thác đã được chấp thuận.

| Xe | Năng lực nhận hàng dùng để lập kế hoạch | Tiếp cận | Điều kiện khác |
|---|---|---|---|
| `X-A` | 800 kg và 4,0 m³ | Không phục vụ cổng ngõ `P2` | Cửa xếp đã được xác nhận phù hợp kiện tại `P3` |
| `X-B` | 300 kg và 1,5 m³ | Phục vụ cổng `P2` | Cửa xếp không phù hợp kiện tại `P3` |

Đây là năng lực hàng được điều độ xác nhận, đã tính điều kiện riêng của phương tiện trong ví dụ. Không cần tự trừ thêm khối lượng tài xế hoặc cộng một tỷ lệ dự phòng không có trong dữ kiện.

| Công việc/điểm | Tập kiện | Khối lượng cả bì dự kiến | Thể tích ngoài dự kiến | Khung phải hoàn tất phục vụ | Thời gian phục vụ |
|---|---|---:|---:|---|---:|
| `LH-1` / `P1` | `K1`–`K6`, thuộc `DH1` / `VD1` | 180 kg | 0,8 m³ | 08:30–09:30 | 20 phút |
| `LH-2` / `P2` | `K7`–`K10`, thuộc `DH2` / `VD2` | 220 kg | 1,2 m³ | 08:15–09:15 | 30 phút |
| `LH-3` / `P3` | `K11`–`K15`, thuộc `DH3` / `VD3` | 300 kg | 2,0 m³ | 09:00–09:45 | 25 phút |
| `LH-4` / `P4` | `K16`–`K18`, thuộc `DH4` / `VD4` | 150 kg | 0,8 m³ | 09:30–10:30 | 15 phút |
| **Tổng** | **18 kiện** | **850 kg** | **4,8 m³** | Theo từng điểm | **90 phút** |

Ở bảng này, công việc không được bắt đầu trước đầu khung và phải kết thúc không muộn hơn cuối khung. Thời gian phục vụ đã gồm kiểm đếm, xếp và xác nhận bàn giao tại điểm. Tập kiện đã sẵn sàng đúng đầu khung theo xác nhận của người gửi. Khối lượng/thể tích là các giá trị được dùng để duyệt kế hoạch; tại điểm vẫn phải xác nhận thực nhận.

Dữ kiện di chuyển dùng cho phương án được so sánh:

| Chặng | Quãng đường | Thời gian chạy dự kiến |
|---|---:|---:|
| `H → P1` | 15 km | 25 phút |
| `P1 → P3` | 9 km | 20 phút |
| `P3 → P4` | 6 km | 15 phút |
| `P4 → H` | 12 km | 25 phút |
| `H → P2` | 11 km | 30 phút |
| `P2 → H` | 11 km | 30 phút |

Dỡ và xác nhận tại kho mất 30 phút cho chuyến `X-A`, 20 phút cho chuyến `X-B`. Kho đã xác nhận có thể tiếp nhận theo lịch dưới đây; không có tranh chấp cửa dỡ giữa hai xe. Không có dữ liệu mọi cặp điểm, nên chỉ kết luận phương án là **khả thi theo dữ kiện**, không tuyên bố đây là nghiệm ngắn nhất của mọi phương án.

### 5.2. Phương án được duyệt

- Chuyến `CL-A`: `H → P1 → P3 → P4 → H`, xe `X-A`, nhận `LH-1`, `LH-3`, `LH-4`.
- Chuyến `CL-B`: `H → P2 → H`, xe `X-B`, nhận `LH-2`.

Không gom `P2` vào `CL-A` dù có thể nhìn gần các điểm khác: `X-A` không phục vụ cổng đó. Không giao `P3` cho `X-B`: cửa xếp không phù hợp, ngay cả nếu chỉ xét khối lượng 300 kg bằng giới hạn xe. Cũng không gom `P2` và `P4` lên `X-B` trong một vòng không dỡ: 370 kg và 2,0 m³ đều vượt hai giới hạn của xe.

| Chuyến / điểm | Đến dự kiến | Bắt đầu | Kết thúc / rời | Tải sau điểm: kg / m³ |
|---|---|---|---|---|
| `CL-A` xuất `H` | 08:00 | 08:00 | 08:00 | 0 / 0 |
| `P1` | 08:25 | 08:30, chờ 5 phút | 08:50 | 180 / 0,8 |
| `P3` | 09:10 | 09:10 | 09:35 | 480 / 2,8 |
| `P4` | 09:50 | 09:50 | 10:05 | 630 / 3,6 |
| `H` nhận `CL-A` | 10:30 | 10:30 | 11:00, kho xác nhận | 0 / 0 sau bàn giao đủ |
| `CL-B` xuất `H` | 08:00 | 08:00 | 08:00 | 0 / 0 |
| `P2` | 08:30 | 08:30 | 09:00 | 220 / 1,2 |
| `H` nhận `CL-B` | 09:30 | 09:30 | 09:50, kho xác nhận | 0 / 0 sau bàn giao đủ |

Kiểm tra kết quả:

- `CL-A` mang tải lớn nhất 630 kg / 3,6 m³, không vượt 800 kg / 4,0 m³; `CL-B` mang 220 kg / 1,2 m³, không vượt 300 kg / 1,5 m³.
- Bốn điểm hoàn tất trong khung đã chốt; xe đến sớm `P1` có thời gian chờ, không coi hàng đã sẵn sàng từ 08:25.
- Hai chuyến hoàn tất nhận kho lúc 11:00 và 09:50, trước 11:15. Dư địa của chuyến muộn hơn là 15 phút so với mốc này; không gọi đó là cam kết chịu được mọi chậm trễ.
- Quãng đường `CL-A = 15 + 9 + 6 + 12 = 42 km`; `CL-B = 22 km`; tổng 64 km. Không cộng thêm quãng đường của một phương án đã loại vào tổng thực hiện.
- 18 kiện được gán đúng một công việc và một chuyến có hiệu lực. Tổng công việc được giao không đồng nghĩa 18 kiện chắc chắn đã nhận thực tế.

### 5.3. Hồ sơ quyết định và bằng chứng vận hành

| Thành phần hồ sơ | Giá trị / nội dung mẫu |
|---|---|
| Phiên bản | `KH-LAY-01/v1`, duyệt trước khi xe xuất phát |
| Phạm vi `CL-A` | `LH-1`, `LH-3`, `LH-4`, tập 14 kiện `K1`–`K6` và `K11`–`K18` |
| Phạm vi `CL-B` | `LH-2`, tập 4 kiện `K7`–`K10` |
| Căn cứ chọn xe | Hai đại lượng tải; cổng `P2`; cửa xếp `P3`; lịch và thời gian kho |
| Điều kiện chấp nhận | Kiểm đúng mã kiện, số đo/phạm vi theo quy trình; hai bên xác nhận bàn giao |
| Công việc chưa gán | Không có ở bản kế hoạch này; nếu phát sinh thì phải có danh sách riêng |
| Đầu mối ngoại lệ | Điều độ nhận báo cáo, người gửi xác nhận phần chưa sẵn sàng; kho quyết định tiếp nhận theo thẩm quyền |
| Kết thúc chuyến | Đối chiếu kiện được nhận trên đường với kiện kho thực nhận và hồ sơ sai lệch còn mở |

Tại `P1`, tài xế chỉ nhận giữ `K1`–`K6` sau khi thực nhận và xác nhận đúng phạm vi trên biên bản `BG-P1`. Việc công việc xuất hiện trong ứng dụng không phải bằng chứng nhận giữ. Tại kho, cần `BG-H-A` và `BG-H-B` cùng tập kiện chấp nhận; nếu thiếu một kiện thì không tự đánh dấu toàn bộ chuyến đã bàn giao đủ theo kế hoạch.

Bốn lý do thiết kế quan trọng:

1. **Lọc xe theo khả năng phục vụ trước khi so km:** tránh chọn một vòng ngắn không vào được điểm hoặc không xếp được hàng.
2. **Tách tải nhiều chiều và theo chặng:** nhìn thấy giới hạn thể tích dù còn kg, và không giải phóng tải trước khi bàn giao xuống thật.
3. **Tính cả phục vụ và nhận kho:** không biến một tuyến chạy kịp đường thành tuyến trễ sau khi cộng thao tác bắt buộc.
4. **Gắn tập kiện và phiên bản:** cho phép xử lý nhận thiếu, trùng bản tin và đổi phân công mà không tạo hai nhiệm vụ cho cùng phần hàng.

### 5.4. Nhánh ngoại lệ: một phần hàng phát sinh vượt thể tích còn lại

Xét một nhánh độc lập thay cho dữ kiện ban đầu tại `P4`: khách đề nghị thêm `K19`, 30 kg / 0,6 m³, và đồng ý tách phần này nếu chưa thể nhận. Sau `P3`, tải của `X-A` là 480 kg / 2,8 m³. Nhận thêm cả hàng `LH-4` ban đầu và `K19` sẽ thành:

```text
Khối lượng: 480 + 150 + 30 = 660 kg, còn trong giới hạn 800 kg.
Thể tích:   2,8 + 0,8 + 0,6 = 4,2 m³, vượt giới hạn 4,0 m³.
```

Không được kết luận nhận được vì mới dùng 660/800 kg. Quyết định trong nhánh minh họa là giữ phạm vi nhận `K16`–`K18` như đã duyệt; `K19` chưa nhận, có yêu cầu lấy bổ sung `LH-4B` chờ điều độ bố trí. Chủ hàng xác nhận phần chưa nhận, thời điểm sẵn sàng và điều kiện lấy riêng. Không tự cho `X-B` đi lấy chỉ vì xe đó đã về kho: phải kiểm lượt công việc mới, năng lực ca, khung phục vụ và chấp thuận trước.

Nếu khách không đồng ý lấy tách hoặc điều kiện dịch vụ yêu cầu nhận trọn bộ, phương án “nhận ba kiện cũ” không còn mặc định hợp lệ. Điều độ cần chốt lại với khách về toàn công việc; tài xế không tự chia chỉ để giữ KPI. Kết quả kế hoạch cũ và phần thực nhận phải được lưu, không sửa tổng dự kiến ban đầu như thể `K19` luôn nằm trong đó.

Trong nhánh này, 850 kg / 4,8 m³ vẫn là tổng đầu vào kế hoạch gốc. `K19` là đề nghị phát sinh có quyết định riêng; không cộng kết quả của hai kịch bản vào cùng bảng thực hiện.

## 6. Điều chỉnh sau phát hành: không để hai xe cùng đi lấy

Khi thực tế thay đổi, câu hỏi trước tiên là **đang có quyền thực hiện nào và có bằng chứng nhận giữ nào**, không chỉ là cần kéo điểm sang tuyến nào trên màn hình.

| Tình huống | Dữ kiện cần xác minh | Cách xử lý nghiệp vụ |
|---|---|---|
| Khách lùi giờ sẵn sàng trước khi xe đến | Phiên bản yêu cầu, ai chấp thuận, công việc đã được tài xế nhận chưa | Đánh giá lại lịch phần còn lại; phát hành chỉ dẫn mới và xác nhận tiếp nhận |
| Muốn chuyển điểm sang xe khác | Tập kiện, vị trí xe cũ, tình trạng công việc và nhận giữ | Thu hồi hoặc chặn quyền cũ có căn cứ; giao nguồn lực mới đúng phần chưa thực hiện |
| Xe đã nhận một phần | Danh sách kiện thực nhận, số đo và bên đang giữ | Chuyển công việc còn lại; hàng đã trên xe chỉ đổi xe qua bàn giao vật lý rõ ràng |
| Kho không nhận được đúng lịch | Phạm vi trên xe, năng lực giữ và đích thay thế được phép | Điều độ chốt lịch/đích; không tự cho hàng xuống một điểm không nhận trách nhiệm |
| Không đủ dữ liệu về tiếp cận mới | Cổng, loại xe, thời gian, đầu mối | Giữ phần chỉ dẫn chưa xác minh, tránh phát hành hai phương án cùng hiệu lực |

Nếu thiết bị xe cũ mất mạng, trạng thái “đã thu hồi” ở máy chủ chưa đủ chứng minh tài xế đã ngừng. Cần chính sách xử lý cửa sổ bất định: đầu mối liên lạc, thời hạn kiểm tra, bằng chứng xác nhận hoặc trạng thái chờ; không để hai phân công đều được thực hiện cùng lúc chỉ nhằm lấp tuyến nhanh.

Bản tin nhận hàng gửi lại cùng mã sự kiện phải gắn vào cùng kết quả. Hai bản ghi khác mã nhưng cùng mô tả không tự động được coi là trùng; có thể là hai lần quan sát hoặc một điều chỉnh. Cần đối chiếu đối tượng, công việc, phạm vi, người thao tác và căn cứ trước khi quyết định hiệu lực.

Một sự kiện “đã tới điểm” xảy ra trước nhận hàng nhưng tải lên sau không làm giảm tải xe hoặc quay công việc về chưa nhận. Lưu thời điểm sự việc và thời điểm tiếp nhận riêng; khi chứng cứ mâu thuẫn, mở phần chờ xác minh, không tự chọn bản tin tới sau làm sự thật.

## 7. Nối kế hoạch lấy với POD và tiền thu hộ mà không gộp trạng thái

Gom điểm lấy có ảnh hưởng tới việc hàng kịp vào mạng giao nhận, nhưng không xác nhận kết quả giao cuối hoặc đối soát COD. Tập kiện đi chung xe có thể thuộc nhiều vận đơn, nhiều khách và nhiều nghĩa vụ tiền khác nhau.

Xét tiếp hành trình của `DH1` như một ví dụ tài chính nhỏ, độc lập với nhánh phát sinh `K19`: `K1`–`K6` được phép giao tách; `K1`–`K4` có tổng COD được phân bổ 400.000 đồng, `K5`–`K6` có tổng 200.000 đồng. Chỉ `K1`–`K4` có POD hợp lệ ở lần giao `LG-1`; hai kiện còn lại chờ lần giao khác.

- Toàn bộ sáu kiện đã được lấy và kho nhận không có nghĩa toàn đơn đã giao.
- POD của `LG-1` xác nhận bốn kiện, nên kết quả hiện tại là giao một phần; không kéo `K5`–`K6` sang thành công.
- Khoản thực thu đúng trong ví dụ là 400.000 đồng. Nếu bản tin `LG-1` gửi lại, tổng không thành 800.000 đồng.
- Bảng kê nộp tiền được xác nhận 390.000 đồng tạo chênh lệch 10.000 đồng so với khoản đã thực thu; 200.000 đồng của phần chưa giao là chưa thu, không tự gọi là tiền thiếu nộp.
- Kết thúc công việc lấy, kết thúc nhận kho, kết thúc giao từng kiện và kết thúc đối soát tiền là các cổng độc lập, có thể chưa cùng hoàn tất.

Yêu cầu đối với hồ sơ liên kết là truy được từ công việc lấy và biên bản nhận giữ đến đúng kiện, vận đơn, lần giao/POD và khoản thu trong bảng kê. Không cần ép mọi công đoạn dùng chung một nhãn “hoàn tất”. Các công nghệ quét hoặc gợi ý tuyến chỉ được phân tích ở mức hỗ trợ những quyết định vận hành này, không thay cho quyền chấp thuận hoặc bằng chứng hàng/tiền.

## 8. Quy tắc nghiệm thu có thể quan sát

| Mã | Điều kiện kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Điểm chỉ cho xe nhỏ, đề xuất xe lớn dù tổng tải thấp | Phương án bị loại hoặc chờ phương án tiếp cận được duyệt; lưu lý do |
| NT-02 | Tổng kg hợp lệ nhưng thể tích một chặng vượt | Không phát hành nhận toàn bộ phần vượt; có phương án/ngoại lệ theo thẩm quyền |
| NT-03 | Xe tới trước cuối khung nhưng kết thúc phục vụ sau mốc bắt buộc | Không coi đạt khung kết thúc; không giấu thời gian phục vụ |
| NT-04 | Xe về kho trước giờ chốt nhưng kiểm nhận kết thúc sau | Đánh giá theo mốc đã định nghĩa, không theo GPS tới cổng |
| NT-05 | Hai kế hoạch đang cùng giữ năng lực của một xe/ca | Phát hiện tranh chấp, không cho mỗi kế hoạch dùng toàn năng lực độc lập |
| NT-06 | Gửi lại cùng sự kiện nhận sáu kiện | Giữ sáu kiện thực nhận; không tăng tải và số kiện lần thứ hai |
| NT-07 | Sự kiện tới điểm cũ tải lên sau xác nhận nhận hàng | Bổ sung lịch sử phù hợp, không tự đảo kết quả hoặc tải hiện tại |
| NT-08 | Chuyển công việc khi xe cũ chưa xác nhận dừng | Có trạng thái chưa chắc chắn và người xử lý; không tạo quyền thực hiện kép |
| NT-09 | Chỉ lấy được một phần theo thỏa thuận | Biên bản/tổng thực nhận đúng phần đó; phần còn lại có công việc và chủ xử lý |
| NT-10 | Một công việc không có phương án khả thi | Hiện riêng lý do và quyết định tiếp theo, không biến mất khỏi tổng nhu cầu |
| NT-11 | Kho chỉ xác nhận một phần tập kiện trên xe | Mở sai lệch đúng phạm vi; không tự giải phóng trách nhiệm mọi kiện |
| NT-12 | POD một phần và tiền nộp không khớp thực thu | Tách kết quả hàng, khoản chưa thu và chênh nộp, không sửa lịch lấy để làm cân |

Những tiêu chí này kiểm sự nhất quán của quyết định và bằng chứng. Chúng không chứng minh một tuyến đã là tối ưu tuyệt đối hoặc thay thế việc người có trách nhiệm xác nhận điều kiện an toàn và khả năng khai thác thực tế.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Gom theo phường hoặc đường chim bay rồi mới tìm xe | Cụm gần nhưng xe không vào cổng hoặc trễ giờ | Lọc xe/điểm tương thích trước; thử lịch bằng dữ liệu đường đi phù hợp |
| Dùng kg tính cước làm tải vật lý | Thiếu hoặc thừa năng lực giả khi phân công | Giữ số đo cả bì và thể tích riêng với cơ sở cước, không đổi đơn vị ngầm |
| Còn khối lượng thì cho thêm hàng dù hết thể tích | Xe không xếp được phần đã hứa | Kiểm mọi đại lượng và khả năng bố trí; lập phần chưa nhận rõ ràng |
| Dùng tổng tải cả ngày, bỏ tải của từng chặng | Một đoạn quá tải bị che bởi lần dỡ dự kiến sau đó | Lập bảng tải trước/sau từng dừng, chỉ giảm theo bàn giao xuống có căn cứ |
| Chỉ tính giờ xe chạy, bỏ kiểm đếm và dỡ kho | Tuyến đẹp trên giấy nhưng không đạt khung dịch vụ | Tính phục vụ/chờ/tiếp nhận kho, định nghĩa mốc khung chính xác |
| Chuyển điểm bằng sửa phân công trên máy chủ khi xe cũ mất mạng | Hai xe cùng đến, tạo nhận giữ hoặc nhiệm vụ trùng | Xác minh quyền cũ, thu hồi theo quy tắc và giao lại đúng phần chưa thực hiện |
| Đếm bản quét gửi lại như kiện đã nhận thêm | Tải, số kiện và đối chiếu kho tăng sai | Đối chiếu mã sự kiện và tập kiện, giữ dấu vết gửi lại nhưng không cộng kết quả |
| Đóng đơn/COD khi chuyến lấy hoàn tất | Không theo dõi phần chưa giao hoặc khoản thiếu nộp | Tách cổng lấy–nhận kho–POD–thu/nộp; liên kết mà không thay thế bằng chứng |

## Bài thực hành

### Bài 1 — Một cụm gần nhưng không vừa xe

Xe `S` có năng lực lập kế hoạch 400 kg / 2,0 m³, xuất phát rỗng. Hai công việc `A` và `B` có lần lượt 180 kg / 1,2 m³ và 150 kg / 1,0 m³; cả hai cùng được xe `S` phục vụ về tiếp cận và lịch. Không có điểm dỡ giữa hai lần lấy, khách chưa đồng ý tách phần hàng.

Lập bảng tải của phương án `A → B`, kết luận có được phát hành nhận cả hai không, và nêu hai phương án cần trình điều độ. Không tự tạo thêm một xe có sẵn hoặc coi một lần ghé kho dự kiến là đã giải phóng tải.

### Bài 2 — Xe tới kịp, hàng về kho không kịp

Công việc `C` chỉ được bắt đầu từ 09:00 và phải kết thúc phục vụ trước hoặc đúng 09:40. Xe đến 09:20, cần 25 phút kiểm nhận/xếp. Từ `C` về kho mất 30 phút; kho cần 20 phút dỡ/kiểm và yêu cầu hoàn tất nhận trước hoặc đúng 10:30. Không có công việc nào khác.

Tính mốc rời điểm, mốc đến kho, mốc hoàn tất nhận kho. Đánh giá độc lập hai điều kiện thời gian, chỉ ra lý do phải điều chỉnh và dữ kiện nào cần xác nhận nếu khách đồng ý thay khung. Không dùng việc “chỉ trễ năm phút” làm quyền tự bỏ qua.

### Bài 3 — Đổi xe khi bản tin cũ chưa lên

Lúc 10:00 máy chủ đang thấy công việc `LH-X` dự kiến sáu kiện do xe `A` thực hiện. `A` mất mạng từ 09:40. Điều độ muốn giao xe `B` vì khách báo chỉ bốn kiện sẵn sàng. Lúc 10:10 nhận được biên bản hợp lệ của `A`: đã nhận `Q1`–`Q3` tại 09:55. Một bản gửi lại của chính biên bản đó tới lúc 10:12. Khách xác nhận `Q4` sẵn sàng, `Q5`–`Q6` chuyển ca sau và cho phép lấy tách. Xe `B` chưa nhận giữ kiện nào.

Lập bảng phần hàng, bên giữ có căn cứ, công việc còn được phép giao và điều kiện cần kiểm trước khi phát hành. Phân biệt sáu kiện kế hoạch với ba kiện thực nhận và tác động của bản gửi lại. Sau đó nêu tối thiểu hai tiêu chí nghiệm thu tránh giao việc trùng.

### Bài 4 — Đổi cổng khi một phần hàng đã được nhận ngoại tuyến

Kế hoạch `KH-Z/v1` giao xe `A` nhận `Z1`–`Z4` tại cổng `G1` lúc 10:00–10:30. Mỗi kiện 50 kg / 0,25 m³; dịch vụ cho lấy tách. Xe `A` phục vụ được `G1`, không phục vụ được cổng `G2`. Xe `B` phục vụ được cả hai cổng; tại mốc xét, tải còn lại được xác nhận của `B` là 120 kg / 0,6 m³. Không có điểm dỡ trước công việc mới.

Xe `A` mất mạng từ 09:50. Lúc 10:02, điều độ nhận đề nghị chuyển `Z3`–`Z4` sang `G2`, sẵn sàng từ 10:20; điều kiện tiếp cận của `G2` đã được xác minh. Lúc 10:06 nhận biên bản hợp lệ cho biết `A` đã nhận `Z1`–`Z2` tại `G1` lúc 10:00. Biên bản được gửi lại nguyên mã lúc 10:08. Chưa có xác nhận `A` đã nhận chỉ dẫn dừng phần `Z3`–`Z4`. Xe `B` chưa được kiểm lịch cho điểm mới; chưa có giờ cam kết với người gửi tại `G2`.

Lập bảng bốn kiện với nơi/bên giữ đã có căn cứ, quyền công việc và điều kiện còn thiếu. Tính riêng phần năng lực `B` cần nếu nhận hai kiện còn lại, phân biệt kết quả “vừa tải” với “được phát hành”. Nêu ba tiêu chí nghiệm thu về bản tin lặp, chặn quyền cũ và xác nhận lịch/cổng; không tự tạo thời gian di chuyển hoặc giả định `B` đã nhận hàng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Tải từng chặng và phương án cần trình:** bảng tải dự kiến là:

   | Mốc | kg | m³ | Kết luận |
   |---|---:|---:|---|
   | Xuất phát | 0 | 0 | Xe rỗng |
   | Sau A | 180 | 1,2 | Trong hai giới hạn |
   | Sau B nếu nhận đủ | 330 | 2,2 | Vượt thể tích 0,2 m³; không được phát hành nhận cả hai trên vòng này |

   Hai hướng cần trình là đổi sang nguồn lực vừa cả tải và tiếp cận, hoặc tách lượt có dỡ/nhận kho thực tế rồi quay lại. Chưa có bằng chứng xe khác sẵn hoặc lịch lượt thứ hai khả thi, nên đây là đề nghị cần kiểm chứ chưa phải phân công được chấp thuận. Không chia hàng của khách khi chưa có thỏa thuận tách.

2. **Bài 2 — Hai ràng buộc đều không đạt:** bắt đầu 09:20, phục vụ 25 phút nên rời `C` lúc 09:45; đến kho 10:15 và hoàn tất dỡ/kiểm 10:35. Như vậy trễ mốc kết thúc tại `C` 5 phút và trễ mốc nhận kho 5 phút; tới điểm trước 09:40 không làm cả công việc đạt. Nếu xin đổi khung, phải xác nhận ai duyệt, cuối khung mới, ca tài xế, khả năng nhận kho và ảnh hưởng lên cam kết; chỉ có lời đồng ý tại `C` chưa sửa được điều kiện kho. Lưu phiên bản, không sửa giờ sự việc.

3. **Bài 3 — Phân bổ theo chứng cứ thực nhận:**

   | Phần hàng | Nhận giữ có căn cứ | Phạm vi xử lý tiếp |
   |---|---|---|
   | Q1–Q3 | Xe A, sự việc 09:55 | Theo dõi về kho; muốn chuyển xe phải có bàn giao vật lý riêng, không giao B lấy lại ở người gửi |
   | Q4 | Chưa có căn cứ hãng nhận; khách báo sẵn sàng | Chờ xử lý quyền cũ và kiểm năng lực/lịch của B rồi mới duyệt công việc mới |
   | Q5–Q6 | Chưa có căn cứ hãng nhận | Yêu cầu ca sau với chủ xử lý, lịch chưa chốt không được báo đã lấy |

   Tại 10:12 vẫn chỉ ba kiện được thực nhận, vì biên bản lặp không tạo thêm sự việc. Sáu kiện kế hoạch được đối chiếu thành ba đã nhận và ba chưa nhận, không làm mất phần còn mở. Hai tiêu chí tối thiểu: gửi lại biên bản không tăng tập kiện/tải; khi chưa đủ căn cứ chặn quyền lấy cũ cho Q4, chưa phát hành quyền đồng thời cho B. Thêm kiểm tra rằng đổi kế hoạch không viết lại thời điểm 09:55 hoặc bên giữ của Q1–Q3.

4. **Bài 4 — Vừa tải không đồng nghĩa đã được phép nhận:**

   | Kiện | Bên giữ/nơi đã có căn cứ | Công việc và điều kiện còn mở |
   |---|---|---|
   | Z1–Z2 | A đã xác nhận nhận tại G1 lúc 10:00 | Giữ trong phạm vi A; đề nghị đổi cổng của Z3–Z4 không tác động ngược tới hai kiện này |
   | Z3–Z4 | Chưa có căn cứ A hoặc B nhận; người gửi báo phần này sẵn ở G2 từ 10:20 | Đề nghị đổi điểm chờ xử lý quyền cũ, duyệt phiên bản và xác nhận lịch/cổng cho B |

   Hai kiện cần 100 kg / 0,5 m³; so với năng lực B còn 120 kg / 0,6 m³ thì còn 20 kg / 0,1 m³. Đây chỉ là kết quả kiểm hai đại lượng tải. Chưa có thời gian chạy, lịch phục vụ/nhận kho và xác nhận chặn quyền cũ, nên không kết luận B đã được giao việc hoặc lấy kịp 10:20. Điều độ cần xác nhận tình trạng A qua kênh được phép, giữ cửa sổ chưa chắc chắn có chủ xử lý, chốt phiên bản và thông báo đúng phần hàng. Không tự cho A đến G2 khi xe không phù hợp.

   Ba tiêu chí nghiệm thu: (a) biên bản 10:08 giữ kết quả Z1–Z2 = hai kiện, không tăng tải hoặc đánh dấu Z3–Z4 đã nhận; (b) khi chưa đủ căn cứ thu hồi/chặn quyền cũ, không có hai quyền lấy cùng phần Z3–Z4 đồng thời; (c) chỉ phát hành B khi hồ sơ có khung đã chấp thuận, căn cứ lịch/tiếp cận và phạm vi mới, còn trường hợp thiếu dữ kiện phải hiện chờ với người giải quyết. Không có POD hay tiền thực thu nào phát sinh từ việc đổi cổng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một công việc không vượt giới hạn kg nhưng vẫn không thể gán cho một xe?
2. Khi kế hoạch có điểm dỡ ở kho, có được giảm tải ngay từ lúc phát hành kế hoạch không?
3. Nếu chỉ biết quãng đường của hai phương án, có thể tuyên bố phương án ngắn hơn là tối ưu toàn mạng không?
4. “Xe tới trong khung giờ” khác gì “hoàn tất phục vụ trong khung giờ”?
5. Hai bản tin khác mã nhưng cùng mô tả nhận hàng có đương nhiên là hai lần nhận hoặc là bản trùng không?
6. Tại sao hoàn tất chuyến lấy không chứng minh vận đơn đã giao đủ hoặc COD đã đối soát?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không chỉ có kg:** thể tích, cửa xếp, hạn chế chồng/xoay, tiếp cận và lịch là các ràng buộc độc lập. Một điều kiện không đạt đủ để loại phương án dù đại lượng khác còn dư.
2. **Không giảm tải thực tế theo ý định:** bảng dự kiến có thể mô phỏng dỡ ở kho, nhưng tải thực và trách nhiệm giữ chỉ giảm theo bằng chứng bàn giao xuống được bên nhận chấp nhận. Nếu kho chưa nhận, phải giữ tải và ngoại lệ đang mở.
3. **Không đủ cơ sở tối ưu toàn mạng:** chỉ so được các phương án đã có dữ kiện và thỏa điều kiện. Thiếu đường đi, khả năng xe hoặc khung giờ của phương án khác thì không có căn cứ cho kết luận tối ưu toàn cục.
4. **Mốc ràng buộc khác nhau:** giờ đến chưa cộng chờ, kiểm đếm, xếp và xác nhận. Phải dùng đúng mốc được thỏa thuận, nếu không một xe tới trước cuối khung vẫn có thể kết thúc quá hạn.
5. **Không tự kết luận theo mã hoặc mô tả riêng lẻ:** cần đối chiếu kiện, phạm vi, công việc, thời điểm và bằng chứng. Có thể là hai quan sát, bản sửa hoặc kết quả báo lặp; chỉ hiệu lực đã được xác minh mới tham gia tính tải.
6. **Đó là các nghĩa vụ riêng:** chuyến lấy xác nhận phần nhận và bàn giao kho; POD xác nhận giao đúng phần hàng; khoản thu/nộp có chứng từ riêng. Một kiện chưa giao hoặc khoản thiếu nộp vẫn mở dù chuyến lấy kết thúc.

</details>

## Checklist nghiệm thu

- [ ] Mỗi công việc có phạm vi kiện/phần hàng, điểm lấy, cửa sổ phục vụ, đích nhận và phiên bản đã xác minh.
- [ ] Mọi phương án được lọc tiếp cận và khả năng xếp trước khi so km; chưa rõ thì có chủ xác minh.
- [ ] Kg và m³ được kiểm riêng trên từng chặng, dùng cùng đơn vị và phạm vi bao gói được chấp thuận.
- [ ] Năng lực còn lại trừ tải có thật và phần giữ chỗ theo quy tắc, không dùng lại toàn bộ năng lực cho hai kế hoạch.
- [ ] Lịch chứa chờ, phục vụ, chạy và nhận kho; ghi rõ khung ràng buộc bắt đầu hay kết thúc.
- [ ] Tập kiện được gán duy nhất; phần chưa gán/nhận thiếu xuất hiện với lý do, chủ xử lý và bước tiếp theo.
- [ ] Đổi xe/điểm có phạm vi, quyền cũ và xác nhận chỉ dẫn mới; không phát hành hai quyền lấy đồng thời.
- [ ] Biên bản lặp hoặc đến muộn không tăng tập kiện, giảm tải sai hoặc xóa nhận giữ đã có căn cứ.
- [ ] Kết quả kế hoạch, thực nhận và nhận kho được đối chiếu riêng; chỉ giảm tải theo bàn giao xuống hợp lệ.
- [ ] POD và COD nối đúng kiện/lần giao nhưng không bị đóng theo chuyến lấy; khoản chưa thu tách khỏi thiếu nộp.

## Ghi nhớ khi duyệt một cụm lấy

Hãy kiểm theo thứ tự: **đúng phần hàng → đúng điểm và lịch → đúng loại xe → tải từng chặng → bàn giao cuối → so quãng đường → phát hành quyền thực hiện**. Khi một điều kiện chưa rõ, kết quả hữu ích là một ngoại lệ có đầu mối và bước tiếp theo, không phải một tuyến được đánh dấu hoàn tất giả.

Kế hoạch là cam kết thực hiện có điều kiện, còn quét, biên bản nhận giữ, xác nhận kho, POD và bảng kê COD tạo căn cứ cho các kết quả thực tế khác nhau. Giữ được liên kết và phạm vi giữa chúng giúp gom điểm hiệu quả mà không đánh mất kiện, nhận kép công việc hoặc đóng sớm phần hàng/tiền còn mở.

## Tài liệu tham khảo

- [Google Maps Platform — Load demands and limits](https://developers.google.com/maps/documentation/route-optimization/concepts/load-demands-limits): đối chiếu cách mô tả nhu cầu tải và giới hạn nguồn lực riêng theo đại lượng; không dùng làm giới hạn tải cho phương tiện cụ thể trong ví dụ.
- [Google Maps Platform — Time windows](https://developers.google.com/maps/documentation/route-optimization/concepts/time-windows): tra cứu ràng buộc thời gian của chuyến và công việc; khi áp dụng phải chuyển đúng quy tắc bắt đầu/kết thúc dịch vụ đã thống nhất.
- [Google OR-Tools — Capacity Constraints](https://developers.google.com/optimization/routing/cvrp): tham khảo ý tưởng theo dõi tải tích lũy trên tuyến và nhiều loại năng lực; bài học chỉ dùng để diễn giải yêu cầu vận hành, không triển khai bộ giải.
