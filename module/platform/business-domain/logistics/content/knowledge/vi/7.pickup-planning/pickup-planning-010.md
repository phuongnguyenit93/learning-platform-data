# Thực hành lập kế hoạch lấy hàng khi số kiện vượt tải xe dự kiến

> Số kiện tăng không chỉ làm tăng số lần quét; nó có thể làm phương án đã chốt vượt tải, thiếu chỗ xếp hoặc không còn kịp giờ bàn giao kho. Bài thực hành yêu cầu tìm một phương án thực hiện được, giữ rõ phần hàng và người chịu trách nhiệm, thay vì cố nhét toàn bộ nhu cầu mới vào chuyến cũ hoặc đánh dấu đã lấy theo kế hoạch.

## Mục tiêu học tập

- Tính lại số kiện, khối lượng vật lý và thể tích trên từng xe, từng chặng khi người gửi tăng nhu cầu.
- Kiểm chứng một phương án lấy bằng cả giới hạn tải, quyền tiếp cận, lịch phục vụ và thời điểm hoàn tất bàn giao kho.
- Lập phạm vi nhận tách theo mã kiện cùng điều kiện duyệt, xác nhận chỉ dẫn và trách nhiệm của từng tổ.
- Đối chiếu kế hoạch với tập kiện thực nhận, giữ phần còn mở khi kiện chưa sẵn sàng hoặc bản tin đến muộn.
- Thiết kế tiêu chí nghiệm thu ngăn lấy trùng, vượt tải và nhầm tiền chưa thu với chênh lệch nộp COD.

Toàn bộ mã, tải, kích thước, thời gian và chính sách dưới đây là dữ liệu giả định của một dịch vụ học tập. Giới hạn xe là năng lực khai thác được đơn vị vận hành xác nhận cho tình huống, không phải cách suy tải trọng pháp lý từ tên xe. Người phân tích không được tự nâng các giới hạn đó để làm phương án có vẻ khả thi.

## 1. Phạm vi và sản phẩm cần nộp

Một người gửi báo tăng số kiện sau khi tuyến lấy đã được phân công. Người phân tích phải xác định phần thay đổi, tính lại tải theo từng chặng, xét các lựa chọn và chuyển phương án đã được chấp thuận thành chỉ dẫn có thể thực hiện ngoài hiện trường.

Đầu ra không chỉ là một danh sách điểm ghé. Cần có:

1. Bảng nhu cầu có phiên bản, chỉ rõ mã kiện, điểm lấy, khối lượng và thể tích.
2. Bảng phát hiện giới hạn bị vi phạm của phương án cũ.
3. Phương án mới có phân bổ kiện–xe, giờ phục vụ và mốc bàn giao kho.
4. Bằng chứng chấp thuận nhận tách, người duyệt và xác nhận nhận chỉ dẫn của từng tổ.
5. Nhật ký thực nhận cùng bảng phần hàng còn mở, không lẫn với lượng dự kiến.
6. Bộ tiêu chí nghiệm thu để phát hiện lấy trùng, quá tải, cập nhật muộn và sai tiền.

**Ranh giới đối tượng phải giữ xuyên suốt:**

| Đối tượng | Vai trò trong bài | Không được suy ra |
|---|---|---|
| Đơn hàng `DH-A` | Nhu cầu thương mại của người gửi A | Một đơn chỉ được có một xe lấy |
| Kiện `A01`–`A10` | Đơn vị vật lý nguyên vẹn cần kiểm và bàn giao | Tách việc lấy đồng nghĩa mở một kiện để chia nội dung |
| Vận đơn `VD-A` | Phạm vi dịch vụ theo thỏa thuận của A | Gán thêm xe làm phát sinh thêm COD cho cùng phần hàng |
| Nhiệm vụ lấy `NL-A-V1`, `NL-A-V2` | Phân công nhận những kiện xác định tại người gửi | Nhận nhiệm vụ là đã nhận hàng |
| Lần giao ở chặng cuối | Việc đưa phần hàng tới người nhận, có kết quả và POD riêng | Mỗi chuyến lấy hoặc bản quét là một lần giao cuối |
| Chuyến xe | Tập công việc cùng diễn biến tải và lịch | Một danh sách trên xe chứng minh mọi kiện đã được xếp |

Dịch vụ giả định cho phép cùng một vận đơn có nhiều lượt lấy, nhưng từng lượt phải gắn đúng tập kiện. Nếu doanh nghiệp khác không cho phép, phải chọn phương án khác hoặc làm thủ tục thay đổi phạm vi được duyệt; không mặc định mô hình này áp dụng ở mọi nơi.

## 2. Bộ dữ liệu đầu vào

### 2.1. Nhu cầu ban đầu và thay đổi được báo

Tại 08:00 ngày D, phiên bản `KH-01` đã có 14 kiện, tất cả là hàng thông thường không nguy hiểm. Các kiện trong mỗi dòng có cùng số đo để việc tính toán tự chứa; trong vận hành thật phải dùng số đo của đúng kiện và lần đóng gói.

| Điểm | Mã kiện ban đầu | Số kiện | Mỗi kiện | Tổng khối lượng | Tổng thể tích |
|---|---|---:|---|---:|---:|
| A | `A01`–`A04` | 4 | 35 kg; 0,20 m³ | 140 kg | 0,80 m³ |
| B | `B01`–`B06` | 6 | 35 kg; 0,20 m³ | 210 kg | 1,20 m³ |
| C | `C01`–`C04` | 4 | 40 kg; 0,25 m³ | 160 kg | 1,00 m³ |
| **Tổng** | 14 mã riêng | **14** | | **510 kg** | **3,00 m³** |

Tại 08:15, A đề nghị bổ sung `A05`–`A10`, mỗi kiện 35 kg và 0,20 m³. Thông tin về hàng và điều kiện dịch vụ của sáu kiện bổ sung đã được kiểm tra, nhưng **đề nghị mới chưa tự thay đổi nhiệm vụ đang thực hiện**.

Nhu cầu phiên bản `YC-02` là:

| Điểm | Phạm vi mới | Số kiện | Khối lượng | Thể tích |
|---|---|---:|---:|---:|
| A | `A01`–`A10` | 10 | 350 kg | 2,00 m³ |
| B | Không đổi | 6 | 210 kg | 1,20 m³ |
| C | Không đổi | 4 | 160 kg | 1,00 m³ |
| **Tổng** | 20 mã riêng | **20** | **720 kg** | **4,20 m³** |

Dữ kiện tại 08:15 là A cam kết chuẩn bị đủ 10 kiện trước 09:00. Sau này có một kiện chưa sẵn sàng; đó là sự khác nhau giữa thông tin dùng lập kế hoạch và kết quả quan sát, không phải lý do sửa lại rằng A chỉ từng yêu cầu chín kiện.

