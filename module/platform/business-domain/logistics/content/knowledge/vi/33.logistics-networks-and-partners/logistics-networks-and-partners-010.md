# Thực hành truy vết trách nhiệm trong hành trình có ba đơn vị vận chuyển

> **Trọng tâm bài học:** Truy vết trách nhiệm giữ hàng theo từng kiện qua ba đơn vị vận chuyển bằng biên bản thực nhận, nhật ký quét và bằng chứng giao hàng. **Nguyên tắc cốt lõi:** Chỉ chuyển nghĩa vụ khi đủ bằng chứng và điều kiện đã thỏa thuận; tách giao hàng, xử lý ngoại lệ và đối soát COD để không biến trạng thái tổng hợp thành kết luận vượt căn cứ.

## Mục tiêu học tập

- Dựng chuỗi bàn giao theo từng kiện, xác định đúng mốc hiệu lực và đầu mối phải giải trình khi thiếu kiện.
- Phân biệt đơn hàng, kiện hàng, vận đơn nội bộ và lần giao khi đối chiếu dữ liệu của ba đối tác.
- Kiểm chứng trạng thái giao một phần từ POD và tập mã kiện, thay vì nhận nguyên trạng thái toàn vận đơn.
- Tính chênh lệch giữa COD phải thu của phần đã giao, thực thu, bảng kê và tiền thực nộp mà không cộng trùng nghĩa vụ.
- Thiết kế quy tắc nghiệm thu cho gửi lại, bản tin muộn, mất kết nối và điều chỉnh có xung đột; giữ được dấu vết nền tảng đã biết gì tại từng thời điểm.


Một hành trình đi qua ba đơn vị vận chuyển không có nghĩa là cả ba cùng chịu trách nhiệm cho mọi sai lệch. Cần biết **đơn vị nào đã nhận kiện nào, bằng chứng nào làm phát sinh việc chuyển giao trách nhiệm và nghĩa vụ nào vẫn chưa hoàn tất**. Trạng thái trên màn hình, bản kê dự kiến và chứng từ bàn giao thực tế có thể nói ba điều khác nhau.

Bài thực hành này đặt người học vào vai BA phân tích một đơn hàng được vận chuyển qua ba đối tác. Kết quả cần tạo ra là chuỗi bàn giao theo từng kiện, hồ sơ ngoại lệ, đối soát COD và các quy tắc có thể nghiệm thu. Không cần thiết kế thuật toán định tuyến hoặc hệ thống định vị. Mọi mã, chứng từ, thời gian và thỏa thuận dưới đây đều là dữ liệu giả định phục vụ học tập, không phải quy định chung của ngành hay kết luận pháp lý.

## 1. Bối cảnh, đối tượng và quy ước của tình huống

### 1.1. Ba đơn vị, ba chặng nhưng một hành trình liên thông

- **VTA**: nhận hàng từ người gửi và đưa đến điểm trung chuyển đầu.
- **VTB**: nhận tại điểm trung chuyển đầu, vận chuyển đường trục và bàn giao tại điểm trung chuyển đích.
- **VTC**: nhận tại điểm đích, thực hiện giao cuối và thu COD đối với phần hàng đã giao.

Hàng hóa là hàng tiêu dùng thông thường, không nguy hiểm. Việc trao đổi thông tin hành trình chỉ thực hiện giữa các bên được ủy quyền. Bản phân tích không cần địa chỉ nhà, số điện thoại hay ảnh giấy tờ cá nhân của người nhận.

```mermaid
flowchart LR
    S["Người gửi"] -->|"BN-A-01: ba kiện"| A["VTA"]
    A -->|"BB-AB-01: ba kiện"| B["VTB"]
    B -->|"BB-BC-01: K-01 và K-02"| C["VTC"]
    C -->|"POD theo từng lần giao"| R["Người nhận"]
    B -->|"K-03 bị loại trừ"| E["Hồ sơ thiếu bàn giao"]
    E -->|"Yêu cầu chứng từ và kiểm kê"| T["VTB chủ trì truy tìm"]
    C -->|"Biên nhận và bảng kê"| M["Đối soát COD riêng"]
```

Sơ đồ thể hiện tuyến cùng các nhánh xử lý trong tình huống. Các mũi tên phải được kiểm chứng bằng chứng từ nêu trên; riêng tuyến dự kiến không chứng minh rằng tất cả kiện đã đi hết tuyến.

### 1.2. Đơn hàng, kiện hàng, vận đơn và lần giao

Đơn hàng `DH-330-01` gồm ba kiện niêm phong độc lập. Theo thỏa thuận giả định, người nhận được nhận từng kiện nguyên vẹn; không tách sản phẩm bên trong một kiện trong bài này.

| Kiện | COD phải thu nếu giao thành công kiện đó | Quan hệ với đơn hàng |
|---|---:|---|
| `K-01` | 500.000 đồng | Thuộc `DH-330-01` |
| `K-02` | 300.000 đồng | Thuộc `DH-330-01` |
| `K-03` | 200.000 đồng | Thuộc `DH-330-01` |
| **Tổng** | **1.000.000 đồng** | Ba kiện của cùng một đơn |

Mỗi kiện có mã liên thông không đổi qua các đối tác. Các vận đơn nội bộ chỉ là tham chiếu nghiệp vụ tại từng đơn vị:

| Tham chiếu | Phạm vi | Lưu ý khi phân tích |
|---|---|---|
| `VD-LT-330` | Hành trình liên thông của ba kiện | Không thay thế mã từng kiện |
| `A-701` | Vận đơn VTA cho `K-01`, `K-02`, `K-03` | Không phải một đơn hàng mới |
| `B-801` | Vận đơn VTB cho `K-01`, `K-02`, `K-03` | Được liên kết với `A-701` qua mã liên thông |
| `C-901` | Vận đơn VTC; kế hoạch nhận ba kiện, thực nhận hai | Có mặt trong kế hoạch không đồng nghĩa đã nhận giữ kiện |
| `LG-01` | Lần giao `K-01` lúc 14:00 | Chỉ phản ánh kết quả của `K-01` |
| `LG-02A` | Lần giao đầu của `K-02` lúc 14:05 | Không thành công |
| `LG-02B` | Lần giao lại `K-02` lúc 17:00 | Không ghi đè lịch sử `LG-02A` |

Không có lần giao nào của `K-03`. Từ một vận đơn có nhiều kiện có thể sinh nhiều lần giao. Vì vậy, một thông điệp “đã giao” gắn với `C-901` nhưng không chỉ ra kiện và bằng chứng tương ứng chưa đủ để hoàn thành toàn bộ đơn.

### 1.3. Các thỏa thuận giả định dùng để giải bài

Các bên đã thống nhất những quy tắc sau cho tình huống này:

1. Việc chuyển trách nhiệm giữ hàng giữa hai đơn vị vận chuyển có hiệu lực **theo từng kiện**, khi bên giao và bên nhận xác nhận trên cùng một biên bản bàn giao. Biên bản phải chỉ rõ danh sách thực nhận và danh sách loại trừ. Thời điểm hiệu lực là thời điểm hoàn tất xác nhận của cả hai bên.
2. Bản kê dự kiến, thao tác “đã xếp xe”, thông báo đã gửi dữ liệu và xác nhận máy chủ đã nhận thông điệp không tự tạo ra việc chuyển trách nhiệm giữ hàng.
3. Khi VTC giao cho người nhận, kiện chỉ được công nhận giao thành công khi có kết quả lần giao, bằng chứng giao hàng hợp lệ theo quy trình đã thỏa thuận và thông tin thu COD tương ứng. Bằng chứng phải xác định đúng kiện và lần giao, không chỉ ghi mã đơn.
4. Người nhận được nhận một phần đơn theo từng kiện. Tổng COD phải thu của một lần giao chỉ bằng tổng COD của các kiện được nhận trong lần đó. Không thu hộ phần kiện chưa giao.
5. Chỉ VTC được thu COD trong tình huống này. VTC phải nộp đủ số tiền đã thu, không có phí được phép cấn trừ. Mốc chốt đối soát được giả định là 09:00 ngày hôm sau.
6. “Đơn vị chịu trách nhiệm giữ hàng gần nhất được xác nhận” là đầu mối giải trình và phối hợp truy tìm, **không tự động là kết luận về người gây mất, hành vi sai phạm hay mức phải bồi thường**. Việc đó còn cần bằng chứng và điều khoản áp dụng.

Nếu vận hành thực tế áp dụng điều khoản khác, BA phải ghi rõ điều khoản trước khi thiết lập quy tắc. Không được âm thầm lấy quy tắc của bài này làm mặc định cho mọi đối tác.

## 2. Bộ dữ liệu thực hành

### 2.1. Chứng từ đang có

| Mã chứng từ | Nội dung đã được xác nhận |
|---|---|
| `BN-A-01` | Người gửi và VTA xác nhận VTA nhận đủ `K-01`, `K-02`, `K-03` lúc 08:10 |
| `BB-AB-01` | VTA và VTB cùng xác nhận đủ ba kiện; xác nhận cuối lúc 09:15 |
| `BK-BC-01` | Bản kê dự kiến VTB giao ba kiện cho VTC, phát hành lúc 12:10 |
| `BB-BC-01` | VTB và VTC cùng xác nhận VTC thực nhận `K-01`, `K-02`; loại trừ `K-03` vì không có mặt; hoàn tất xác nhận lúc 12:18 |
| `POD-01` | Người nhận xác nhận nhận `K-01` trong `LG-01`, lúc 14:00; biên nhận COD 500.000 đồng |
| `POD-02` | Người nhận xác nhận nhận `K-02` trong `LG-02B`, lúc 17:00; biên nhận COD 300.000 đồng |
| `COD-C-01` | Bảng kê VTC chốt cuối ngày: `K-01` 500.000 đồng, `K-02` 250.000 đồng, tổng 750.000 đồng; không có dòng `K-03` |
| `NH-01` | Chứng từ ngân hàng ghi nhận VTC chuyển 750.000 đồng lúc 08:00 ngày hôm sau |

Hai POD đã qua bước xác thực nghiệp vụ trong phạm vi bài tập. Không yêu cầu người học suy đoán tính xác thực từ ảnh chưa được cung cấp. `BB-BC-01` không có dòng xác nhận nhận đủ ba kiện; bản kê ba kiện là chứng từ khác.

### 2.2. Nhật ký sự kiện

Tất cả thời gian dưới đây cùng múi giờ. Ngày vận hành ký hiệu là **D**; chỉ chứng từ ngân hàng và mốc chốt đối soát thuộc **D+1**. `Xảy ra` là thời gian nghiệp vụ tại nguồn; `Hệ thống nhận` là thời gian nền tảng tiếp nhận thông điệp.

| Mã sự kiện nguồn | Xảy ra ngày D | Hệ thống nhận | Nguồn, đối tượng và nội dung |
|---|---|---|---|
| `A-001` | 08:10 | 08:11 | VTA nhận ba kiện theo `BN-A-01` |
| `A-002` | 09:05 | 09:05 | VTA đề nghị bàn giao ba kiện cho VTB |
| `B-001` | 09:12 | 09:12 | VTB quét nhận ba kiện, chờ hoàn tất biên bản |
| `AB-001` | 09:15 | 09:16 | Biên bản `BB-AB-01` hoàn tất xác nhận hai bên |
| `B-002` | 11:20 | 11:20 | VTB quét `K-03` tại khu khai thác điểm đích |
| `B-003` | 12:09 | 12:09 | VTB cập nhật “đã xếp xe” cho cả ba kiện |
| `B-004` | 12:10 | 12:10 | VTB gửi bản kê dự kiến `BK-BC-01` gồm ba kiện |
| `B-005` | 12:14 | 15:00 | VTB ghi ngoại lệ không tìm thấy `K-03` khi kiểm đếm; thiết bị mất kết nối nên gửi muộn |
| `BC-001` | 12:18 | 12:19 | `BB-BC-01` hoàn tất: VTC nhận hai kiện, loại trừ `K-03` |
| `BC-001` | 12:18 | 15:05 | Gửi lại nguyên thông điệp `BC-001`, cùng mã nguồn và cùng nội dung |
| `C-001` | 14:00 | 14:01 | `LG-01` giao `K-01`, kèm `POD-01`, thu 500.000 đồng |
| `C-002` | 14:05 | 14:06 | `LG-02A` giao `K-02` không thành công vì người nhận hẹn lại; thu 0 đồng |
| `C-003` | 14:07 | 14:07 | VTC gửi trạng thái vận đơn `C-901`: “đã giao toàn bộ”; không kèm POD bổ sung |
| `C-004` | 17:00 | 17:02 | `LG-02B` giao `K-02`, kèm `POD-02`, thu 300.000 đồng |
| `C-001` | 14:00 | 18:05 | Gửi lại nguyên thông điệp giao và thu COD của `LG-01`, cùng mã nguồn và cùng nội dung |
| `C-005` | 18:30 | 18:31 | VTC gửi bảng kê `COD-C-01` tổng 750.000 đồng |

`B-005` là ghi nhận ngoại lệ tại thời điểm kiểm đếm, không phải một lần quét thấy kiện. Các thời điểm nguồn được xem là đã kiểm tra đủ tin cậy cho bài tập. Trong thực tế, nếu đồng hồ nguồn chưa được kiểm chứng thì cần giữ mức độ bất định, không dùng nó một mình để phân xử các sự kiện xung đột.

### 2.3. Điểm cắt để đánh giá

Phân tích hai ảnh chụp nghiệp vụ:

- **14:10 ngày D**: mới có một kiện được giao thành công; ngoại lệ `B-005` chưa tới nền tảng, nhưng đã có biên bản loại trừ `K-03`.
- **09:00 ngày D+1**: đã nhận toàn bộ dữ liệu nêu trên và chứng từ `NH-01`; chưa có thông tin tìm lại hoặc giao `K-03`.

Phải phân biệt “điều đã xảy ra theo chứng cứ được bổ sung sau đó” với “điều nền tảng đã biết tại thời điểm đó”. Không viết lại lịch sử cảnh báo như thể lúc 14:10 hệ thống đã nhận thông điệp gửi đến lúc 15:00.

## 3. Phiếu phân tích tình huống mẫu

Bốn nhiệm vụ A–D dưới đây tạo thành một phiếu phân tích cho cùng tình huống mẫu, không phải bốn bộ dữ liệu độc lập. Có thể tự lập phiếu trước khi mở sản phẩm mẫu và phần đối chiếu; các bài thực hành độc lập nằm ở mục Bài thực hành phía sau.

### Nhiệm vụ A — Dựng chuỗi trách nhiệm theo từng kiện

Lập bảng với các cột:

```text
Kiện | Bên giao | Bên nhận | Thời điểm hiệu lực
     | Chứng từ | Đã chuyển trách nhiệm giữ hàng? | Khoảng trống cần xử lý
```

Không chỉ nối trạng thái “đã gửi → đã nhận”. Phải trả lời:

- Lúc 09:12, quét nhận của VTB đã đủ điều kiện chuyển trách nhiệm theo quy ước bài này chưa?
- Lúc 12:18, `K-03` chuyển cho VTC hay vẫn nằm trong phạm vi VTB phải giải trình?
- Ghi nhận “đã xếp xe” có làm mất giá trị dòng loại trừ trên biên bản không?
- VTC có phải giải trình số lượng hàng đang giữ dù không phải đầu mối truy tìm `K-03` không?

### Nhiệm vụ B — Tách trạng thái hàng hóa khỏi trạng thái xử lý hồ sơ

Tại hai điểm cắt, xác định:

1. Trạng thái giao hàng từng kiện, số lần giao và COD thực thu.
2. Trạng thái tổng hợp của đơn hàng.
3. Đơn vị giữ hàng hoặc đơn vị chịu trách nhiệm giải trình gần nhất theo chứng cứ.
4. Ngoại lệ đang mở, người xử lý chính và bằng chứng cần bổ sung.