### 2.2. Năng lực và điều kiện của xe

| Yếu tố | Xe V1, tổ M | Xe dự phòng V2, tổ N |
|---|---:|---:|
| Khối lượng hàng tối đa cho phép trong bài | 600 kg | 300 kg |
| Thể tích sử dụng đã được xác nhận | 3,50 m³ | 1,80 m³ |
| Vị trí kiện theo phương án xếp phù hợp | 18 | 8 |
| Hàng có sẵn trên xe lúc xuất phát | 0 | 0 |
| Có thể tiếp cận A/B/C theo xác minh | Cả ba điểm | A; chưa duyệt dùng tại B hoặc C |
| Nguồn lực xác nhận | Có xe và tổ M | Có xe, tổ N và quyền nhận phần việc mới |
| Đích giao hàng lấy được | Kho H | Kho H |

Số vị trí kiện là một ràng buộc độc lập của cấu hình này, không phải đơn vị thay thế kg hoặc m³. Giới hạn thể tích cũng không chứng minh xếp được mọi hình dạng: tình huống đã giả định kích thước cửa xe, cách xếp và khả năng chằng giữ phù hợp với các kiện được phân bổ. Nếu chưa có xác nhận đó, phương án còn thiếu điều kiện, dù phép cộng m³ đạt.

Không dùng khối lượng tính cước để quyết định tải thực. Tải trên xe phải dựa trên khối lượng vật lý phù hợp phạm vi đã đo; thể tích và số chỗ xếp được kiểm riêng. Nếu xe đang chở thêm vật phẩm thuộc tải quản lý của chuyến, phải tính vào trạng thái đầu chặng thay vì coi xe rỗng theo thói quen.

### 2.3. Khung giờ và thời gian phục vụ

Tất cả mốc trong bài thuộc ngày D, múi giờ UTC+07:00. Khung dưới đây yêu cầu **hoàn tất phục vụ tại điểm trước hoặc đúng mốc cuối**, không chỉ tới nơi trước mốc cuối.

| Điểm | Có thể phục vụ | Thời gian theo phương án |
|---|---|---|
| A | 09:00–09:45 | Tổ M lấy 4 kiện: 12 phút; tổ N lấy 6 kiện: 15 phút |
| B | 09:30–10:15 | Tổ M lấy 6 kiện: 20 phút |
| C | 10:00–10:45 | Tổ M lấy 4 kiện: 18 phút |
| Kho H | Hoàn tất tiếp nhận trước hoặc đúng 11:30 | Mỗi xe dự phòng 10 phút chờ và 15 phút dỡ/đối chiếu |

A có một vị trí bàn giao; hai tổ không phục vụ đồng thời tại đó. Tổ N được bố trí bắt đầu sau khi tổ M đã kết thúc. Thời gian phục vụ đã bao gồm kiểm, xác nhận bàn giao và xếp hàng ở điểm, không chỉ thời gian đi từ cổng vào.

Thời gian di chuyển dùng trong phương án:

| Chặng | Phút |
|---|---:|
| H → A, V1 | 20 |
| H → A, V2 | 30 |
| A → B, V1 | 20 |
| B → C, V1 | 20 |
| C → H, V1 | 25 |
| A → H, V2 | 30 |

Các thời gian là đầu vào giả định đã được điều phối chấp nhận, không phải dự báo giao thông thời gian thực. Nếu hiện trường báo khác, cần lập lại phương án và kiểm các cửa sổ còn lại; không giữ nguyên bảng cũ chỉ vì đã duyệt.

## 3. Đề bài cần tự giải trước khi xem sản phẩm mẫu

Hãy lập phương án tại 08:20, khi cả hai xe còn ở kho và tổ M chưa nhận chỉ dẫn thay đổi.

- Xác định chính xác phương án `KH-01` còn đúng ở đâu và không thể tiếp tục áp dụng ở đâu nếu nhận toàn bộ `YC-02`.
- Tính số vượt của ba giới hạn nếu V1 lấy đủ 20 kiện mà không dỡ giữa đường.
- So sánh ít nhất ba cách xử lý: thêm xe, bổ sung chuyến dỡ kho, hoặc nhận một phần/đổi hẹn đã được người gửi chấp thuận.
- Chọn một phương án khả thi từ dữ kiện đã cho. Không tự bịa thời gian để chứng minh phương án khác đạt.
- Nêu điều kiện chấp thuận nhận tách và cơ chế không để hai tổ cùng nhận một mã kiện.
- Lập bảng tải sau từng điểm và lịch cả hai xe, tính cả chờ tại A và tiếp nhận ở H.
- Sau khi có nhật ký thực tế ở mục 5, cập nhật lượng đã nhận và phần còn mở mà không thay thế lịch sử kế hoạch.

Không có yêu cầu chứng minh tối ưu toàn cục. Một phương án tính được đầy đủ, đáp ứng giới hạn và giữ được trách nhiệm tốt hơn một tuyến ngắn hơn nhưng thiếu dữ kiện hoặc vi phạm điều kiện cứng.

## 4. Sản phẩm mẫu: phương án hai xe có phân bổ cụ thể

### 4.1. Chứng minh vì sao không thể giữ nguyên một xe

V1 có thể chở phương án ban đầu vì 510 ≤ 600 kg, 3,00 ≤ 3,50 m³ và 14 ≤ 18 vị trí. Phần khối lượng còn lại là 90 kg, nhưng sáu kiện mới cần 210 kg. Không được lấy “còn 90 kg” để kết luận có thể nhận thêm sáu kiện.

Nếu dồn mọi kiện mới vào V1, tải cuối tuyến sẽ là:

| Đại lượng | Nhu cầu mới | Giới hạn V1 | Kết luận |
|---|---:|---:|---|
| Khối lượng | 720 kg | 600 kg | Vượt 120 kg |
| Thể tích | 4,20 m³ | 3,50 m³ | Vượt 0,70 m³ |
| Vị trí kiện | 20 | 18 | Vượt 2 vị trí |

Giảm một đại lượng chưa đủ. Chẳng hạn chuyển hai kiện 35 kg/0,20 m³ sang xe khác sẽ giảm V1 còn 18 kiện nhưng vẫn là 650 kg và 3,80 m³, nên **vẫn không đạt**. Không cho phép “vượt ít”, bỏ qua khoảng cách ngắn hay thay số đo bằng số khai để hợp thức hóa.

Ở chuyến chỉ lấy rồi về kho như bài này, không có dỡ giữa các điểm nên tải tăng dần và cuối tuyến là lớn nhất. Nếu bổ sung dỡ kho, trả bao hoặc công việc giao hàng xen kẽ, phải kiểm tải sau từng nhận/dỡ và bảo toàn nhận giữ, không áp công thức tổng cuối một cách máy móc.

### 4.2. So sánh lựa chọn trước khi chốt