Không gán một nhãn duy nhất như “lỗi VTB” thay cho tất cả các thông tin trên.

### Nhiệm vụ C — Đối soát COD theo ba lớp

Tính riêng:

- Tiền phải thu từ các kiện đã giao thành công.
- Tiền được chứng minh là đã thu và tiền VTC khai trong bảng kê.
- Tiền thực chuyển về và phần còn chênh tại mốc chốt.

Nêu vì sao 200.000 đồng của `K-03` không phải khoản người nhận đang nợ theo dữ liệu này. Nêu việc sửa bảng kê có tự làm phát sinh thêm một khoản đã nộp ngân hàng hay không.

### Nhiệm vụ D — Viết quy tắc và ca nghiệm thu

Đề xuất tối thiểu các quy tắc cho: bàn giao thiếu kiện, giao một phần, quét trùng, sự kiện gửi muộn, thông điệp sai phạm vi, lần giao lại và lệch COD. Với mỗi quy tắc, chỉ rõ dữ liệu đầu vào, kết quả được phép thay đổi, kết quả không được thay đổi và hồ sơ phải mở nếu có.

Sản phẩm cuối không phải báo cáo dài về ba công ty. Đó là một bộ bằng chứng có thể đi từ **kiện → sự kiện → biên bản/POD → kết luận nghiệp vụ**, và từ **lần giao → biên nhận tiền → bảng kê → tiền thực nộp**.

---

<details>
<summary>Mở sản phẩm mẫu hoàn chỉnh và đáp án đối chiếu nhiệm vụ A–D</summary>

## 4. Sản phẩm mẫu: chuỗi bàn giao và giới hạn kết luận

Đầu vào là toàn bộ chứng từ và sự kiện ở mục 1–2. Bộ sản phẩm đầu-cuối ở mục 4–8 gồm chuỗi trách nhiệm của ba kiện, hồ sơ ngoại lệ, hai ảnh chụp trạng thái, bảng đối soát COD, bảng nghiệm thu và kết luận bàn giao vận hành. Mục 4 trả lời nhiệm vụ A; mục 4–5 trả lời B; mục 5 trả lời C; mục 6–7 trả lời D. Đây là một bộ hồ sơ liên kết, không phải các kết luận độc lập chỉ dựa trên trạng thái vận đơn.

### 4.1. Dựng từ biên bản thực nhận, không từ tuyến dự kiến

| Kiện | Từ 08:10 đến trước 09:15 | Từ 09:15 đến trước 12:18 | Từ 12:18 đến khi giao | Kết quả cuối dữ liệu |
|---|---|---|---|---|
| `K-01` | VTA giữ theo `BN-A-01` | VTB giữ theo `BB-AB-01` | VTC giữ theo `BB-BC-01` | Giao cho người nhận lúc 14:00, có `POD-01` |
| `K-02` | VTA giữ theo `BN-A-01` | VTB giữ theo `BB-AB-01` | VTC giữ, kể cả sau lần giao không thành công | Giao cho người nhận lúc 17:00, có `POD-02` |
| `K-03` | VTA giữ theo `BN-A-01` | VTB giữ theo `BB-AB-01` | Chưa có chuyển giao hợp lệ sang VTC | VTB là đầu mối giải trình giữ hàng gần nhất; vị trí vật lý hiện tại chưa xác định |

Tại 09:12, có bằng chứng VTB đã quét ba kiện, nhưng quy tắc giả định yêu cầu hoàn tất xác nhận hai bên; mốc chuyển trách nhiệm trong bài là 09:15. Cần giữ cả sự kiện quét lẫn mốc biên bản, không xóa quét vì nó chưa làm phát sinh chuyển giao.

Đến 12:18, biên bản chỉ chuyển hai kiện. Chênh lệch là:

```text
Dự kiến giao:   {K-01, K-02, K-03}
Thực nhận:     {K-01, K-02}
Chưa bàn giao: {K-03}
Số lượng:      3 = 2 + 1
```

Đối soát phải so sánh **tập mã kiện**, không chỉ số đếm. Một biên bản đếm đủ ba nhưng có một mã lặp và thiếu một mã khác vẫn không chứng minh nhận đủ ba kiện dự kiến.

### 4.2. Kết luận đủ căn cứ và kết luận vượt căn cứ

**Đủ căn cứ:**

- VTA đã hoàn tất bàn giao ba kiện cho VTB theo thỏa thuận.
- VTC đã nhận hai kiện, không nhận `K-03` trên biên bản được cung cấp.
- VTB phải chủ trì làm rõ phần thiếu tại bàn giao `BB-BC-01` và cung cấp bằng chứng kiểm đếm, nhật ký khai thác có liên quan.
- VTC cần cung cấp nhật ký nhận và kiểm kê phạm vi liên quan để phối hợp đối chiếu, nhưng không vì vậy mà tự nhận trách nhiệm giữ `K-03`.

**Chưa đủ căn cứ:**

- Khẳng định `K-03` chắc chắn còn trong kho VTB.
- Kết luận một nhân viên cụ thể đã làm mất hoặc chiếm giữ kiện.
- Quyết định ngay mức bồi thường, hoặc coi mọi rủi ro của đơn đã chuyển hết sang VTC.
- Dùng bản kê kế hoạch ba kiện để bác bỏ biên bản hai bên chỉ nhận hai kiện.

Vị trí quét cuối cùng là một đầu mối điều tra. Nó không chứng minh kiện vẫn ở đó sau sự kiện quét. Tương tự, trách nhiệm truy tìm hiện tại không đồng nhất với trách nhiệm tài chính cuối cùng.

### 4.3. Hồ sơ ngoại lệ cần mở

Một hồ sơ `EX-330-K03` có thể ghi:

| Trường | Nội dung trong tình huống |
|---|---|
| Loại ngoại lệ | Thiếu một kiện tại bàn giao VTB → VTC |
| Phạm vi | `DH-330-01`, `K-03`, `B-801`, `C-901`, `BB-BC-01` |
| Đầu mối chính | Bộ phận điều hành VTB |
| Bên phối hợp | Điều hành VTC và bên quản lý hành trình liên thông |
| Cơ sở mở | Bản kê dự kiến có `K-03`, biên bản thực nhận loại trừ kiện |
| Bằng chứng đang có | Nhận đủ tại `BB-AB-01`; quét VTB lúc 11:20; loại trừ tại `BB-BC-01`; ngoại lệ nguồn lúc 12:14 được nhận lúc 15:00 |
| Yêu cầu bổ sung | Đối chiếu kiểm kê khu khai thác, lịch sử điều chỉnh bản kê và chứng từ di chuyển liên quan đến `K-03` trong phạm vi được phép |
| Điều kiện đóng | Có kết quả xác minh và cách xử lý được các bên có thẩm quyền chấp nhận; nếu tìm thấy, phải có chứng từ tiếp nhận/bàn giao tiếp theo |

Không đóng ngoại lệ chỉ vì đã tạo yêu cầu tra soát, vì bản tin muộn đã tới hoặc vì một bên đổi trạng thái thành “đang giao”. Nếu tìm thấy kiện, lưu diễn biến giải quyết; không xóa việc từng bàn giao thiếu.

## 5. Tự đối chiếu: giao một phần và đối soát COD

### 5.1. Ảnh chụp tại 14:10 ngày D

| Đối tượng | Kết luận được phép hiển thị |
|---|---|
| `K-01` | Đã giao, một lần giao, COD thực thu 500.000 đồng |
| `K-02` | Chưa giao thành công; một lần giao không thành công, VTC tiếp tục giữ; COD thực thu 0 đồng |
| `K-03` | Thiếu tại bàn giao, chưa được VTC nhận, chưa có lần giao; đầu mối giải trình VTB |
| `DH-330-01` | Đã giao một phần: 1/3 kiện; còn hai kiện chưa giao thành công |
| Thông điệp `C-003` | Xung đột với chi tiết kiện và bằng chứng; không được dùng để hoàn thành toàn bộ đơn |