| Lựa chọn | Điều cần chứng minh | Quyết định theo dữ kiện bài |
|---|---|---|
| V1 giữ nguyên và nhận đủ | Mọi chặng dưới mọi giới hạn | Bị loại do vượt cả ba giới hạn |
| Thêm V2 nhận sáu kiện bổ sung ở A | Năng lực V2, tiếp cận A, lịch, quyền nhận tách, không trùng phạm vi | Có đủ dữ kiện để lập phương án khả thi |
| V1 về H dỡ rồi quay ra | Thời gian A → H → điểm tiếp theo, giờ kho, thao tác dỡ và khả năng giữ hẹn B/C | Chưa đủ dữ kiện chặng và chưa có lịch đã kiểm; không tự coi là khả thi |
| Giữ một phần hàng để lượt sau | Người gửi chấp thuận cụ thể phần hàng/giờ mới, không làm mất nhu cầu còn mở | Phương án dự phòng có điều kiện, không phải quyền tự hoãn của tổ lấy |
| Chuyển sang một xe lớn hơn | Xe/tổ thật sự sẵn có, được vào điểm, mọi giới hạn và lịch mới | Chưa có xe cùng dữ kiện đó trong đề, không chọn như thể đã đặt xong |

Điểm quyết định là thêm xe cho phần bổ sung bảo vệ lịch của B/C và không làm xáo trộn tập kiện ban đầu của tổ M. Đây là lựa chọn khả thi theo dữ liệu, không khẳng định rẻ nhất. Nếu cần quyết định chi phí, phải có cước tăng cường, chi phí chờ và hậu quả đổi hẹn cùng quyền phê duyệt; không gán tùy ý giá bằng không cho xe dự phòng.

### 4.3. Chốt phạm vi và điều kiện có hiệu lực

Tại 08:25, điều phối được người có quyền duyệt phương án `KH-02`. A chấp thuận hai lượt lấy nguyên kiện trong cùng buổi, cùng vận đơn `VD-A`; không mở kiện hoặc chia sản phẩm bên trong.

| Nhiệm vụ có hiệu lực | Tổ/xe | Tập kiện được nhận | Thời điểm thực hiện dự kiến |
|---|---|---|---|
| `NL-A-V1` | M / V1 | `A01`–`A04` | 09:00–09:12 |
| `NL-B-V1` | M / V1 | `B01`–`B06` | 09:32–09:52 |
| `NL-C-V1` | M / V1 | `C01`–`C04` | 10:12–10:30 |
| `NL-A-V2` | N / V2 | `A05`–`A10` | 09:15–09:30 |

Hai tập kiện tại A không giao nhau. Nếu nhãn chưa có từ trước, phải có cách nhận diện kiểm được theo quy trình trước khi phân tách; không thay tập mã bằng câu “mỗi người lấy một nửa”.

Tổ M và N xác nhận đã nhận đúng phiên bản trước xuất phát; người gửi A biết tổ nào nhận tập nào. Phiên bản `KH-01` được giữ để truy vết nhưng không tiếp tục phân công thêm sáu kiện mới cho M. Nếu M đã ở hiện trường hoặc đã nhận một phần hàng, phải xác nhận trạng thái thực và thu hồi/đổi chỉ dẫn đúng phạm vi trước khi cho người khác làm; không dùng việc thiết bị M mất mạng làm bằng chứng M chưa lấy.

Bốn điểm thiết kế cần giải thích:

1. **Giữ tuyến gốc cho phần hàng đã chốt:** hạn chế ảnh hưởng đến B/C, tránh biến thay đổi ở A thành trễ toàn tuyến.
2. **Phân bổ theo mã kiện, không theo số đếm:** chống hai tổ cùng lấy A01 trong khi A10 bị bỏ sót.
3. **Ghi riêng chấp thuận và thực nhận:** `KH-02` cho phép tổ N nhận sáu kiện, nhưng không chứng minh đủ sáu kiện đã sẵn sàng.
4. **Giữ nghĩa vụ dịch vụ ở đúng cấp:** hai chuyến lấy không tạo hai vận đơn hoặc hai lần thu COD cho cùng một kiện chỉ vì điều phối cần thêm xe.

### 4.4. Kiểm tải sau từng điểm

V1 theo phương án:

| Mốc | Nhận thêm | Số kiện trên xe | Khối lượng trên xe | Thể tích trên xe |
|---|---|---:|---:|---:|
| Rời H | Chưa có | 0 | 0 kg | 0 m³ |
| Rời A | A01–A04 | 4 | 140 kg | 0,80 m³ |
| Rời B | B01–B06 | 10 | 350 kg | 2,00 m³ |
| Rời C | C01–C04 | 14 | 510 kg | 3,00 m³ |
| H chấp nhận dỡ đủ | Dỡ đúng 14 kiện | 0 | 0 kg | 0 m³ |

Cả ba đại lượng đều dưới giới hạn V1 trên mọi chặng. V2 dự kiến nhận sáu kiện A05–A10: 6 vị trí, 210 kg, 1,20 m³, đều dưới giới hạn 8 vị trí, 300 kg, 1,80 m³. Phần dư ở xe khác không bù được việc V1 vượt tải: ràng buộc áp dụng cho từng xe, từng chặng, không chỉ tổng đội xe.

### 4.5. Kiểm lịch và điểm kết thúc

| Xe | Mốc | Giờ |
|---|---|---|
| V1 | Xuất H | 08:30 |
| V1 | Đến A, chờ tới giờ mở | 08:50, chờ 10 phút |
| V1 | Phục vụ A | 09:00–09:12 |
| V1 | Di chuyển A → B | 09:12–09:32 |
| V1 | Phục vụ B | 09:32–09:52 |
| V1 | Di chuyển B → C | 09:52–10:12 |
| V1 | Phục vụ C | 10:12–10:30 |
| V1 | Về H | 10:30–10:55 |
| V1 | Chờ và dỡ/đối chiếu H | 10:55–11:20 |
| V2 | Xuất H; đến A | 08:40; 09:10 |
| V2 | Chờ vị trí; phục vụ A | Chờ đến 09:15; 09:15–09:30 |
| V2 | Về H; chờ và dỡ/đối chiếu | 09:30–10:00; 10:00–10:25 |

Các lần phục vụ kết thúc trong khung cho phép; hai tổ không dùng vị trí bàn giao A cùng lúc. Cả hai xe hoàn tất tiếp nhận H trước 11:30. Khoảng dư của V1 là 10 phút tính đến hạn hoàn tất kho, không phải 35 phút từ lúc tới cổng. Khoảng dư nhỏ cần được theo dõi; không được sử dụng cùng 10 phút dự phòng cho nhiều lần phát sinh mà không tính lại.

```mermaid
flowchart TD
    A["Nhận thay đổi số kiện có phạm vi"] --> B["Đối chiếu trạng thái nhiệm vụ và thực nhận"]
    B --> C["Tính lại khối lượng, thể tích và chỗ xếp từng chặng"]
    C --> D{"Phương án cũ còn đạt?"}
    D -->|Không| E["Lập lựa chọn thêm xe hoặc đổi lượt có điều kiện"]
    D -->|Có| F["Kiểm lịch và xác nhận chỉ dẫn"]
    E --> G["Kiểm lịch, tiếp cận và quyền nhận tách"]
    G --> H["Duyệt phương án với tập kiện không trùng"]
    H --> F
    F --> I["Kiểm nhận thực tế và ghi bằng chứng"]
    I --> J{"Có kiện chưa nhận hoặc số đo thay đổi?"}
    J -->|Có| K["Giữ phần còn mở, giao người xử lý và tính lại"]
    J -->|Không| L["Bàn giao kho và đối chiếu đúng tập kiện"]
    K --> L
    L --> M["Theo dõi kết quả giao và COD ở nghĩa vụ riêng"]
```

## 5. Nhật ký thực tế và cập nhật phương án

### 5.1. Diễn biến không giống hoàn toàn kế hoạch

Tổ N phát hiện A10 chưa được đóng xong. Theo phương án dự phòng đã được điều phối và A chấp thuận tại 09:28, N nhận năm kiện đã sẵn sàng, A10 được giữ ở A chờ lượt ngày D+1. Khách xác nhận giờ sẵn sàng mới; điều phối giao người xử lý phần còn mở. Không có việc mở A10 để lấy một phần.

| Sự việc | Thời điểm xảy ra | Thời điểm máy chủ nhận | Căn cứ và cách xử lý |
|---|---|---|---|
| M nhận A01–A04 | 09:12 | 09:35 | Bảng kê `BG-A-M` xác nhận bốn mã; không kéo A05–A10 sang đã nhận |
| N tới A | 09:10 | 09:11 | Chưa đồng nghĩa nhận giữ; chờ vị trí tới 09:15 |
| N nhận A05–A09 | 09:28 | 10:05 | Thiết bị ngoại tuyến; `BG-A-N` xác nhận đúng năm kiện |
| A10 chưa sẵn sàng, chấp thuận đổi lượt | 09:28 | 10:05 | Hồ sơ `MO-A10` có bên giữ A, mục tiêu D+1 và đầu mối điều phối |
| Gửi lại sự kiện nhận của N | 09:28 | 10:07 | Cùng mã sự kiện, cùng năm mã và căn cứ; không tăng thành mười kiện |
| Bản tin kế hoạch cũ đến muộn | 08:00 | 10:08 | Là phiên bản KH-01; không xóa chỉ dẫn KH-02 hoặc kết quả thực nhận |
| H xác nhận năm kiện từ V2 | 10:23 | 10:23 | N phục vụ 09:15–09:28, về H 09:58; chờ/dỡ kết thúc 10:23 |
| H xác nhận 14 kiện từ V1 | 11:20 | 11:20 | Đúng tập A01–A04, B01–B06, C01–C04 |

Tại 09:18, nếu máy chủ chưa thấy M nhận A01–A04, không được phân công N “nhận đủ 10 để chắc ăn”. Tập N được giao vẫn chỉ A05–A10. Khi cần thay phạm vi, điều phối phải xác minh với tổ đang giữ việc, người gửi và bằng chứng thực nhận, không dùng sự thiếu dữ liệu làm chứng cứ chưa nhận hàng.

Mốc sự việc, mốc tiếp nhận và mốc chấp nhận kết quả cần giữ riêng. Kết quả hồi cứu có thể xác nhận N nhận năm kiện lúc 09:28, trong khi báo cáo tại 09:40 vẫn phải thể hiện chưa nhận đủ dữ liệu từ N. Không viết lại báo cáo cũ thành như hệ thống đã biết mọi việc từ đầu.

### 5.2. Bảng đối chiếu sau khi kho nhận đủ dữ liệu

| Phạm vi | Đã nhận vào mạng | Khối lượng | Thể tích | Phần còn mở |
|---|---:|---:|---:|---|
| A | 9 kiện | 315 kg | 1,80 m³ | A10: 1 kiện, 35 kg, 0,20 m³, còn ở người gửi |
| B | 6 kiện | 210 kg | 1,20 m³ | Không còn trong lần lấy này |
| C | 4 kiện | 160 kg | 1,00 m³ | Không còn trong lần lấy này |
| **Tổng** | **19 kiện** | **685 kg** | **4,00 m³** | **1 kiện, 35 kg, 0,20 m³** |

Ba phép bảo toàn phải cùng đạt:

- Số kiện: **20 = 19 đã nhận + 1 còn mở**.
- Khối lượng: **720 = 685 + 35 kg**.
- Thể tích: **4,20 = 4,00 + 0,20 m³**.

Đây là phân bổ theo dữ kiện bài, không suy rằng thực tế số đo luôn trùng khai báo. Nếu cân/đo thực khác, lưu cả dữ liệu gốc, số được chọn, phạm vi và quyết định; chỉ cộng các đại lượng cùng cơ sở. Không sửa tổng yêu cầu thành 19 để che mất A10, và không gắn A10 là thất lạc vì chưa từng có bằng chứng hãng đã nhận giữ.

Tải thực lớn nhất V2 là năm kiện, 175 kg và 1,00 m³. Không ghi 210 kg/1,20 m³ là thực nhận chỉ vì đó là số khi duyệt. H tiếp nhận đúng năm kiện từ N; nếu bảng kê N gửi có sáu mã còn hàng thực chỉ có năm, phải mở sai lệch bàn giao chứ không nhờ H quét thêm một lần để đủ số.

### 5.3. Gắn trách nhiệm cho phần chưa hoàn thành

Hồ sơ A10 tối thiểu cần: mã kiện và dòng nhu cầu, lý do chưa nhận, bên đang giữ, ai chấp thuận đổi lượt, giờ sẵn sàng mới, người điều phối chịu trách nhiệm, hạn xác nhận lịch và liên hệ xử lý. Mục tiêu D+1 chỉ thành hẹn đã chốt khi có đủ điều kiện và được các bên chấp thuận theo dịch vụ.

Đóng nhiệm vụ của N ở kết quả “nhận 5/6, A10 đã chuyển hồ sơ còn mở” không đồng nghĩa đóng toàn yêu cầu A. Báo cáo vận hành cần truy từ A10 sang phần chưa nhận, không chỉ hiển thị chuyến V2 đã về kho để khiến bộ phận chăm sóc khách tưởng đã lấy đủ.