Tại thời điểm này, nền tảng đã biết có chênh lệch bàn giao nhờ `BB-BC-01`, dù chưa nhận `B-005`. Có thể mở hồ sơ thiếu kiện mà không đợi bản tin ngoại lệ của VTB. Khi `B-005` đến, nó bổ sung lịch sử điều tra, không tạo ra một kiện thiếu thứ hai.

### 5.2. Ảnh chụp tại 09:00 ngày D+1

- `K-01`: đã giao, tổng một lần giao hợp lệ.
- `K-02`: đã giao, tổng hai lần giao; lần đầu vẫn giữ kết quả không thành công.
- `K-03`: chưa giao, còn ngoại lệ thiếu bàn giao; chưa có bằng chứng chuyển sang VTC.
- Đơn hàng: đã giao một phần, **2/3 kiện**; không phải hoàn tất, không phải toàn bộ thất bại.
- COD: đã thu 800.000 đồng, đã thực nộp 750.000 đồng; chênh 50.000 đồng chưa xử lý tại mốc chốt.

“2/3 kiện” là tỷ lệ số kiện, không phải tỷ lệ doanh thu hoặc COD. Giá trị COD của phần đã giao là 800.000/1.000.000 đồng, tương đương 80%; hai tỷ lệ trả lời hai câu hỏi khác nhau.

### 5.3. Bảng đối soát tiền

| Kiện | Phải thu của phần đã giao | Thực thu có bằng chứng | Bảng kê VTC | Chênh thực thu − bảng kê |
|---|---:|---:|---:|---:|
| `K-01` | 500.000 | 500.000 | 500.000 | 0 |
| `K-02` | 300.000 | 300.000 | 250.000 | 50.000 |
| `K-03` | 0 | 0 | Không có dòng | 0 |
| **Tổng (đồng)** | **800.000** | **800.000** | **750.000** | **50.000** |

Tổng tiền thực nộp theo ngân hàng: **750.000 đồng**. Trong bài này:

```text
Chênh thu so với bảng kê = 800.000 − 750.000 = 50.000 đồng
Chênh bảng kê với ngân hàng = 750.000 − 750.000 = 0 đồng
Chênh thực thu với ngân hàng = 800.000 − 750.000 = 50.000 đồng
COD của kiện chưa giao = 200.000 đồng, chưa phát sinh khoản phải thu người nhận
```

Hai phép đối soát đầu kiểm tra hai ranh giới khác nhau. Việc bảng kê khớp ngân hàng không chứng minh đã nộp đủ số thực thu. Cũng không cộng ba kết quả chênh lệch thành nhiều khoản nợ: đây là cùng một khoản 50.000 đồng được nhìn qua các lớp đối chiếu.

Chưa có dữ liệu phân bổ khoản chuyển ngân hàng cho từng kiện. Có thể chỉ ra dòng kê khai `K-02` sai 50.000 đồng, nhưng không tự bịa việc ngân hàng đã phân bổ tiền cụ thể cho kiện nào.

VTC là đầu mối giải trình chênh COD và thực hiện điều chỉnh/nộp bổ sung theo quy trình. Chưa đủ căn cứ để kết luận nguyên nhân là nhập sai, giữ tiền hay thất thoát. Nếu VTC sửa bảng kê thành 800.000 đồng, tiền thực nộp vẫn là 750.000 đồng cho đến khi có chứng từ nộp bổ sung hợp lệ. Không thu lại 50.000 đồng từ người nhận đã có bằng chứng thanh toán đủ.

### 5.4. Không dùng một trạng thái “xong” cho cả hàng lẫn tiền

Cần tách ít nhất các chiều sau:

| Chiều theo dõi | Ví dụ cuối dữ liệu |
|---|---|
| Giao hàng theo kiện | Hai kiện đã giao, một kiện chưa giao |
| Bàn giao giữa đối tác | VTB → VTC đã nhận hai, còn thiếu một |
| Ngoại lệ hàng hóa | `EX-330-K03` đang mở |
| COD thực thu | 800.000 đồng |
| COD đối soát và nộp | Chênh 50.000 đồng chưa xử lý |

Một kiện đã giao có thể còn vấn đề đối soát tiền. Một khoản COD đã nộp đủ cũng không chứng minh tất cả kiện của đơn đã giao. Vì thế, điều kiện đóng hành trình phải xác định rõ bao gồm các chiều nào.

## 6. Quy tắc xử lý sự kiện để không làm sai trách nhiệm

### 6.1. Tách sự kiện, chứng từ và trạng thái suy ra

Một mô hình dữ liệu tối thiểu cho truy vết có thể gồm:

```text
Sự kiện:
  đối tác nguồn, mã sự kiện nguồn, loại sự kiện
  mã đơn liên thông, mã kiện, vận đơn nguồn, mã lần giao nếu có
  thời gian xảy ra, thời gian nhận, điểm nghiệp vụ
  bên giao, bên nhận, mã biên bản/POD liên quan
  kết quả kiểm tra, tham chiếu sự kiện bị sửa nếu có

Biên bản bàn giao:
  mã biên bản, bên giao, bên nhận
  tập kiện dự kiến, tập kiện thực nhận, tập kiện loại trừ và lý do
  xác nhận từng bên, thời điểm hoàn tất, phiên bản

Thu và nộp COD:
  mã giao dịch thu, mã kiện, mã lần giao, số tiền, tiền tệ, chứng từ
  mã bảng kê và phiên bản, dòng phân bổ, chứng từ thực nộp
```

Đây là các thông tin nghiệp vụ cần có, không bắt buộc một cấu trúc cơ sở dữ liệu hay công nghệ tích hợp cụ thể. POD chỉ nên được lưu hoặc tham chiếu trong phạm vi được cấp quyền; bản phân tích và giao diện đối tác không cần tiết lộ dữ liệu cá nhân vượt mục đích đối chiếu.

Trạng thái hiển thị được suy ra từ sự kiện đã kiểm tra và chứng từ phù hợp. Không coi mọi trạng thái do một đối tác gửi đến là sự thật có quyền ghi đè các bên khác.

### 6.2. Chống xử lý trùng theo định danh nguồn

Khóa nhận diện lần gửi lại trong bài là `(đối tác nguồn, mã sự kiện nguồn)`. Với `BC-001` và `C-001` gửi lại nguyên nội dung:

- Có thể lưu vết các lần tiếp nhận để kiểm tra kết nối.
- Chỉ ghi nhận một tác động nghiệp vụ của sự kiện gốc.
- Không tăng số kiện nhận, số lần giao, số POD hoặc tổng COD.

Nếu cùng khóa nhưng nội dung khác, không âm thầm lấy bản cuối. Cần đánh dấu xung đột, giữ hai bản nhận và yêu cầu bản điều chỉnh có liên kết, người có quyền xác nhận và lý do. Ngược lại, hai lần giao thực sự của `K-02` phải có hai mã lần giao khác nhau, không gộp vì cùng một mã kiện.

Khóa sự kiện xử lý được việc gửi lại cùng định danh. Nếu một đối tác phát sinh mã sự kiện mới cho cùng một giao dịch thu tiền, cần kiểm tra thêm mã giao dịch thu và mã chứng từ để tránh thu nhận trùng về mặt nghiệp vụ. Không dùng quy tắc “mỗi kiện chỉ có một sự kiện trong ngày”, vì nó sẽ làm mất cả các lần thử giao hợp lệ.

### 6.3. Bản tin muộn không được làm trạng thái chạy lùi tùy tiện

Với `B-005`, cần giữ cả 12:14 và 15:00:

1. Bổ sung ngoại lệ vào vị trí phù hợp trên lịch sử nghiệp vụ.
2. Gắn với hồ sơ thiếu `K-03` đã có, không mở thêm bản sao cùng sự việc.
3. Không đổi hai kiện đã được VTC nhận thành “VTB đang giữ”.
4. Không phủ nhận `POD-01` chỉ vì thời gian nền tảng nhận `B-005` muộn hơn thời gian nhận POD.
5. Giữ dấu vết rằng nền tảng chỉ biết nội dung ngoại lệ nguồn từ 15:00.