Nếu A10 được hủy trước nhận theo yêu cầu mới, phải có quyết định hủy đúng phạm vi và điều kiện được phép. Khi đó bảng đối chiếu chuyển sang **20 = 19 đã nhận + 1 hủy trước nhận**, giữ lịch sử từ còn mở sang hủy, không ghi như A10 chưa từng tồn tại.

## 6. Tiền thu hộ và kết quả giao không được đi theo số chuyến lấy

Để kiểm tra tác động xuống chặng cuối, dùng riêng một phần hàng của `VD-A`. Phần mở rộng này không thay đổi kế hoạch tải ở trên:

- A01 có COD đã phân bổ 300.000 đồng; A05 có COD 200.000 đồng; A10 có COD 100.000 đồng.
- Các kiện A còn lại trong ví dụ không thu COD; phí dịch vụ do người gửi thanh toán riêng, không cộng vào COD.
- Ngày D+1, A01 và A05 được giao thành công bằng các kết quả/POD gắn đúng kiện và lần giao tương ứng. Khách trả đủ 500.000 đồng.
- A10 vẫn chưa được hãng nhận ở mốc chốt của phần mở rộng này; chưa có giao thành công hay tiền thực thu cho A10.
- Bảng kê nộp từ các khoản A01/A05 có quỹ thực nhận 490.000 đồng, phát sinh chênh 10.000 đồng.

Kết luận đúng: COD kế hoạch của ba kiện là 600.000 đồng; thực thu đã xác nhận 500.000; 100.000 của A10 là khoản **chưa phát sinh thu**, không phải tiền nhân viên đã thu rồi làm thiếu. Trong 500.000 đã thu, 490.000 đã được nhận nộp và 10.000 cần đối soát theo đúng người giữ tiền/bảng kê.

Không tạo thêm 300.000 hoặc 200.000 khi có hai xe lấy, hai lần gửi POD hoặc một bản ghi kế hoạch cũ. Cũng không tự giảm nghĩa vụ A10 xuống 0 chỉ vì ngày D chưa lấy được. Nếu hủy A10 hay sửa COD về sau, phải có quyết định cùng phiên bản, không dùng sửa nghĩa vụ để cân một chênh lệch nộp tiền đã tồn tại.

Điểm nghiệm thu là các hồ sơ hàng và tiền liên kết được nhưng không thay thế nhau: nhận vào mạng, kho nhận chặng, giao cho khách, thu tiền, nộp quỹ và chuyển tiền cho chủ hàng là những kết quả khác nhau. Bài không có bằng chứng chuyển trả chủ hàng nên không được báo đã thanh toán xong cho A.

## 7. Bộ quy tắc và tiêu chí nghiệm thu

| Mã | Tình huống kiểm | Kết quả cần quan sát |
|---|---|---|
| AC-01 | A tăng từ 4 lên 10 kiện | Hệ thống giữ YC-02, tính lại 720 kg/4,20 m³/20 vị trí; không tự nhận vào KH-01 |
| AC-02 | Người dùng cố gán toàn bộ lên V1 | Chặn phương án vượt 120 kg, 0,70 m³ và 2 vị trí, không cho miễn trừ tùy ý |
| AC-03 | Chuyển chỉ hai kiện sang V2 | Vẫn phát hiện V1 còn vượt khối lượng/thể tích dù số vị trí vừa 18 |
| AC-04 | Chọn KH-02 | Có người duyệt, chấp thuận nhận tách và tổ M/N xác nhận đúng tập kiện không giao nhau |
| AC-05 | N muốn quét A03 | Không ghi nhận A03 vào phạm vi N một cách tự động; yêu cầu đối chiếu nhiệm vụ và nhận giữ thực |
| AC-06 | N nhận năm trong sáu kiện | Ghi năm mã thực nhận; A10 có hồ sơ còn mở, bên giữ và đầu mối tiếp theo |
| AC-07 | N gửi lại cùng sự kiện nhận | Chỉ một kết quả nhận năm kiện; nhật ký gửi lại vẫn truy được |
| AC-08 | KH-01 tới sau bằng chứng KH-02 | Lưu lịch sử nhưng không hạ phiên bản thực hiện hoặc làm mất kết quả đã chấp nhận |
| AC-09 | Một xe chỉ tới cổng H trước 11:30 | Chưa tự kết luận đúng hạn hoàn tất tiếp nhận; phải có mốc chờ/dỡ/đối chiếu |
| AC-10 | Kho nhận thiếu một mã trong bảng kê | Mở sai lệch đúng tập kiện và bên bàn giao; không tạo quét giả cho đủ số |
| AC-11 | POD A05 gửi lại sau mất mạng | Không tạo lần giao, kết quả nhận hay khoản thu 200.000 thứ hai |
| AC-12 | Quỹ nhận 490.000 của khoản thu 500.000 | Giữ giao hàng đã chứng minh; mở chênh 10.000, không lẫn 100.000 chưa thu của A10 |

Để tự kiểm tính tải, có thể dùng phiếu sau mà không cần triển khai phần mềm tối ưu tuyến:

```text
PHƯƠNG ÁN: KH-02, phạm vi ngày D
V1: A01–A04 + B01–B06 + C01–C04
    lớn nhất dự kiến = 14 kiện / 510 kg / 3,00 m³
    hoàn tất kho dự kiến = 11:20 <= 11:30
V2: A05–A10
    lớn nhất dự kiến = 6 kiện / 210 kg / 1,20 m³
    hoàn tất kho dự kiến = 10:25 <= 11:30
PHẠM VI KHÔNG TRÙNG: đạt theo danh sách mã được duyệt
THỰC TẾ: 19 kiện / 685 kg / 4,00 m³ đã nhận
CÒN MỞ: A10, 1 kiện / 35 kg / 0,20 m³, bên giữ A
LƯU Ý: giờ và tải dự kiến không phải bằng chứng thực nhận
```

Phiếu là sản phẩm phân tích, không thay biên bản bàn giao hoặc quyền duyệt. Khi có số đo, nhân sự hoặc thời gian mới, phải ghi phiên bản và tính lại các chặng bị ảnh hưởng trước khi xác nhận thực hiện.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ so tổng số kiện với số chỗ xe | 18 kiện có thể vẫn vượt kg hoặc m³ | Kiểm độc lập từng chiều; trong bài chuyển hai kiện vẫn để V1 ở 650 kg/3,80 m³ |
| Cộng tổng sức chứa hai xe rồi cho rằng phân bổ nào cũng được | Một xe vượt dù cả đội còn dư | Lập bảng tải từng xe sau từng nhận/dỡ và kiểm lịch riêng |
| Thấy còn 90 kg nên nhận thêm sáu kiện | Phần bổ sung cần 210 kg, vượt giới hạn | Tính lượng mới từ mã/số đo, không dùng số kiện như khối lượng đồng đều chưa xác nhận |
| Chia việc bằng câu “mỗi tổ lấy một ít” | Lấy trùng mã, bỏ sót kiện và khó xác định bên giữ | Giao tập kiện không giao nhau, phiên bản có hiệu lực và bằng chứng nhận chỉ dẫn |
| Đổi xe trên màn hình khi tổ cũ mất mạng | Cả hai tổ có thể cùng làm hoặc không ai nhận phần còn mở | Xác minh thực nhận/thu hồi đúng phạm vi, giữ trạng thái chưa rõ và người xử lý |
| Chốt sáu kiện đã nhận vì phương án giao N sáu kiện | Che A10 chưa sẵn sàng và làm sai bảng kê kho | Lưu riêng kế hoạch và tập mã thực nhận, tạo phần còn mở có trách nhiệm |
| Chỉ tính giờ tới cổng kho | Bỏ chờ và dỡ làm báo sai việc kịp chuyến tiếp | Chốt điều kiện hạn là tới/bắt đầu/hoàn tất, rồi tính đúng các thao tác liên quan |
| Dùng tiền chưa thu hoặc sửa POD để cân chênh nộp | Sai trách nhiệm hàng/tiền và mất dấu chứng cứ | Tách COD kế hoạch, thực thu, thực nộp; mở chênh đúng khoản và giữ lịch sử sửa |

## Bài thực hành

Các bài dưới đây là ca độc lập, không cộng thêm vào tổng 20 kiện của sản phẩm mẫu. Ghi rõ mọi giả định bổ sung; nếu thiếu dữ kiện để chốt lịch thì kết luận “chưa đủ căn cứ” cùng danh sách cần xác minh, không tự bịa một tuyến đạt.

### Bài 1 — Số kiện vừa chỗ nhưng thể tích không vừa

Xe T có giới hạn 500 kg, 2,40 m³ và 16 vị trí; đang rỗng. Nhóm X có 8 kiện, mỗi kiện 25 kg/0,18 m³. Nhóm Y có 6 kiện, mỗi kiện 30 kg/0,20 m³. Cả hai nhóm là kiện nguyên vẹn có thể lấy tách theo mã khi khách chấp thuận; chưa có thời gian đi và khung phục vụ.

Yêu cầu:

- Tính tổng ba đại lượng và chỉ ra giới hạn vi phạm.
- Tìm số kiện tối thiểu cần chuyển khỏi T nếu chỉ chọn nguyên kiện nhóm Y, xét thuần tải.
- Nêu vì sao kết quả đó chưa đủ để duyệt toàn phương án lấy.

### Bài 2 — Một chuyến dỡ giữa tuyến có thực sự kịp?

Xe U đã nhận nhóm A xong lúc 09:20, đang chở 250 kg/1,50 m³. Giới hạn là 400 kg/2,50 m³. Nhóm B cần lấy 200 kg/1,20 m³, yêu cầu hoàn tất tại B trước hoặc đúng 10:20. Đi A → kho mất 15 phút; kho chờ và dỡ tổng 20 phút; kho → B mất 20 phút; phục vụ B mất 15 phút. Không có nguồn lực thứ hai được xác nhận.

Yêu cầu:

- Chứng minh vì sao không thể đi thẳng nhận B khi chưa dỡ.
- Tính mốc hoàn tất B nếu về kho trước.
- Nêu quyết định và phương án cần xin chấp thuận.

### Bài 3 — Bản tin muộn không phải phần hàng còn lại

Nhiệm vụ lấy có tám mã `Q01`–`Q08`, mỗi kiện 10 kg/0,10 m³. Tổ P đã nhận `Q01`–`Q05` lúc 10:00 theo biên bản ngoại tuyến. Máy chủ chưa nhận kết quả lúc 10:05. Điều phối dự định giao tổ R nhận cả tám kiện. Tại 10:10, người gửi xác nhận năm kiện đã giao P, ba kiện còn ở điểm. Tổ P xác nhận chỉ còn ba kiện chưa nhận và chấp nhận kết thúc phần đó để bàn giao cho R. Tổ R nhận đúng ba kiện lúc 10:30; bản tin P tới lúc 10:40 và gửi lại lúc 10:42.

Yêu cầu:

- Viết phạm vi nhiệm vụ mới của R và điều kiện để nó có hiệu lực.
- Lập bảng thực nhận và nhận giữ ở mốc 10:35, 10:45, phân biệt dữ liệu nguồn với kết luận đã xác minh.
- Nêu hai kiểm thử chống lấy trùng và một kiểm thử không nhân đôi số lượng khi gửi lại.

### Bài 4 — Tăng kiện, một vị trí bàn giao và kết quả ngoại tuyến

Ca này độc lập với KH-02. Tại 10:00 ngày D, xe V1 ở điểm P, đã giữ tám kiện nhận trước đó: tổng 240 kg/1,60 m³. Giới hạn V1 là 12 vị trí, 400 kg và 2,50 m³. Tải đầu chặng này không được bỏ khỏi phép tính.

Điểm R có năm kiện nguyên vẹn R01–R05, mỗi kiện 25 kg/0,20 m³; trong đó R05 vừa được bổ sung vào yêu cầu bốn kiện cũ. Phải hoàn tất phục vụ tại R trước hoặc đúng 10:40. Từ P tới R mất 15 phút; V1 phục vụ bốn kiện trong 15 phút. Xe V2 đang rỗng, có giới hạn 4 vị trí/100 kg/0,60 m³, đã được xác nhận tiếp cận R; V2 được bố trí tới R lúc 10:20 và cần 8 phút để nhận một kiện. R chỉ có một vị trí bàn giao. Người gửi và điều phối chấp thuận chuyển riêng R05 sang V2; hai tổ xác nhận đúng tập mã và lịch trước khi thực hiện.

V1 tới R lúc 10:15. Đến 10:28, tổ V1 đã nhận R01–R03 theo biên bản, còn R04 chưa sẵn sàng. Người gửi và điều phối chấp thuận để R04 ở người gửi chờ mục tiêu D+1; hồ sơ MO-R04 giao đầu mối X xác nhận lịch trước 16:00 D. V1 kết thúc phục vụ lúc 10:28. Tổ V2 vẫn nhận riêng R05 trong 10:30–10:38; biên bản ghi đủ một kiện, thiết bị ngoại tuyến. Bản tin V2 tới máy chủ lúc 11:05 và gửi lại lúc 11:06. Đến 11:10, cả hai biên bản nhận đã được kiểm chấp nhận; chưa có bàn giao khác. Không có dữ kiện đường về kho trong ca này.

Yêu cầu:

- Tính tải V1 nếu cố nhận cả năm kiện; chỉ rõ chiều vi phạm và phương án dự kiến khi chuyển riêng R05.
- Lập lịch tại R để hai tổ không dùng chung vị trí; kiểm điều kiện hoàn tất 10:40, không chỉ giờ tới.
- Lập bảng tải thực từng xe và phần yêu cầu R còn mở tại 11:10, không cộng lại bản gửi 11:06. Nêu điều đã chứng minh và điều chưa thể kết luận về bàn giao kho.
- Viết ba tiêu chí nghiệm thu về phạm vi R04, bản tin R05 gửi lại và việc không sửa kế hoạch thành kết quả thực nhận.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Kiểm ba chiều tải:** tổng 14 kiện, 380 kg và 2,64 m³; vượt 0,24 m³. Chuyển một kiện Y chỉ giảm 0,20 m³ nên chưa đủ; chuyển hai kiện Y để lại 12 kiện, 320 kg, 2,24 m³ và đạt tải. Tuy nhiên còn phải có xe nhận hai kiện, tiếp cận, lịch, chấp thuận khách và phân bổ mã không trùng. Không được gọi đây là phương án đã duyệt chỉ từ phép tính tải.

2. **Bài 2 — Kiểm cả thao tác dỡ và hạn phục vụ:** nhận thêm B làm tải 450 kg/2,70 m³, vượt cả hai chiều. Về kho lúc 09:35, xong dỡ 09:55, tới B 10:15 và xong 10:30, muộn 10 phút. Không phát hành tuyến này như đã đáp ứng hẹn. Cần xác nhận xe/tổ khác hoặc đề nghị khung mới với khách; nếu chưa có chấp thuận, ghi phần chưa phục vụ, người xử lý và cam kết gốc còn được lưu. Không tự kéo dài hạn B thành 10:30 để xóa sai lệch.

3. **Bài 3 — Giữ đúng phạm vi còn lại:** R chỉ nhận Q06–Q08 sau khi phạm vi cũ được xác minh/kết thúc và R chấp nhận chỉ dẫn; không gán Q01–Q05 lần nữa. Sau xác minh hợp lệ, tổng hàng đã nhận là tám mã riêng, 80 kg/0,80 m³, với P giữ năm và R giữ ba nếu chưa có bàn giao khác. Báo cáo 10:35 cần chỉ rõ nguồn/căn cứ nào đã chấp nhận, không giả rằng sự kiện ngoại tuyến đã đến máy chủ từ 10:00. Tại 10:45 không cộng hai bản gửi của P thành mười kiện. Kiểm thử có thể chặn Q03 trong nhiệm vụ R, giữ hồ sơ xung đột khi P chưa xác nhận phạm vi và bảo đảm gửi lại cùng sự kiện P không đổi tổng tám.

   Bảng cần tách sự việc theo đề khỏi dữ liệu đã chấp nhận:

   | Mốc | Sự việc đã xảy ra theo đề | Dữ liệu/kết luận được phép thể hiện |
   |---|---|---|
   | 10:35 | P đã nhận 5 mã/50 kg/0,50 m³; R đã nhận 3 mã/30 kg/0,30 m³; chưa có bàn giao khác | Máy chủ chưa có bản tin gốc của P. Xác nhận lúc 10:10 có thể làm căn cứ kiểm chấp nhận năm mã nếu đúng thẩm quyền; ba mã của R cần biên bản và mốc chấp nhận tương ứng. Đề chưa cho mốc hệ thống nhận/duyệt kết quả R, không được tự ghi đã biết từ 10:30 |
   | 10:45 | Vẫn tám mã riêng, 80 kg/0,80 m³; P giữ năm, R giữ ba | Máy chủ đã nhận bản tin P lúc 10:40 và gửi lại 10:42. Sau kiểm hợp lệ chỉ một kết quả năm mã; kết luận tổng tám mã cần đủ căn cứ của cả hai tổ, không lấy giờ tải lên làm giờ nhận giữ |

   Nếu phiếu yêu cầu một số “đã được hệ thống chấp nhận tại mốc chốt”, cần bổ sung mốc tiếp nhận/duyệt của R và mốc duyệt bản tin P. Có thể báo đầy đủ sự việc theo đề và nêu thiếu dữ kiện về chấp nhận, thay vì tự lấp mốc còn thiếu. Hai kiểm thử phạm vi là chặn Q03 trong nhiệm vụ R và không mở nhiệm vụ R khi phần cũ chưa kết thúc; kiểm thử gửi lại là tổng không đổi khi P gửi cùng năm mã hai lần.

4. **Bài 4 — Tính lại và khép kết quả theo bằng chứng:** nhận cả năm làm V1 có 13 kiện, 365 kg và 2,60 m³. Khối lượng đạt nhưng vượt một vị trí và 0,10 m³, nên không thể duyệt nguyên phương án. Chuyển đúng R05 để V1 dự kiến nhận bốn kiện thì tải V1 thành 12 kiện/340 kg/2,40 m³, đạt cả ba chiều; V2 dự kiến một kiện/25 kg/0,20 m³ cũng đạt.

   Lịch dự kiến V1 10:15–10:30, V2 chờ sau khi tới 10:20 rồi phục vụ 10:30–10:38. Hai lượt không trùng vị trí và đều hoàn tất trước 10:40. Thực tế V1 kết thúc 10:28 nhưng việc kết thúc sớm không tự chuyển R04 vào nhiệm vụ V2; phạm vi đã chấp thuận của V2 vẫn chỉ R05.

   | Phạm vi tại 11:10 | Số kiện | Khối lượng | Thể tích | Căn cứ/kết quả |
   |---|---:|---:|---:|---|
   | Tải V1 | 11 | 315 kg | 2,20 m³ | Tám kiện đầu chặng và R01–R03 đã nhận |
   | Tải V2 | 1 | 25 kg | 0,20 m³ | Một R05 theo biên bản được chấp nhận; không nhân đôi khi gửi lại |
   | Riêng yêu cầu R đã nhận | 4 | 100 kg | 0,80 m³ | R01–R03 và R05, là bốn mã khác nhau |
   | Riêng yêu cầu R còn mở | 1 | 25 kg | 0,20 m³ | R04 ở người gửi; X giữ đầu mối MO-R04, hẹn D+1 chưa tự coi đã chốt |

   Riêng R bảo toàn 5 = 4 nhận + 1 còn mở, 125 = 100 + 25 kg và 1,00 = 0,80 + 0,20 m³. Tổng hai xe đang giữ là 12 kiện/340 kg/2,40 m³, bao gồm tám kiện đã giữ trước R; không nhầm tổng này với lượng mới nhận ở R. Các biên bản chứng minh nhận ở R, chưa chứng minh kho đã nhận hoặc kịp giờ kho vì thiếu chặng về và thao tác kho.

   Ba tiêu chí mẫu: (a) khi đóng nhận tách V1, R04 vẫn nối được MO-R04 với bên giữ, X và hạn 16:00, không tự báo đã lấy đủ; (b) khi cùng bản tin R05 tới lần hai, V2 vẫn chỉ một kiện và riêng yêu cầu R vẫn bốn mã đã nhận; (c) báo cáo giữ phương án bốn kiện cho V1 bên cạnh kết quả ba kiện thực nhận, không sửa ngược kế hoạch để che phần R04 chưa hoàn tất. Nếu cần lấy R04 về sau, phải có nhiệm vụ/lịch và năng lực mới được chấp thuận, không tự tận dụng V2 để vi phạm mốc hoàn tất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng sức chứa của hai xe còn dư không đủ để chứng minh phương án phân bổ đạt?