Không giải bài toán này bằng “bản tin đến cuối thắng”, cũng không chỉ sắp xếp toàn bộ theo đồng hồ thiết bị rồi chấp nhận mọi chuyển trạng thái. Phải kiểm tra đúng kiện, quyền của nguồn, chứng từ, điều kiện chuyển trạng thái và quan hệ với sự kiện trước đó. Nếu bản tin muộn thật sự mâu thuẫn với một bàn giao đã xác nhận, chuyển sang xử lý xung đột có kiểm soát, không tự xóa một bên.

### 6.4. Mất kết nối là tình trạng dữ liệu, không phải bằng chứng giao hàng

Sự kiện lưu trên thiết bị khi mất kết nối cần giữ định danh ổn định khi gửi lại. Trước khi được đồng bộ và kiểm tra, nền tảng có thể thể hiện “chờ đồng bộ/xác minh” thay vì suy đoán giao thành công hoặc bàn giao đủ.

Khi kết nối trở lại, cần đối soát các sự kiện còn thiếu và các chứng từ đã được chấp nhận. Xác nhận kỹ thuật “đã nhận thông điệp” chỉ cho biết dữ liệu đã đến, không thay thế xác nhận nghiệp vụ trên biên bản. Trong ca này, lỗi kết nối giải thích việc `B-005` đến muộn; nó không giải thích nguyên nhân mất dấu kiện và cũng không tự miễn trách nhiệm giải trình.

## 7. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây gắn với quy ước giả định của bài. BA cần chuyển chúng thành bộ kiểm thử với dữ liệu và quyền truy cập thích hợp trước khi áp dụng ở một mạng lưới thực tế.

| Ca | Khi có dữ liệu đầu vào | Kết quả phải đạt | Điều không được xảy ra |
|---|---|---|---|
| Bàn giao thiếu | Kế hoạch ba kiện, biên bản hai bên nhận hai và loại trừ một | Chuyển trách nhiệm đúng hai kiện; mở/ghép ngoại lệ cho `K-03`; số dự kiến và thực nhận hiển thị riêng | Chuyển cả ba sang VTC vì vận đơn kế hoạch có ba kiện |
| Quét trước biên bản | Có quét VTB lúc 09:12, biên bản hoàn tất 09:15 | Giữ cả hai dấu mốc; hiệu lực chuyển trách nhiệm là 09:15 theo quy ước | Dùng thời gian quét để thay điều kiện xác nhận hai bên |
| Giao một phần | Có `POD-01`, chưa có `POD-02`, nhận `C-003` | `K-01` đã giao; đơn mới giao 1/3; đánh dấu xung đột bản tin toàn bộ | Hoàn tất đơn hoặc thu COD 1.000.000 đồng |
| Lần giao lại | Nhận `LG-02A` thất bại và `LG-02B` thành công | Giữ hai lần giao; `K-02` đã giao theo lần thứ hai; tổng COD kiện là 300.000 đồng | Xóa lần thất bại hoặc coi đó là một kiện mới |
| Gửi lại biên bản | Nhận `BC-001` lần hai, cùng nội dung | Lịch sử tiếp nhận có lần gửi lại; chuyển giao vẫn chỉ hai kiện một lần | Nhân đôi số kiện hoặc phát sinh bàn giao mới |
| Gửi lại thu COD | Nhận lại `C-001` lúc 18:05 | COD thực thu vẫn 800.000 đồng sau `C-004`; số lần giao `K-01` vẫn một | Cộng thêm 500.000 đồng hay tạo lần giao thứ hai |
| Cùng mã, khác nội dung | Bản gửi lại dùng khóa cũ nhưng sửa số tiền | Giữ bản nhận, đánh dấu xung đột và yêu cầu điều chỉnh có kiểm soát | Âm thầm thay chứng từ và mất lịch sử |
| Ngoại lệ gửi muộn | `B-005` xảy ra 12:14, nhận 15:00 | Gắn lịch sử đúng thời gian; bổ sung hồ sơ `K-03`; giữ nguyên kết quả giao `K-01` | Dùng bản tin đến sau để kéo lùi trạng thái của toàn vận đơn |
| Mất kết nối khi gửi chứng từ | Có thông báo chờ gửi, chưa có chứng từ đồng bộ đã kiểm tra | Hiển thị phần chưa xác minh; khi gửi lại giữ định danh và đối soát một lần | Đồng nhất trạng thái truyền dữ liệu với chuyển trách nhiệm giữ hàng |
| Lệch COD | POD tổng 800.000, bảng kê 750.000, ngân hàng 750.000 | Chỉ ra chênh 50.000 tại `K-02` giữa thực thu và kê khai; mở hồ sơ COD do VTC giải trình | Tuyên bố đủ tiền vì bảng kê khớp ngân hàng hoặc đòi người nhận trả thêm |
| Chưa giao `K-03` | Không POD, không thu tiền cho kiện này | COD phải thu phần đã giao không bao gồm 200.000 đồng của `K-03` | Ghi 200.000 đồng thành thiếu thu hoặc cộng vào chênh nộp của VTC |
| Sửa bảng kê | Có bản điều chỉnh bảng kê lên 800.000, chưa có tiền nộp thêm | Lưu phiên bản cũ/mới; chênh thực nộp vẫn 50.000 đồng | Tự tăng tiền ngân hàng hoặc đóng hồ sơ ngay khi sửa số |

Có thể bổ sung kiểm tra quyền: VTC không được sửa xác nhận nhận hàng của VTB ở `BB-AB-01`; VTB không được tự tạo POD thay VTC. Mọi điều chỉnh cần có nguồn, lý do và dấu vết phê duyệt phù hợp, không sửa đè để làm báo cáo trông khớp.

## 8. Mẫu kết luận bàn giao cho vận hành

Một kết luận ngắn nhưng đủ hành động ở mốc 09:00 ngày D+1 có thể viết như sau:

> Đơn `DH-330-01` đã giao 2/3 kiện, có POD hợp lệ cho `K-01` và `K-02`. `K-03` được VTB nhận đủ tại `BB-AB-01` nhưng bị loại trừ khỏi thực nhận của VTC tại `BB-BC-01`. VTB là đầu mối giải trình thiếu bàn giao; vị trí hiện tại và nguyên nhân chưa được xác định. Hồ sơ `EX-330-K03` tiếp tục mở. COD thực thu của hai kiện đã giao là 800.000 đồng; bảng kê và tiền ngân hàng cùng 750.000 đồng, còn chênh 50.000 đồng cần VTC giải trình và xử lý. Không phát sinh khoản phải thu 200.000 đồng từ người nhận cho `K-03` trong dữ liệu hiện có.

Kèm kết luận là bảng mã kiện và tham chiếu chứng từ, không phải toàn bộ dữ liệu cá nhân trong POD. Vận hành cần hai luồng xử lý riêng: **truy tìm kiện với VTB** và **làm rõ chênh COD với VTC**. Hai luồng có thể đóng ở những thời điểm khác nhau; không chờ đóng toàn bộ đơn mới nhận diện nghĩa vụ còn tồn.

Điểm cốt lõi của bài thực hành là không hỏi chung “đơn đang ở bên nào”. Hãy hỏi: **kiện nào, tại mốc nào, theo chứng từ nào, nghĩa vụ nào đã chuyển và nghĩa vụ nào còn mở?** Khi trả lời được các câu hỏi đó bằng dữ liệu liên kết, BA mới có cơ sở xây quy tắc chuyển trạng thái và tiêu chí nghiệm thu cho một hành trình nhiều đối tác.


### 8.1. Vì sao bộ sản phẩm được thiết kế như vậy?