2. Khi số kiện vừa số vị trí, còn phải kiểm những chiều tải và điều kiện khai thác nào?
3. Nếu yêu cầu chỉ nói “trước 11:30”, phải làm rõ điều gì trước khi tính lịch tới kho?
4. Một nhiệm vụ được giao sáu mã có thể đóng ở kết quả nhận năm mã không? Điều kiện quản lý phần còn lại là gì?
5. Vì sao chưa thấy bản tin từ tổ lấy không phải bằng chứng rằng tổ đó chưa nhận hàng?
6. Trong sản phẩm mẫu, 100.000 đồng COD của A10 khác 10.000 đồng chênh nộp như thế nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Ràng buộc gắn với từng xe và từng chặng.** Một xe vượt kg hoặc m³ vẫn không đạt dù xe kia rỗng; cần phân bổ cụ thể cùng lịch, tiếp cận và quyền nhận tách chứ không chỉ cộng sức chứa đội xe.
2. **Kiểm khối lượng vật lý, thể tích và khả năng xếp/tiếp cận.** Số vị trí chỉ là một chiều; hình dạng, cửa xe và cách xếp được chấp thuận có thể còn giới hạn khác. Phải dùng đúng số đo, tải đầu chặng và thay đổi sau từng nhận/dỡ.
3. **Xác định mốc tới cổng, bắt đầu hay hoàn tất tiếp nhận.** Ba mốc khác nhau do chờ, dỡ và đối chiếu; thêm múi giờ và quy tắc biên bằng hạn. Trong sản phẩm mẫu, điều kiện là hoàn tất trước hoặc đúng 11:30 nên phải tính cả 25 phút tại H.
4. **Có thể kết thúc công việc lần đó bằng kết quả nhận tách khi được phép.** Phải lưu năm mã thực nhận, một mã chưa nhận, bên đang giữ, căn cứ đổi lượt/hủy, đầu mối và hạn xử lý. Đóng lần làm không tự đóng nhu cầu sáu kiện.
5. **Dữ liệu có thể chưa tải lên hoặc đang chờ chấp nhận.** Phải xác minh với người thực hiện, người gửi và bằng chứng đúng tập kiện trước điều chuyển; nếu chưa rõ, giữ hồ sơ chờ cùng người xử lý, không giao lại toàn bộ để lấy trùng.
6. **100.000 là nghĩa vụ kế hoạch chưa phát sinh thực thu; 10.000 là chênh giữa 500.000 đã thu và 490.000 đã nộp.** Hai khoản cần trạng thái và đầu mối khác nhau. Không dùng việc A10 chưa lấy hoặc sửa POD để làm mất chênh lệch của tiền thực thu.

</details>

## Checklist nghiệm thu

- [ ] Nhu cầu có phiên bản và tập mã kiện; phần tăng/giảm không làm mất nghĩa vụ gốc.
- [ ] Tải đầu mỗi chặng được giữ đủ; kg vật lý, m³ và vị trí được kiểm độc lập cho từng xe.
- [ ] Phương án không mượn sức chứa xe khác để hợp thức hóa một xe vượt giới hạn.
- [ ] Lịch tính đủ đi, chờ, phục vụ, dỡ và đối chiếu; mốc tới/bắt đầu/hoàn tất được ghi rõ.
- [ ] Quyền tiếp cận điểm, nguồn lực, khả năng xếp và chấp thuận nhận tách đều có căn cứ.
- [ ] Hai tổ nhận chỉ dẫn đúng phiên bản với tập mã không giao nhau; chưa biết thực nhận thì không giao lại tùy ý.
- [ ] Biên bản và bảng kho ghi đúng mã thực nhận, không dùng số dự kiến hoặc lượt quét để bù thiếu.
- [ ] Mỗi kiện chưa nhận có bên đang giữ, hồ sơ còn mở, người xử lý và hạn xác nhận bước tiếp theo.
- [ ] Bản tin trùng/muộn giữ được lịch sử mà không nhân số lượng, hạ phiên bản hoặc viết lại báo cáo đã chốt.
- [ ] POD, COD kế hoạch, thực thu và thực nộp được đối chiếu riêng; chưa thu không bị gọi thành thiếu nộp.

## 8. Ghi nhớ khi chốt phương án

Phương án lấy được nghiệm thu khi **tập hàng được phân bổ đúng, mọi giới hạn cứng đều đạt, lịch có đủ thao tác và các bên biết mình phải làm gì**. Việc thêm xe chỉ giải quyết một phần bài toán: nếu không giữ phiên bản chỉ dẫn, chứng cứ thực nhận và phần còn mở, hệ thống vẫn có thể lấy trùng hoặc bỏ quên hàng.

Sau hiện trường, hãy đối chiếu từ mã kiện lên số lượng, kg, m³ và công việc tiếp theo. Kế hoạch đã được duyệt cần được bảo toàn để giải thích quyết định tại thời điểm đó; kết quả thực tế được ghi theo bằng chứng mới. Không để việc tối ưu chuyến lấy làm nhầm kết quả giao cuối hoặc nghĩa vụ thu/nộp COD.

## Tài liệu tham khảo

- [Google Maps Platform — Load demands and limits](https://developers.google.com/maps/documentation/route-optimization/concepts/load-demands-limits): tra cứu khái niệm nhu cầu tải và giới hạn riêng theo từng chiều; bài dùng các ngưỡng giả định, không hướng dẫn gọi API.
- [Google Maps Platform — Time windows](https://developers.google.com/maps/documentation/route-optimization/concepts/time-windows): tham khảo ràng buộc thời gian sự kiện trên tuyến; cần xác định rõ ý nghĩa mốc bắt đầu hay hoàn tất trong hợp đồng nghiệp vụ của chính dịch vụ.
- [Google OR-Tools — Capacity Constraints](https://developers.google.com/optimization/routing/cvrp): tham khảo bài toán tuyến có giới hạn sức chứa và khả năng không tồn tại phương án đáp ứng; không dùng mục tiêu giảm quãng đường để bỏ ràng buộc cứng.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu phạm vi đối tượng sự kiện và thời điểm ghi nhận để thiết kế nhật ký bàn giao; quy tắc lấy tách, duyệt lịch và COD trong bài là quy tắc dịch vụ giả định riêng.