1. **Lấy tập mã kiện làm đơn vị quyết định:** Bảng bàn giao giữ cả dự kiến, thực nhận và loại trừ. Thiết kế này chặn việc bản kê ba kiện hoặc một mã quét lặp làm chuyển trách nhiệm cho kiện chưa nhận; biên bản hai bên vẫn cần được kiểm tra thẩm quyền và phiên bản.
2. **Giữ hai trục thời gian:** Lưu thời điểm xảy ra và thời điểm nền tảng nhận để vừa tái dựng hành trình vừa chứng minh cảnh báo nào có thể phát ra tại điểm cắt. Nhánh mất kết nối của `B-005` bổ sung hồ sơ đã mở chứ không tạo thêm một vụ thiếu kiện hay kéo lùi hai kiện đã giao.
3. **Tách hàng hóa khỏi nghĩa vụ tiền:** POD liên kết kiện và lần giao; biên nhận liên kết giao dịch thu; bảng kê và ngân hàng kiểm tra hai ranh giới tiền khác nhau. Nhờ vậy, sai số 50.000 đồng không bị đòi lại từ người nhận và sửa bảng kê không bị hiểu là đã nộp thêm tiền.
4. **Tách đầu mối giải trình khỏi kết luận bồi thường:** Hồ sơ chỉ định VTB truy tìm `K-03` và VTC xử lý chênh COD, nhưng không tự quy lỗi cho cá nhân. Điều kiện đóng từng hồ sơ đòi hỏi kết quả và chứng từ được chấp nhận, không chỉ một thao tác đổi trạng thái.

Nhánh biên quan trọng là `C-003` báo hoàn tất toàn bộ khi mới một kiện có POD: giữ bản tin nguồn để tra soát, không dùng nó ghi đè chi tiết kiện. Đến cuối dữ liệu, kết quả vẫn là giao 2/3 kiện, một ngoại lệ hàng hóa và một ngoại lệ COD còn mở.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy kế hoạch `BK-BC-01` làm chứng cứ VTC đã nhận ba kiện | Nhầm ý định với thực nhận, làm mất đầu mối truy tìm `K-03` | Sai: chuyển cả ba kiện theo bản kê → Đúng: đối chiếu tập mã thực nhận trên `BB-BC-01`, chỉ chuyển `K-01`, `K-02` và mở ngoại lệ phần loại trừ |
| Cho sự kiện đến cuối ghi đè trạng thái của toàn vận đơn | Bỏ qua phạm vi và thời điểm nghiệp vụ, khiến ngoại lệ muộn kéo lùi cả kiện đã giao | Kiểm tra đúng kiện, chứng từ và quyền nguồn; ghép `B-005` vào hồ sơ `K-03`, giữ POD của `K-01` và `K-02` |
| Cộng lại COD hoặc số lần giao khi nhận bản tin gửi lại | Dùng số lần nhận thông điệp thay số giao dịch nghiệp vụ, làm phình tiền và năng suất giả | Dùng khóa nguồn và mã giao dịch/chứng từ; bản gửi lại `C-001` chỉ thêm dấu vết tiếp nhận, không thêm 500.000 đồng |
| Hoàn tất cả đơn vì `C-901` mang nhãn “đã giao toàn bộ” | Nhầm vận đơn nhiều kiện với kết quả từng kiện, có thể đóng sớm hồ sơ hàng thiếu | Tổng hợp từ tập kiện có POD hợp lệ; ở 14:10 chỉ 1/3 kiện, cuối dữ liệu 2/3 kiện; giữ bản tin sai phạm vi ở hàng xung đột |
| Kết luận đủ tiền vì bảng kê bằng tiền ngân hàng | Chỉ đối soát hai lớp sau, bỏ sót số thực thu được chứng minh | Đối chiếu thêm POD/biên nhận: 800.000 − 750.000 = 50.000 đồng; giao VTC giải trình thay vì yêu cầu người nhận trả lại |
| Xóa lần giao thất bại sau khi giao lại thành công | Gộp theo kiện mà không giữ mã lần giao, làm sai lịch sử vận hành và số lần phục vụ | Giữ `LG-02A` và `LG-02B` riêng; trạng thái hiện tại đã giao nhưng tổng số lần giao vẫn là hai |
| Gán người làm mất hoặc tự quyết mức bồi thường từ vị trí quét cuối | Nhầm dấu vết cuối với vị trí hiện tại và trách nhiệm pháp lý, dẫn tới cáo buộc vượt chứng cứ | Ghi “VTB là đầu mối giải trình gần nhất”; yêu cầu bằng chứng trong phạm vi được phép và chuyển quyết định trách nhiệm tài chính cho quy trình có thẩm quyền |

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống giả định độc lập**, không cộng dữ liệu với `DH-330-01` hoặc với nhau. Tất cả là hàng thông thường, chỉ dùng chứng từ được các bên có quyền chia sẻ; mã kiện không phải mã SSCC chuẩn hóa. Trừ khi đề nêu khác, trách nhiệm giữ hàng chuyển khi hai bên xác nhận thực nhận theo từng kiện, đồng hồ nguồn đã được kiểm tra và POD hợp lệ mới được ghi nhận giao thành công. Tiền đều tính bằng đồng; không có phí cấn trừ.

### Bài 1 — Xác định ranh giới bàn giao

Đơn `TH-11` có hai kiện `P-11`, `P-12`, đi qua ba đối tác X → Y → Z. X nhận cả hai lúc 08:00. Y quét cả hai lúc 08:52; biên bản X/Y xác nhận đủ hai, hoàn tất lúc 09:00. Bản kê Y/Z dự kiến cả hai; biên bản Y/Z hoàn tất lúc 11:00 chỉ nhận `P-11`, loại trừ `P-12` do không có mặt. Z chưa có lần giao nào. Tất cả các chứng từ đã có trên nền tảng trước 11:05.

**Đầu ra:** Lập bảng bên giữ hàng/đầu mối giải trình của từng kiện tại 08:55, 09:05 và 11:05; nêu căn cứ. Ghi một hồ sơ ngoại lệ ngắn gồm phạm vi, đầu mối chính, bằng chứng cần bổ sung và điều kiện đóng. Không suy đoán nơi vật lý hiện tại của kiện thiếu.

### Bài 2 — Xử lý gửi lại và mất kết nối

Đơn `TH-22` có `P-21`, `P-22`, qua U → V → W. Biên bản U/V xác nhận cả hai từ 09:00. Biên bản V/W hoàn tất 11:15 chỉ nhận `P-21`, loại trừ `P-22`; nền tảng nhận lúc 11:16. W giao `P-21` trong lần giao `L-21` lúc 12:00, kèm POD và biên nhận 40.000 đồng; sự kiện `(W, R-21)` tới lúc 12:01 và gửi lại nguyên nội dung lúc 13:00. W còn gửi nhãn “đã giao toàn đơn” lúc 12:05, không có POD khác. Sự kiện V ghi không tìm thấy `P-22` lúc 11:10 tới lúc 13:05 do mất kết nối. `P-22` chưa có lần giao và chưa thu tiền.

**Đầu ra:** Viết ảnh chụp trạng thái tại 12:10 và 13:10, tổng số lần giao, tổng COD thực thu, số hồ sơ thiếu kiện cần có. Chỉ ra dữ liệu được biết thêm sau 13:05 và hai điều tuyệt đối không được thay đổi vì bản gửi lại hoặc bản tin muộn.

### Bài 3 — Đối soát COD không cộng trùng chênh lệch

Đơn `TH-33` qua M → N → Q có ba kiện với COD theo kiện: `P-31` 120.000, `P-32` 180.000, `P-33` 200.000. Biên bản M/N nhận đủ ba; biên bản N/Q chỉ nhận hai kiện đầu, loại trừ `P-33`. Q đã giao hai kiện đầu, mỗi kiện một lần giao thành công, POD và biên nhận hợp lệ thể hiện thu đủ 120.000 và 180.000. Q kê lần lượt 120.000 và 170.000; chứng từ ngân hàng cho khoản nộp chung là 290.000. Đến mốc chốt chưa có khoản nộp khác, không có POD hay thu tiền cho `P-33`. Không có dữ liệu phân bổ ngân hàng theo từng kiện.

**Đầu ra:** Lập bảng phải thu phần đã giao, thực thu, bảng kê; tính ba chênh lệch thực thu/bảng kê, bảng kê/ngân hàng, thực thu/ngân hàng. Viết kết luận hàng hóa và tiền còn mở, người xử lý chính của mỗi luồng; giải thích có được thu thêm của người nhận hay tự phân bổ tiền ngân hàng vào từng kiện không.

### Bài 4 — Thiết kế luồng xác minh khi dữ liệu xung đột

Đơn `TH-44` qua D1 → D2 → D3 có ba kiện `P-41`, `P-42`, `P-43`, đều COD bằng 0. Biên bản D1/D2 hợp lệ đã nhận đủ ba. Đầu vào tiếp theo:

| Dữ kiện | Nội dung |
|---|---|
| `H-44`, hoàn tất và nhận lúc 15:00 | D2/D3 cùng xác nhận nhận `P-41`, `P-42`; loại trừ `P-43` |
| Gửi lại lúc 15:10 | Cùng khóa nguồn và mã `H-44`, đổi thành nhận cả ba nhưng không có xác nhận hai bên cho bản sửa |
| `DEL-42`, nền tảng nhận lúc 15:30 | D3 gửi kết quả giao `P-42`, mã lần giao `L-42`, kèm POD ghi giờ nguồn 14:50; thiết bị vừa hết mất kết nối, đồng hồ nguồn chưa được xác minh |
| Giới hạn tại 15:35 | Chưa có kết quả xác minh POD/đồng hồ, chưa có bản điều chỉnh biên bản hợp lệ hay chứng từ mới cho `P-43` |

Quy tắc riêng: bản sửa chưa đủ xác nhận không được thay bản có hiệu lực; POD có mâu thuẫn thời gian chưa được kiểm chứng phải chờ xác minh, không tự công nhận hoặc tự xóa. Không có dữ liệu để kết luận gian lận hay nguyên nhân mất hàng.

**Đầu ra:** Thiết kế bảng quyết định ít nhất bốn dòng gồm đầu vào, dữ liệu được ghi nhận, trạng thái không được thay đổi, đầu mối xác minh. Viết ba ca Given–When–Then cho gửi lại khác nội dung, POD có giờ bất định và xác nhận bổ sung hợp lệ. Nêu điều kiện đóng riêng ngoại lệ `P-43` và hồ sơ xác minh `P-42`, không yêu cầu truy cập vị trí cá nhân hoặc toàn bộ tài khoản của đối tác.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

### Bài 1

| Điểm cắt | `P-11` | `P-12` | Căn cứ |
|---|---|---|---|
| 08:55 | X | X | Y mới quét, biên bản X/Y chưa hoàn tất; chưa đủ điều kiện chuyển theo thỏa thuận |
| 09:05 | Y | Y | Biên bản hai bên có hiệu lực từ 09:00 cho cả hai kiện |
| 11:05 | Z | Y là đầu mối giải trình gần nhất | Biên bản Y/Z từ 11:00 chỉ nhận `P-11`, loại trừ `P-12` |

Mở một hồ sơ thiếu bàn giao cho `TH-11/P-12`, Y chủ trì, Z phối hợp cung cấp phần kiểm nhận. Cần đối chiếu biên bản X/Y, Y/Z, kiểm kê và lịch sử di chuyển của `P-12` được phép tiếp cận. Chỉ đóng khi có kết quả xác minh và cách xử lý được chấp nhận; nếu tìm thấy thì thêm chứng từ nhận/bàn giao kế tiếp. Không ghi “chắc chắn còn ở kho Y” vì việc Y phải giải trình không chứng minh vị trí hiện tại.

### Bài 2

| Điểm cắt | Kết quả được công nhận | Tiền và lịch sử |
|---|---|---|
| 12:10 | `P-21` đã giao; `P-22` chưa được W nhận, chưa giao; đơn giao 1/2 kiện | Một lần giao `L-21`, COD thực thu 40.000; một hồ sơ thiếu `P-22` dựa trên biên bản loại trừ |
| 13:10 | Không đổi kết quả từng kiện và tỷ lệ giao | Vẫn một lần giao, 40.000 đồng; vẫn một hồ sơ thiếu, thêm dấu vết nhận lại và ngoại lệ nguồn |

Đến 13:05 nền tảng mới biết V đã ghi không tìm thấy `P-22` lúc 11:10. Phải lưu cả hai mốc và gắn vào hồ sơ thiếu đã mở; không giả lập việc hệ thống đã nhận ngoại lệ lúc 12:10. Không cộng lại 40.000 đồng hoặc tạo lần giao mới từ `(W, R-21)`; không kéo `P-21` đã giao về V do bản tin muộn. Nhãn toàn đơn không đủ POD nên chỉ là xung đột cần W làm rõ, không phải bằng chứng giao `P-22`.

### Bài 3

| Kiện | Phải thu phần đã giao | Thực thu có chứng cứ | Bảng kê |
|---|---:|---:|---:|
| `P-31` | 120.000 | 120.000 | 120.000 |
| `P-32` | 180.000 | 180.000 | 170.000 |
| `P-33` | 0 | 0 | Không có dòng |
| Tổng | 300.000 | 300.000 | 290.000 |

Ba chênh lệch lần lượt là **10.000, 0, 10.000 đồng**. Đây là một khoản còn thiếu nộp 10.000 đồng so với thực thu, không phải 20.000 đồng do cộng hai cách nhìn. Dòng kê `P-32` thấp hơn chứng cứ thu 10.000 đồng; Q giải trình và xử lý tiền. Sửa bảng kê lên 300.000 vẫn chưa tăng khoản nộp ngân hàng 290.000.

Đơn mới giao 2/3 kiện; N chủ trì hồ sơ `P-33` thiếu tại bàn giao sang Q. Không thu thêm từ người nhận vì hai kiện đã nhận có bằng chứng trả đủ, còn 200.000 của kiện chưa giao chưa phát sinh khoản phải thu. Không suy ra ngân hàng đã thanh toán cụ thể cho `P-31` hay `P-32` khi không có phân bổ; giữ khoản nộp chung và yêu cầu dữ liệu phân bổ nếu quy trình cần.

### Bài 4

| Điều kiện đầu vào | Ghi nhận và xử lý | Không được thay đổi tự động | Đầu mối |
|---|---|---|---|
| Biên bản `H-44` gốc đủ xác nhận | D3 nhận giữ `P-41`, `P-42` từ 15:00; mở thiếu `P-43` | Không đưa `P-43` vào thực nhận của D3 | D2 chủ trì thiếu kiện, D3 phối hợp kiểm nhận |
| Cùng khóa `H-44` nhưng nội dung khác, chưa đủ xác nhận | Lưu bản nhận xung đột, yêu cầu điều chỉnh có tham chiếu và lý do | Không ghi đè bản gốc hoặc đóng thiếu `P-43` | D2 và D3 xác minh biên bản theo thẩm quyền |
| `DEL-42` có giờ 14:50 chưa kiểm chứng | Lưu lần nhận, POD và thời gian; trạng thái kết quả giao chờ xác minh | Không công nhận đã giao chỉ vì đến muộn, không xóa POD hoặc lùi hiệu lực biên bản | D3 cung cấp xác minh POD và đồng hồ; điều hành liên thông đối chiếu chuỗi |
| Có bản điều chỉnh mới được hai bên xác nhận, nêu kiện và mốc hiệu lực đã kiểm chứng | Lưu phiên bản và tính lại đúng phần được điều chỉnh | Không coi bản cũ chưa từng tồn tại, không tự hoàn tất toàn bộ đơn | Hai bên bàn giao và người duyệt nghiệp vụ |

Ba ca nghiệm thu:

1. **Given** bản `H-44` gốc có hiệu lực cho hai kiện, **When** nhận cùng khóa nhưng thêm `P-43` mà thiếu xác nhận mới, **Then** lưu xung đột, giữ thực nhận hai kiện và hồ sơ thiếu `P-43` còn mở. Cách này ngăn một lần gửi lại âm thầm mở rộng nghĩa vụ.
2. **Given** `P-42` thuộc phần D3 nhận từ 15:00 và đồng hồ thiết bị chưa kiểm chứng, **When** nhận POD ghi 14:50, **Then** giữ bằng chứng cùng hai mốc thời gian, kết quả giao chờ xác minh, không tự đánh dấu gian lận hay hoàn tất. Giờ nguồn bất định chưa đủ để chọn bản đúng.
3. **Given** hồ sơ `P-42` đang xác minh, **When** người có thẩm quyền xác nhận POD hợp lệ và chứng cứ hiệu chỉnh thời gian cho thấy giao lúc 15:20 sau bàn giao, có bản giải trình liên kết nguồn cũ, **Then** cập nhật kết quả đã giao cho `P-42`, giữ giờ nguồn ban đầu và dấu vết điều chỉnh; không đóng ngoại lệ `P-43`. Đây là nhánh kiểm thử giả định có bằng chứng mới, không phải dữ kiện đã có tại 15:35.

Đóng hồ sơ xác minh `P-42` khi có kết luận được duyệt về POD/thời gian và trạng thái tương ứng, kể cả kết quả xác minh là không chấp nhận giao. Đóng ngoại lệ `P-43` chỉ khi có kết quả truy tìm/xử lý được chấp thuận và chứng từ tiếp theo nếu có chuyển giao; một bản gửi lại chưa đủ xác nhận không đáp ứng điều kiện đó. Chỉ yêu cầu dữ liệu liên quan các kiện, mốc và chứng từ này trong quyền đã cấp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn có trong kế hoạch của đối tác cuối không chứng minh đối tác đó đã nhận mọi kiện?
2. Sự khác nhau giữa “đầu mối giải trình gần nhất” và “bên phải bồi thường cuối cùng” là gì?
3. Khi nào một kiện có thể đã giao nhưng hồ sơ COD của nó vẫn chưa được đóng?
4. Vì sao cần giữ cả thời gian xảy ra và thời gian nền tảng nhận nếu đồng hồ nguồn đã tin cậy?
5. Hai thông điệp khác mã sự kiện có chắc là hai lần thu COD khác nhau không? Cần đối chiếu thêm gì?
6. Vì sao không được gộp hai lần giao thật sự của cùng một kiện thành một để chống trùng?
7. Nếu ba mã quét có một mã lặp và thiếu một mã dự kiến, kiểm tra số lượng bằng ba còn thiếu điều gì?

<details>
<summary>Đáp án gợi ý câu hỏi 1–7</summary>

1. Kế hoạch thể hiện dự kiến xử lý, còn chuyển trách nhiệm cần tập thực nhận và xác nhận có hiệu lực theo thỏa thuận. Đối tác có thể nhận thiếu nên phải đối chiếu từng mã kiện và phần loại trừ.
2. Đầu mối gần nhất phải giải trình, phối hợp truy tìm theo chuỗi bằng chứng hiện có. Trách nhiệm bồi thường cuối cùng còn cần nguyên nhân, điều khoản và quyết định có thẩm quyền; không thể suy thẳng từ một lần quét cuối.
3. Khi POD đã được chấp nhận nhưng khoản thực thu, bảng kê hoặc tiền nộp chưa khớp hay chưa đủ chứng từ. Giao hàng và hoàn tất nghĩa vụ tiền là hai chiều độc lập, không dùng một nhãn “xong” thay cả hai.
4. Thời gian xảy ra giúp dựng lịch sử nghiệp vụ; thời gian nhận cho biết lúc nào nền tảng có thể kiểm tra, cảnh báo và ra quyết định. Bản tin đúng giờ nguồn vẫn có thể tới muộn, nên không được viết lại lịch sử nhận biết.
5. Không chắc: đối tác có thể cấp mã mới khi gửi lại cùng giao dịch. Cần đối chiếu mã giao dịch thu, biên nhận, kiện, lần giao và chứng từ điều chỉnh; không tự cộng tiền chỉ vì hai mã sự kiện khác nhau.
6. Mỗi lần giao có kết quả và dấu vết riêng, chẳng hạn thất bại rồi giao lại thành công. Chống trùng phải nhận diện cùng lần/giao dịch được gửi lại, không xóa lịch sử phục vụ hợp lệ theo mã kiện.
7. Thiếu kiểm tra tập định danh và tính duy nhất. Số lượt quét bằng ba không chứng minh tập thực nhận trùng tập ba kiện dự kiến; phải chỉ ra mã nào thiếu, mã nào lặp trước khi xác nhận đủ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện liên kết được với đúng đơn liên thông và các vận đơn của ba đối tác; không biến vận đơn mới thành đơn mới.
- [ ] Mỗi chuyển giao chỉ ra bên giao, bên nhận, danh sách thực nhận/loại trừ, xác nhận và mốc hiệu lực theo thỏa thuận.
- [ ] So sánh tập mã kiện dự kiến và thực nhận, phát hiện cả mã lặp lẫn mã thiếu thay vì chỉ so số lượng.
- [ ] Ảnh chụp trạng thái tại một mốc chỉ dùng dữ liệu nền tảng đã nhận tại mốc đó; dữ liệu tới muộn có dấu vết bổ sung.
- [ ] Trạng thái toàn đơn được tổng hợp từ kết quả từng kiện; bản tin toàn vận đơn không thể hoàn tất kiện chưa có POD phù hợp.
- [ ] Mã lần giao phân biệt lần thất bại và lần giao lại; bản gửi lại cùng giao dịch không tăng số lần giao hoặc số tiền.
- [ ] Sự kiện cùng khóa khác nội dung chuyển sang xung đột có kiểm soát; bản điều chỉnh lưu nguồn, lý do và thẩm quyền.
- [ ] Thiết bị mất kết nối giữ định danh ổn định và cả hai mốc thời gian; phần chưa xác minh không bị coi là giao thành công.
- [ ] COD phải thu chỉ tính phần đã giao theo thỏa thuận; thực thu, bảng kê và thực nộp được kiểm tra riêng, không cộng trùng chênh lệch.
- [ ] Hồ sơ thiếu hàng và hồ sơ lệch COD có đầu mối, bằng chứng cần bổ sung và điều kiện đóng riêng; sửa bảng kê không làm tăng tiền ngân hàng.
- [ ] Kết luận phân biệt trách nhiệm giải trình, vị trí chưa rõ và trách nhiệm tài chính; không quy lỗi cá nhân khi chưa đủ chứng cứ.
- [ ] Đối tác chỉ xem/sửa dữ liệu đúng thẩm quyền; bản bàn giao cho vận hành dùng mã và tham chiếu cần thiết, không sao chép dữ liệu riêng tư không liên quan.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu cấu trúc định danh và trao đổi dữ liệu truy vết; không nguồn nào tự thay thế thỏa thuận bàn giao hoặc quy tắc COD giả định của bài.

1. [GS1 — EPCIS](https://gs1.gov.vn/vi/standards/share/epcis). Tra cứu chuẩn chia sẻ sự kiện phục vụ khả năng quan sát và truy vết giữa các bên; dùng để tham khảo cách liên kết sự kiện với đối tượng và ngữ cảnh, không coi sự kiện tự động là biên bản chuyển trách nhiệm.
2. [GS1 — Identification Keys in Transport & Logistics Guideline](https://www.gs1.org/docs/tl/T_L_Keys_Implementation_Guideline.pdf). Tra cứu cách phân biệt các đối tượng định danh trong vận tải và logistics, đặc biệt đơn vị logistics và các tham chiếu liên quan; dùng để rà bảng ánh xạ kiện/vận đơn, không suy rằng mã giả định của bài là mã chuẩn GS1.
3. [UNECE UN/CEFACT — Main standards](https://unece.org/trade/uncefact/mainstandards). Tra cứu mục Multi-Modal Transport Reference Data Model để tham khảo mô hình dữ liệu liên thông cho chứng từ vận tải và các bên tham gia, hỗ trợ thống nhất ý nghĩa trường dữ liệu qua nhiều đối tác.
