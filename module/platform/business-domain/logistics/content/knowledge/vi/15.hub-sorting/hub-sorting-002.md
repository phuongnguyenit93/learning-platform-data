# Phân biệt chia chọn đến vùng, đến bưu cục và đến tuyến giao

> **Trọng tâm bài học:** Phân biệt ba cấp chia chọn đến vùng, đến bưu cục và đến tuyến giao bằng đích vận hành, tập kiện và bằng chứng hoàn tất của từng cấp. Một kiện đúng vùng chưa chắc đúng bưu cục; đúng bưu cục chưa chắc đúng tuyến. **Nguyên tắc cốt lõi:** Không lấy quyết định định tuyến thay cho xác nhận vị trí thực tế, bàn giao trách nhiệm hoặc kết quả giao hàng.

## Mục tiêu học tập

- Phân loại quyết định chia chọn theo vùng, bưu cục hoặc tuyến giao, thay vì gọi tất cả là “phân tuyến”.
- Phân biệt đích phục vụ cuối với nơi sẽ bàn giao ở chặng kế tiếp.
- Viết quy tắc đủ rõ để xử lý kiện thiếu thông tin, quét trùng, chuyển tuyến, cập nhật muộn và sai vật chứa.
- Xác định bằng chứng cần có trước khi kết luận kiện đã chia chọn đúng hoặc đã được bàn giao.

Trong bài này, **chia chọn** là quá trình xác định đích vận hành tiếp theo cho từng kiện, đưa kiện vào đúng ô, làn hoặc vật chứa và ghi nhận bằng chứng tương ứng. Một số mạng lưới còn phân loại theo dịch vụ, thời hạn hoặc đặc tính xử lý, nhưng các chiều đó không thay thế ba cấp đích được phân tích ở đây. Ba cấp trả lời ba câu hỏi khác nhau, dẫn đến cách lập bảng kê, đóng bao, giao nhận và xử lý sai lệch khác nhau.

Các tên vùng, mã đơn vị, mã kiện và số liệu trong bài là **ví dụ giả định để học**, không mô tả quy trình bắt buộc của một doanh nghiệp cụ thể.

## 1. Trước hết phải thống nhất đối tượng đang được chia chọn

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không đồng nghĩa

| Đối tượng | Ý nghĩa trong nghiệp vụ | Liên quan đến chia chọn |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu thực hiện dịch vụ, có thể gồm nhiều mặt hàng và nhiều kiện | Dùng để hiểu cam kết với khách hàng; thường không phải đơn vị vật lý đi qua ô chia |
| Kiện hàng | Đơn vị vật lý được nhận diện, quét, xếp vào vật chứa và bàn giao | Là đối tượng tối thiểu cần theo dõi vị trí và kết quả chia chọn trong phạm vi bài |
| Vận đơn | Hồ sơ vận chuyển hoặc mã tham chiếu của dịch vụ vận chuyển | Giúp tra cứu người nhận, dịch vụ và đích; quan hệ với kiện phải được xác định theo mô hình của doanh nghiệp |
| Lần giao | Một lần thực hiện giao nhận tại đầu cuối, có kết quả và bằng chứng riêng | Không được sinh ra hoặc coi là thành công chỉ vì kiện được chia vào tuyến |

Không mặc định một đơn hàng bằng một kiện hoặc một vận đơn bằng một kiện. Nếu một vận đơn quản lý nhiều kiện, hệ thống cần nhận diện từng kiện con khi ghi nhận chia chọn. Quét mã vận đơn chung chỉ có thể xác nhận đủ toàn bộ kiện khi quy trình có cơ chế kiểm đếm và chứng minh điều đó.

Ví dụ, đơn `DH-01` có hai kiện `K-01`, `K-02`. Việc `K-01` đã vào ô bưu cục đích không chứng minh `K-02` cũng ở đó. Nếu báo cáo chỉ đếm đơn hàng, nhân viên có thể thấy “đã chia 1 đơn” dù vẫn còn một kiện trên sàn.

### 1.2. Tách đích kế hoạch, vị trí thực tế và trách nhiệm giữ hàng

Ba thông tin sau phải được đọc riêng:

- **Đích kế hoạch:** kiện nên đi đến đâu theo phương án định tuyến đang có hiệu lực.
- **Vị trí thực tế:** lần quan sát đáng tin cậy gần nhất đặt kiện ở ô, bao, lồng hoặc đơn vị nào.
- **Đơn vị chịu trách nhiệm:** bên đang giữ trách nhiệm theo lần bàn giao đã được xác nhận.

Một kiện có bưu cục đích `BC-A` nhưng đang nằm nhầm trong lồng đi `BC-B`. Việc sửa trường đích thành `BC-A` chưa làm kiện rời lồng sai. Tương tự, gán tuyến giao `TG-A1` không tự chuyển trách nhiệm từ kho sang nhân viên giao hàng.

Đối với BA, đây là ranh giới quan trọng: **quyết định định tuyến, thao tác chia chọn vật lý và xác nhận bàn giao là các sự kiện khác nhau**.

## 2. Ba cấp chia chọn khác nhau ở độ chi tiết của đích

### 2.1. Chia chọn đến vùng

Vùng là nhóm đích do mạng lưới vận hành quy định, chẳng hạn cụm các đơn vị phát hoặc khu vực mà một hub đầu mối phục vụ. Vùng không nhất thiết trùng tỉnh, quận hay một địa giới hành chính.

Chia chọn đến vùng trả lời:

> Kiện cần được đưa vào nhánh mạng lưới nào để tiếp tục đi về phía nơi nhận?

Kết quả có thể là mã vùng kèm hub nhận tiếp theo. Đơn vị chia chọn thường chưa cần biết chính xác nhân viên giao nào sẽ nhận kiện.

**Ví dụ:** tại hub `H-0`, các kiện đi `BC-A` và `BC-B` cùng được đưa vào luồng `V-DONG`, vì cùng đi qua hub trung chuyển `H-DONG`. Đích vật lý kế tiếp là `H-DONG`, không phải điểm trung tâm của một khu vực trên bản đồ.

Mục tiêu chính của cấp này là gom luồng đủ lớn cho chặng trung chuyển. Rủi ro điển hình là một kiện bị đưa sang sai nhánh mạng lưới, làm phát sinh hành trình quay lại hoặc đi vòng.

### 2.2. Chia chọn đến bưu cục

Trong bài, bưu cục đích là **đơn vị vận hành nhận hàng để tổ chức phát**, có thể được doanh nghiệp gọi là trạm phát, điểm giao nhận hoặc delivery depot. Không mặc định đó chỉ là quầy bán lẻ phục vụ khách đến gửi hàng.

Chia chọn đến bưu cục trả lời:

> Trong vùng đã xác định, đơn vị phát cụ thể nào nhận kiện này?

Kết quả cần đủ chi tiết để lập vật chứa hoặc bảng kê cho đơn vị đó. Địa chỉ, vùng phục vụ, dịch vụ và các ngoại lệ như điểm hẹn hoặc chuyển địa chỉ có thể ảnh hưởng lựa chọn.

**Ví dụ:** tại `H-DONG`, các kiện cùng thuộc `V-DONG` được tách thành luồng `BC-A` và `BC-B`. Chúng đúng vùng nhưng chưa chắc đúng bưu cục. Đưa kiện của `BC-A` vào bao `BC-B` vẫn là chia sai, dù xe chở cả hai bao cùng đi một hướng.

### 2.3. Chia chọn đến tuyến giao

Tuyến giao là nhóm công việc phát do một đơn vị tổ chức trong một ngày, ca hoặc đợt điều hành. Tuyến có thể dựa trên địa bàn, khung giờ, dịch vụ, tải công việc hoặc điều kiện vận hành đã được phê duyệt.

Chia chọn đến tuyến giao trả lời:

> Trong đơn vị phát này, kiện thuộc nhóm công việc phát nào của đợt điều hành nào?

**Ví dụ:** tại `BC-A`, kiện khu vực phục vụ thứ nhất thuộc `TG-A1`, kiện khu vực phục vụ thứ hai thuộc `TG-A2`. Hai tuyến có thể giao cho hai nhân viên khác nhau hoặc cùng một nhân viên ở hai đợt. Vì vậy, mã tuyến không đồng nghĩa với mã nhân viên giao.

Cũng không được nhầm **tuyến giao cuối** với **tuyến xe trung chuyển**. Một tuyến xe có thể chở bao của nhiều bưu cục; một bưu cục có thể tổ chức nhiều tuyến giao cuối.

### 2.4. Bảng đối chiếu nhanh

| Tiêu chí | Đến vùng | Đến bưu cục | Đến tuyến giao |
|---|---|---|---|
| Câu hỏi quyết định | Đi vào nhánh mạng lưới nào? | Đơn vị phát nào nhận? | Nhóm phát nào xử lý trong đợt nào? |
| Đích nghiệp vụ | Vùng, kèm điểm nhận trung chuyển nếu cần | Một đơn vị phát xác định | Tuyến giao thuộc đơn vị phát và đợt điều hành |
| Độ chi tiết đầu vào thường cần | Đủ để xác định vùng và luồng tiếp theo | Đủ để xác định đơn vị phục vụ địa chỉ hoặc điểm nhận | Đủ chi tiết để phân địa bàn, khung giờ và điều kiện phát |
| Cách gom phổ biến | Gom theo nhánh trung chuyển | Gom theo đơn vị nhận | Gom theo nhóm công việc phát |
| Chứng từ vận hành liên quan | Bảng kê hoặc lệnh luân chuyển theo điểm nhận tiếp theo | Bảng kê giao nhận với bưu cục | Danh sách phân tuyến và bảng giao nhận với bên nhận phát |
| Sai sót đặc trưng | Sai nhánh mạng lưới | Đúng vùng nhưng sai đơn vị nhận | Đúng bưu cục nhưng sai tuyến hoặc sai đợt phát |
| Chưa chứng minh điều gì? | Chưa chứng minh đã đến vùng | Chưa chứng minh bưu cục đã nhận | Chưa chứng minh đã ra phát hoặc giao thành công |

Các loại chứng từ trong bảng là tên chức năng. Doanh nghiệp có thể dùng tên khác hoặc gộp nhiều chức năng trong một màn hình, nhưng vẫn phải phân biệt được các ý nghĩa nghiệp vụ.

## 3. Không áp một sơ đồ ba tầng cứng cho mọi mạng lưới

Một luồng minh họa có thể là:

```mermaid
flowchart TD
    A["H-0: nhận diện kiện và phương án"] --> B{"Đủ dữ liệu chia vùng?"}
    B -->|Không| X["Khu ngoại lệ: làm rõ đích và bên xử lý"]
    B -->|Có| C["Chia V-DONG và bàn giao đến H-DONG"]
    C --> D["H-DONG: tách BC-A và BC-B"]
    D --> E["Bưu cục kiểm nhận tập kiện"]
    E --> F{"Đủ dữ liệu chọn tuyến của đợt?"}
    F -->|Không| Y["Giữ tại bưu cục chờ bổ sung tuyến"]
    F -->|Có| G["Chia TG-A1, TG-A2 hoặc TG-B1"]
    G --> H["Bàn giao phát có bên nhận và tập kiện"]
    H --> I["Thực hiện lần giao"]
    I --> J["Ghi kết quả và bằng chứng giao"]
```

Sơ đồ minh họa nhánh `V-DONG`; nhánh `V-TAY` có các bước tương ứng. Các mũi tên qua bàn giao chỉ được hoàn tất khi có bằng chứng đúng phạm vi, không phải chỉ vì đã chọn xong đích trên màn hình.

Tuy nhiên, luồng thực tế có thể khác:

- Hub xuất phát đã biết bưu cục đích và có chuyến trực tiếp nên chia thẳng đến bưu cục.
- Một hub gần địa bàn phát được tổ chức chia sâu đến tuyến giao để bưu cục giảm thao tác khi nhận.
- Đơn vị phát mới quyết định tuyến sau khi cân tải đầu ca, nên hub chỉ chia đến bưu cục.
- Một kiện đặc thù hợp lệ cần đi theo điểm xử lý trung gian dù địa chỉ thuộc cùng vùng với các kiện khác.

BA cần hỏi **cấp chia chọn nào phải hoàn tất tại điểm nào**, không chỉ hỏi “có chia chọn hay không”. Cấp chia càng sâu không phải lúc nào cũng tốt: chia tuyến quá sớm có thể làm tăng số lần mở bao và chia lại khi kế hoạch phát thay đổi.

### 3.1. Phân biệt các trường đích dễ bị gộp

Một bản ghi có thể đồng thời chứa:

| Trường | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Vùng phục vụ | `V-DONG` | Thuộc nhánh mạng lưới phía đích nào |
| Bưu cục đích | `BC-A` | Đơn vị tổ chức phát cuối |
| Điểm nhận chặng tiếp | `H-DONG` | Nơi nhận ở lần bàn giao sắp tới |
| Tuyến giao của đợt phát | Chưa xác định | Chưa cần quyết định tại hub xuất phát |

Trong ví dụ này, gán `H-DONG` làm bưu cục đích sẽ làm sai ý nghĩa dữ liệu. Ngược lại, dùng `BC-A` để in nhãn xe trong khi xe chỉ đến `H-DONG` cũng có thể khiến nhân viên hiểu sai điểm dỡ hàng.

### 3.2. Quan hệ cha con phải gắn với phương án có hiệu lực

Trong một phương án đang có hiệu lực, một tuyến thuộc đơn vị phát được chỉ định, và đơn vị đó thuộc cấu trúc vùng đã công bố. Nhưng vùng phục vụ, ranh giới tuyến và điểm trung chuyển có thể thay đổi theo thời gian.

Do đó, kiểm tra hợp lệ không chỉ là “mã tuyến có tồn tại không”, mà còn gồm:

- Tuyến có thuộc đúng bưu cục của kiện trong đợt này không?
- Bưu cục có thuộc đúng nhánh phục vụ của phương án này không?
- Phương án đã có hiệu lực khi ra quyết định chưa?
- Kiện đang xử lý theo phương án nào và đã đến điểm khóa vận hành nào?

Mã tuyến cũ vẫn tồn tại để tra cứu lịch sử không có nghĩa còn được chọn cho đợt mới.

## 4. Dữ liệu đầu vào phải đủ cho cấp đích đang quyết định

Không phải mọi thiếu sót địa chỉ đều chặn mọi cấp chia. Một kiện có thể đủ thông tin để xác định vùng và bưu cục nhưng chưa đủ để xác định tuyến. Ngược lại, khi hai bưu cục cùng phục vụ một địa danh, chỉ biết tên địa danh có thể chưa đủ để chia đến bưu cục.

| Nhóm dữ liệu | Điều cần xác nhận | Hệ quả nếu thiếu hoặc không rõ |
|---|---|---|
| Nhận diện kiện | Mã quét có ánh xạ duy nhất tới kiện đang xử lý không? | Không ghi nhận chia thành công cho đối tượng chưa xác định |
| Địa chỉ hoặc điểm nhận | Các thành phần nào đủ để phân vùng, bưu cục, tuyến? | Chặn tại cấp chưa xác định; không đoán một mã mặc định |
| Dịch vụ và yêu cầu phát | Có yêu cầu khung giờ, điểm nhận hay luồng riêng không? | Có thể chọn sai đơn vị hoặc sai đợt dù địa chỉ đúng |
| Phương án mạng lưới | Mã vùng, bưu cục, tuyến nào có hiệu lực? | Không cho chọn mã hết hiệu lực chỉ vì còn trên nhãn cũ |
| Kế hoạch chuyến/đợt | Điểm nhận tiếp theo và thời điểm chốt nào áp dụng? | Đúng đích cuối nhưng lỡ chuyến hoặc sai đợt |
| Tình trạng và vị trí kiện | Kiện có đang được phép chuyển tiếp, giữ xử lý hay hoàn không? | Không trộn luồng đi phát với luồng giữ hoặc luồng hoàn |
| Vật chứa và bảng kê | Vật chứa còn mở, nhận đúng cấp đích và đúng luồng không? | Không cho thêm kiện vào bao đã chốt hoặc sai mục đích |

### Quy tắc “đủ tới đâu, quyết định tới đó” cần được cho phép rõ

Nếu dữ liệu đủ để xác định `BC-A` nhưng chưa đủ để xác định tuyến, doanh nghiệp có thể cho đi tiếp đến `BC-A` và bổ sung tuyến tại đó. Tuy nhiên, chỉ làm vậy khi:

1. Cấp hiện tại chỉ yêu cầu chia đến bưu cục.
2. `BC-A` đã được xác định chắc chắn, không phải giá trị đoán.
3. Điểm nhận có quy trình và trách nhiệm giải quyết thông tin thiếu.
4. Việc chuyển tiếp không vi phạm điều kiện dịch vụ hoặc lệnh giữ hàng.
5. Hệ thống thể hiện “chưa xác định tuyến”, không dùng tuyến giả để vượt kiểm tra.

Nếu công đoạn yêu cầu phải đóng vật chứa theo tuyến ngay tại hub, cùng kiện đó phải đi vào khu vực ngoại lệ thay vì được báo “chia xong”.

## 5. Sản phẩm mẫu: sáu kiện qua ba mức chia

Giả sử mạng lưới dùng phương án `PA-17`:

- `V-DONG` gồm `BC-A`, `BC-B`; điểm nhận trung chuyển từ `H-0` là `H-DONG`.
- `V-TAY` gồm `BC-C`; điểm nhận trung chuyển từ `H-0` là `H-TAY`.
- `BC-A` có `TG-A1`, `TG-A2`; `BC-B` có `TG-B1`; `BC-C` có `TG-C1` trong đợt phát đang xét.
- `K-06` đã xác định chắc chắn thuộc `BC-A`, nhưng thiếu chi tiết để chọn tuyến.
- Không kiện nào bị giữ, không có lệnh hoàn; trong ví dụ này mỗi kiện có một mã vận đơn riêng.

| Đơn hàng | Kiện | Vận đơn | Vùng | Bưu cục | Tuyến giao |
|---|---|---|---|---|---|
| `DH-01` | `K-01` | `VD-01` | `V-DONG` | `BC-A` | `TG-A1` |
| `DH-01` | `K-02` | `VD-02` | `V-DONG` | `BC-A` | `TG-A1` |
| `DH-02` | `K-03` | `VD-03` | `V-DONG` | `BC-A` | `TG-A2` |
| `DH-03` | `K-04` | `VD-04` | `V-DONG` | `BC-B` | `TG-B1` |
| `DH-04` | `K-05` | `VD-05` | `V-TAY` | `BC-C` | `TG-C1` |
| `DH-05` | `K-06` | `VD-06` | `V-DONG` | `BC-A` | Chưa xác định |

### 5.1. Nếu công đoạn chỉ chia đến vùng

Kết quả mong đợi:

- Luồng `V-DONG`: 5 kiện, tiếp tục đi `H-DONG`.
- Luồng `V-TAY`: 1 kiện, tiếp tục đi `H-TAY`.

Chưa cần tách `K-01` khỏi `K-04` vì hai kiện cùng luồng vùng. `K-06` được đi tiếp nếu quy trình cho phép xử lý tuyến tại đơn vị sau và các điều kiện ở mục 4 được đáp ứng.

Kết quả này không cho phép báo cả 5 kiện đã được `BC-A` nhận. Trong đó có `K-04` thuộc `BC-B`, và ở thời điểm chia vùng cả hai bưu cục đều chưa nhận bàn giao.

### 5.2. Nếu công đoạn chia đến bưu cục

Kết quả mong đợi:

- `BC-A`: `K-01`, `K-02`, `K-03`, `K-06`, tổng 4 kiện.
- `BC-B`: `K-04`, tổng 1 kiện.
- `BC-C`: `K-05`, tổng 1 kiện.

Nếu `K-03` được bỏ vào bao `BC-B`, đây là lỗi **sai bưu cục trong cùng vùng**. Kiểm soát chỉ ở cấp vùng sẽ không phát hiện được lỗi này.

### 5.3. Nếu công đoạn chia đến tuyến giao

Kết quả mong đợi:

- `TG-A1`: 2 kiện.
- `TG-A2`: 1 kiện.
- `TG-B1`: 1 kiện.
- `TG-C1`: 1 kiện.
- Chưa chia được tuyến: 1 kiện là `K-06`.

Tổng đối chiếu là `2 + 1 + 1 + 1 + 1 = 6` kiện. Chỉ có 5 kiện hoàn tất quyết định tuyến. Không được gán `K-06` vào `TG-A1` chỉ vì đó là tuyến đầu tiên trong danh sách hoặc tuyến có ít kiện nhất.

Có 5 đơn hàng nhưng 6 kiện. Hai kiện của `DH-01` cùng tuyến trong ví dụ, song vẫn phải được quét và kiểm đếm riêng. Báo cáo số đơn chỉ là chỉ tiêu bổ sung, không thay cho số kiện vật lý.

### 5.4. Bộ quy tắc và kết quả bàn giao đầu-cuối

Để khép kín kịch bản, giả định sáu kiện ban đầu đều được kiểm nhận tại `H-0`; công đoạn này chỉ chia vùng. `H-DONG` và `H-TAY` chia đến bưu cục; bưu cục chia tuyến trong đợt `DOT-1`. Mọi vật chứa trong luồng dưới đây còn mở lúc thêm kiện, được đối chiếu trước khi chốt; bên nhận kiểm nhận đến từng kiện khi hoàn tất bàn giao. Các mã bảng kê sau chỉ dùng cho ví dụ.

| Mốc vận hành | Tập kiện và sản phẩm chốt | Bằng chứng và kết quả hiệu lực |
|---|---|---|
| `H-0` chia vùng và xuất trung chuyển | `BK-V-D`: `K-01`, `K-02`, `K-03`, `K-04`, `K-06` đi `H-DONG`; `BK-V-T`: `K-05` đi `H-TAY` | Lưu mã kiện, mã vật chứa, `PA-17`, bên giao/nhận; xác nhận xuất không tự coi hub đích đã nhận |
| Hub đích kiểm nhận và chia bưu cục | `BK-BC-A`: 4 kiện `K-01`, `K-02`, `K-03`, `K-06`; `BK-BC-B`: `K-04`; `BK-BC-C`: `K-05` | Tập nhận khớp bảng kê vùng; mỗi kiện chỉ ở một vật chứa hiện hành; không gộp `BC-A` với `BC-B` chỉ vì cùng vùng |
| Bưu cục kiểm nhận | `BC-A` nhận 4, `BC-B` nhận 1, `BC-C` nhận 1 | Bằng chứng kiểm nhận của từng bên gắn bảng kê và tập kiện; trách nhiệm chuyển theo xác nhận, không theo mã bưu cục đích |
| Bưu cục chia tuyến và bàn giao phát | `TG-A1`: `K-01`, `K-02`; `TG-A2`: `K-03`; `TG-B1`: `K-04`; `TG-C1`: `K-05`; cả bốn nhóm thuộc `DOT-1` | Bên nhận phát xác nhận đúng 5 kiện theo bảng kê của bốn nhóm; chỉ 5 kiện được chuyển trách nhiệm sang bên phát, chưa kiện nào được suy ra là giao thành công |
| Ngoại lệ kết thúc phạm vi bài | `K-06` ở khu chờ xác định tuyến tại `BC-A`, do điều phối `BC-A` phụ trách | Lý do thiếu chi tiết tuyến được lưu; 1 kiện còn tại bưu cục, không nằm trong danh sách bàn giao phát; sau bổ sung phải kiểm tra lại tuyến và đợt |

**Bộ quy tắc nghiệm thu của sản phẩm mẫu:**

| Mã | Given – điều kiện | When – thao tác | Then – kết quả và giới hạn |
|---|---|---|---|
| `AC-01` | `K-04` theo `PA-17` thuộc `V-DONG`, `BC-B`; vật chứa vùng đúng điểm nhận còn mở | Quét xác nhận kiện vào vật chứa `V-DONG` tại `H-0` | Chấp nhận ở cấp vùng; không yêu cầu `TG-B1` tại đây, không chuyển trách nhiệm cho `BC-B` |
| `AC-02` | `K-04` đã đến `H-DONG`, vật chứa đích chỉ dành cho `BC-A` | Quét thêm kiện vào vật chứa đó | Từ chối vì sai cấp bưu cục; số kiện và bảng kê `BC-A` không đổi; giữ đích đúng `BC-B` |
| `AC-03` | `K-06` được `BC-A` kiểm nhận, chưa xác định tuyến | Yêu cầu chốt chia tuyến `DOT-1` | Không tạo tuyến mặc định; ghi ngoại lệ có người phụ trách, giữ trách nhiệm tại `BC-A` |
| `AC-04` | Lượt thêm `K-01` vào vật chứa hợp lệ đã được chấp nhận với mã thao tác `QT-01` | Thiết bị gửi lại `QT-01` sau mất phản hồi | Trả kết quả cũ; chỉ một thành phần `K-01`, không phát sinh thêm kiện hoặc bàn giao |
| `AC-05` | `BC-A` đã kiểm nhận `K-02` theo bảng kê chốt | Nhận muộn lượt chia vùng của `K-02` tại `H-0` | Đối chiếu với bảng kê và lịch sử; không lùi vị trí/trách nhiệm về `H-0`; giữ riêng chênh lệch nếu chưa giải thích được |

Ba điểm phân tích thiết kế cần giữ trong đặc tả:

1. **Cấp chia là tham số của công đoạn và vật chứa.** Nhờ đó `K-04` có thể hợp lệ trong bao vùng nhưng bị từ chối trong bao `BC-A`; không phải sửa địa chỉ cho khớp ô.
2. **Thành phần tập kiện được chốt riêng với quyết định đích.** Số kiểm nhận đối chiếu bằng mã kiện và bảng kê, nên 5 đơn không che mất 6 kiện; bên nhận chỉ chịu trách nhiệm trong phạm vi bằng chứng đã xác nhận.
3. **Đích, vị trí và kết quả phát không dùng chung một trạng thái.** Kết thúc kịch bản có 5 kiện bàn giao phát và 1 kiện chờ tuyến, chưa có kết quả giao hay khoản COD thực thu nào được tạo bởi việc chia chọn.

Điểm biên là `K-06`: thiếu tuyến không ngăn đi đến bưu cục vì công đoạn trước được phép dừng ở cấp bưu cục, nhưng ngăn hoàn tất chia tuyến tại `BC-A`. Kết quả cuối đối chiếu được `5 kiện bàn giao phát + 1 kiện chờ tuyến = 6 kiện`; không lấy tổng số kiện đã qua máy quét làm tỷ lệ hoàn tất tuyến.

## 6. Thiết kế quy tắc nghiệp vụ theo đúng cấp chia

### 6.1. Chuỗi quyết định cho một lượt quét

Một lượt xử lý có thể được mô tả bằng ngôn ngữ vận hành:

```text
Nhận mã quét
  -> Xác định kiện và vị trí xử lý hiện tại
  -> Kiểm tra kiện có được phép đi tiếp trong luồng này không
  -> Xác định cấp chia mà công đoạn phải hoàn tất
  -> Tra đích theo phương án và kế hoạch đang áp dụng
  -> Nếu chưa đủ thông tin: đưa vào ngoại lệ có lý do
  -> Nếu đủ: đối chiếu đích của ô/vật chứa được chọn
  -> Nếu khớp và còn được phép thêm: ghi nhận kiện vào đích đó
  -> Nếu không khớp: cảnh báo và không ghi nhận thành công
```

Nếu thiết bị chỉ trả ra đích gợi ý sau khi quét mã kiện, kết quả đó là **hướng dẫn đưa kiện**. Muốn khẳng định kiện đã vào đúng ô hoặc vật chứa cần có thao tác hay bằng chứng vận hành được quy định, chẳng hạn quét cả mã kiện và mã vật chứa. Không nên gọi một truy vấn tra đích là bằng chứng hoàn tất chia chọn vật lý.

### 6.2. Điều kiện hợp lệ cần gắn với ngữ cảnh

| Tình huống | Quy tắc cần làm rõ |
|---|---|
| Đúng vùng, sai bưu cục | Không chấp nhận tại công đoạn chia bưu cục; có thể vẫn cùng luồng tại công đoạn chỉ chia vùng |
| Đúng bưu cục, sai tuyến | Không chấp nhận tại công đoạn chia tuyến; không được coi là đã giao sai khi chưa có lần giao |
| Đúng tuyến, sai đợt phát | Không chấp nhận nếu vật chứa hoặc bảng phân tuyến đã chốt theo đợt khác |
| Kiện xuất hiện trong hai vật chứa đang hoạt động | Không cho cùng lúc có hai vị trí hiện hành; yêu cầu chuyển hoặc gỡ liên kết cũ có kiểm soát |
| Vật chứa đã đóng | Không thêm bằng lượt quét thông thường; phải theo quy trình mở lại hoặc chuyển sang vật chứa khác |
| Mã ô không còn hiệu lực | Chặn thao tác; không âm thầm dùng ô theo cấu hình đã bị thay |
| Nhãn giấy khác kết quả định tuyến hiện hành | Tách xử lý chênh lệch, kiểm tra thời điểm và căn cứ thay đổi; không mặc định một phía luôn đúng |

Không để việc “bấm bỏ qua cảnh báo” trở thành cách chia chọn bình thường. Nếu có quyền xử lý ngoại lệ, cần xác định ai được quyết định, lý do nào được phép, bằng chứng nào phải lưu và vật chứa/bảng kê nào bị tác động.

### 6.3. Mỗi cấp có một định nghĩa hoàn tất riêng

Có thể đặc tả ba mốc độc lập:

- **Hoàn tất chia vùng:** đã xác định và ghi nhận vào luồng vùng hợp lệ theo công đoạn.
- **Hoàn tất chia bưu cục:** đã xác định và ghi nhận vào luồng đơn vị nhận hợp lệ.
- **Hoàn tất chia tuyến:** đã xác định và ghi nhận vào nhóm tuyến hợp lệ của đợt phát.

Mỗi mốc nên có phạm vi kiện, điểm xử lý, thời điểm, phương án áp dụng và bằng chứng. Không dùng một cờ `đã_chia = có` để đại diện cho cả ba cấp. Nếu cần trạng thái tổng hợp cho màn hình, màn hình phải hiển thị được cấp đã đạt và cấp còn thiếu.

## 7. Đóng bao, bảng kê và bàn giao: chốt đích chưa đủ, phải chốt tập kiện

### 7.1. Vật chứa mang phạm vi đích

Một bao, lồng hoặc xe đẩy có thể được quy định để gom:

- Một vùng và điểm nhận trung chuyển.
- Một bưu cục.
- Một tuyến trong một đợt phát.

Cấp đích trên vật chứa quyết định điều kiện nhận kiện. Không dùng cùng một quy tắc kiểm tra cho bao vùng và bao tuyến.

Trong ví dụ, bao vùng `V-DONG` có thể chứa cả kiện của `BC-A` lẫn `BC-B` nếu điểm nhận tiếp theo và các điều kiện dịch vụ cho phép. Nhưng bao được khai báo “chỉ `BC-A`” không được chứa `K-04` của `BC-B`. Một xe có thể chở nhiều bao khác đích; điều đó không làm các bao được phép trộn kiện.

### 7.2. Bảng kê phản ánh đúng cấp cam kết

Bảng kê cần cho biết ít nhất:

- Mã chứng từ, bên giao, bên nhận và điểm nhận thực tế.
- Mã vật chứa hoặc quan hệ kiện trực tiếp nếu không dùng vật chứa.
- Danh sách mã kiện hoặc cách truy được danh sách kiện đã được chốt.
- Đích và luồng vận hành, gồm đợt hoặc chuyến khi có liên quan.
- Số lượng dự kiến, số lượng bàn giao thực nhận, chênh lệch và trạng thái xử lý.

Nếu bàn giao bao niêm phong mà bên nhận chỉ xác nhận số bao và tình trạng niêm phong, phải thể hiện đúng phạm vi xác nhận đó. Không tự suy thành “đã kiểm nhận đủ từng kiện” trước khi quy trình mở bao, đối chiếu hoặc cơ chế xác nhận tương đương hoàn tất.

### 7.3. Chia sai phải sửa cả dữ liệu lẫn vật lý

Giả sử `K-03` thuộc `BC-A` nhưng đã nằm trong bao của `BC-B`:

1. Xác nhận kiện và vị trí thực tế, không chỉ sửa trên màn hình.
2. Nếu bao còn mở, thực hiện gỡ kiện khỏi bao sai theo quyền được cấp, lưu lý do.
3. Đưa kiện vào vật chứa đúng và ghi nhận lại.
4. Cập nhật số lượng và thành phần ở cả hai vật chứa.
5. Nếu bảng kê đã chốt hoặc đã bàn giao, xử lý theo quy trình điều chỉnh, không xóa lịch sử để làm như chưa có sai lệch.

Nếu bao đã rời hub, không được đổi đích trên dữ liệu rồi coi như lỗi đã hết. Cần ghi nhận sai luồng, xác định bên đang giữ hàng và phương án chuyển tiếp/thu hồi được phê duyệt. Trạng thái hiện tại phải phản ánh điều đang xảy ra, không phản ánh điều người dùng mong muốn đã xảy ra.

## 8. Nhật ký quét mã là căn cứ kiểm tra, không phải mọi lượt quét đều là tiến độ mới

### 8.1. Những dữ kiện cần lưu để giải thích được một quyết định

Không cần bàn về công nghệ triển khai để xác định các thông tin nghiệp vụ sau:

| Dữ kiện | Câu hỏi vận hành được trả lời |
|---|---|
| Kiện được nhận diện và mã nguồn quét | Đang nói tới kiện nào, có nhầm mã vận đơn chung không? |
| Mã lượt thao tác duy nhất | Đây là thao tác mới hay bản gửi lại của thao tác cũ? |
| Loại thao tác, cấp chia | Tra đích, thêm vào vật chứa, gỡ khỏi vật chứa hay bàn giao? |
| Điểm quét, người/thiết bị thực hiện | Kiện được quan sát ở đâu, ai có trách nhiệm giải trình? |
| Đích được đề xuất và đích thực tế chọn | Định tuyến sai hay nhân viên đặt sai ô? |
| Mã vật chứa và bảng kê liên quan | Sai lệch ảnh hưởng tập hàng hoặc lần bàn giao nào? |
| Phương án và đợt đang áp dụng | Vì sao lúc đó kiện thuộc vùng/bưu cục/tuyến này? |
| Thời điểm thao tác và thời điểm hệ thống nhận | Có ghi nhận muộn do mất kết nối không? |
| Kết quả chấp nhận, từ chối, chờ đối chiếu và lý do | Lượt quét đã thay đổi số lượng/trạng thái hay chỉ là cảnh báo? |

Có thể dùng nhật ký để tái dựng lịch sử nhưng không nên buộc nhân viên đọc dữ liệu kỹ thuật mới hiểu kiện đang ở đâu. Màn hình vận hành cần phân biệt rõ kết quả hiệu lực và sự kiện đang chờ xác minh.

### 8.2. Quét trùng

Hai trường hợp không hoàn toàn giống nhau:

- **Gửi lại cùng thao tác:** thiết bị gửi lại do chưa nhận phản hồi. Hệ thống nhận diện cùng mã lượt thao tác và trả lại kết quả cũ, không tăng số kiện.
- **Quét lại bằng thao tác mới:** nhân viên quét cùng kiện lần nữa vào cùng vật chứa. Hệ thống cảnh báo hoặc xác nhận kiện đã có trong đó, không tạo thành phần thứ hai.

Nếu quét kiện sang vật chứa khác, không được gộp thành “trùng nên bỏ qua” mà bỏ lỡ khả năng di chuyển thật. Cần quy trình chuyển vị trí có kiểm soát, với vật chứa nguồn và đích rõ ràng.

### 8.3. Cập nhật sai thứ tự

Giả sử hệ thống đã ghi nhận bàn giao vật chứa từ hub sang đơn vị nhận. Sau đó một thiết bị mới gửi lên lượt “thêm kiện vào bao tại hub” được thực hiện trước đó.

Hệ thống không được chỉ lấy bản ghi tới sau cùng để đưa kiện quay lại trạng thái “đang chia tại hub”. Cần đối chiếu thời điểm nghiệp vụ, bằng chứng bàn giao, thành phần bảng kê đã chốt và quy tắc tiếp nhận sự kiện muộn. Nếu không thể xác minh tương thích, đưa sự kiện vào chờ xử lý thay vì sửa hồi tố bảng kê một cách im lặng.

Thời gian trên thiết bị cũng có thể lệch, nên “thực hiện sớm hơn” không tự đủ để hợp thức hóa mọi cập nhật. Bằng chứng về vật chứa và bàn giao phải được xem cùng nhau.

### 8.4. Mất kết nối

Khi thiết bị vẫn cho quét ngoại tuyến, cần xác định:

- Nó đang dùng phương án nào và có được phép ra quyết định ở cấp đó không?
- Kết quả hiển thị là đã lưu tạm hay đã được hệ thống trung tâm chấp nhận?
- Vật chứa có được đóng hoặc xuất đi khi còn thao tác chưa đối chiếu không?
- Sau đồng bộ, ai chịu trách nhiệm xử lý trường hợp đích hoặc trạng thái đã thay đổi?

Ví dụ: lượt quét `K-03` dùng `PA-17` được lưu ngoại tuyến. Trước lúc đồng bộ, kế hoạch tuyến đã được thay bằng `PA-18`. Hệ thống phải đối chiếu hiệu lực kế hoạch và mốc khóa vận hành. Không tự động coi lượt cũ là vô hiệu trong mọi trường hợp, cũng không mặc nhiên dùng nó để ghi đè kế hoạch mới.

Chính sách có thể cho phép dùng kế hoạch cũ cho tập hàng đã chốt hợp lệ, hoặc yêu cầu tái chia đối với hàng chưa chốt. BA phải ghi rõ ranh giới này và dấu hiệu nhân viên cần hành động. Một biểu tượng “đồng bộ thành công” không đủ nếu quyết định chia vẫn đang bị xung đột.

## 9. Chuyển tuyến và đổi đích: thay cấp nào thì đánh giá lại cấp đó

Đổi địa chỉ hoặc điều hành lại tuyến không đồng nghĩa luôn phải đưa kiện về đầu mạng lưới.

| Thay đổi đã được xác nhận | Phần cần đánh giá lại | Ví dụ tác động vật lý |
|---|---|---|
| Từ `TG-A2` sang `TG-A3`, vẫn thuộc `BC-A` | Tuyến, đợt, tải và bàn giao phát | Có thể phải chuyển kiện giữa hai nhóm phát; không nhất thiết đổi bao vùng |
| Từ `BC-A` sang `BC-B`, vẫn thuộc `V-DONG` | Bưu cục, tuyến và điểm nhận chặng tiếp có liên quan | Cần chuyển khỏi vật chứa chỉ dành cho `BC-A` |
| Từ `V-DONG` sang `V-TAY` | Vùng, bưu cục, tuyến và lộ trình tiếp theo | Có thể cần đổi chuyến trung chuyển |
| Đổi hub trung chuyển nhưng không đổi nơi phục vụ cuối | Điểm nhận chặng tiếp và kế hoạch vận chuyển | Bưu cục đích có thể giữ nguyên nhưng nhãn luân chuyển phải đổi |

Quy trình nên xác định các mốc như vật chứa đang mở, đã đóng, đã bàn giao, đã đến đơn vị nhận và đã bàn giao phát. Cùng một yêu cầu đổi tuyến có thể được chấp nhận ngay khi hàng còn trên ô chia, nhưng chỉ có thể ghi nhận yêu cầu điều chỉnh khi bên khác đã nhận trách nhiệm.

Không sửa ngược lịch sử: kiện đã được chia theo `PA-17` thì nhật ký vẫn phải giữ căn cứ `PA-17`, đồng thời bổ sung quyết định điều chỉnh theo `PA-18`. Nếu mọi lịch sử đều hiện đích mới, người điều tra không còn biết tại sao bao cũ đã được lập như vậy.

## 10. Liên hệ với giao một phần, bằng chứng giao và COD

### 10.1. Giao một phần không làm biến mất các kiện còn lại

Ví dụ độc lập: đơn `DH-20` gồm `K-20` và `K-21`. `K-20` đã giao thành công với bằng chứng hợp lệ; `K-21` chưa giao và đang tại hub để điều chỉnh luồng.

Khi chia lại `K-21`:

- Dùng trạng thái và vị trí của `K-21`, không lấy nhãn “đơn đã giao một phần” làm lý do cấm mọi chia chọn hoặc coi cả đơn đã hoàn tất.
- Giữ nguyên kết quả giao và bằng chứng của `K-20`.
- Chỉ xác định đích, bảng kê và trách nhiệm cho phần hàng thực sự còn phải xử lý.
- Không tạo thêm một lần giao thành công chỉ vì đã đưa `K-21` vào tuyến mới.

Nếu doanh nghiệp cho phép giao một phần hàng bên trong một kiện, cần thêm mô hình số lượng hàng, đóng gói lại và nhận diện phần còn lại. Không thể giải quyết tình huống đó chỉ bằng cách thay mã tuyến trên kiện cũ.

### 10.2. Bằng chứng giao thuộc lần giao, không thuộc lượt chia

Nhật ký quét tại hub chứng minh hoạt động tại hub trong phạm vi quy trình xác nhận. Bằng chứng giao hàng được dùng để xác nhận kết quả giao ở đầu cuối theo quy định của dịch vụ.

Hai loại bằng chứng không thay thế nhau:

- Có lượt chia tuyến nhưng không có bằng chứng giao: không kết luận khách đã nhận.
- Có bằng chứng giao của một kiện: không suy ra mọi kiện cùng đơn hoặc cùng bao đã giao.
- Một lượt chia cũ được đồng bộ sau khi kiện đã giao: không làm mất kết quả giao hợp lệ; phải xử lý như sự kiện muộn hoặc chênh lệch cần xác minh.

### 10.3. Chia chọn không phải nghiệp vụ xác nhận thu tiền

Thông tin COD có thể đi cùng kiện trên danh sách công việc, nhưng việc đổi vùng, bưu cục hoặc tuyến không được tự tạo khoản đã thu hay tự thay đổi nghĩa vụ thu hộ.

BA cần tách:

- Khoản phải thu được phê duyệt cho đối tượng mà doanh nghiệp quản lý, có thể là đơn, vận đơn hoặc phần giao.
- Khoản thực tế đã thu của từng lần giao có căn cứ.
- Khoản đã bàn giao, đối soát và nộp về theo bảng kê thu hộ.

Nếu một đơn nhiều kiện dùng chung nghĩa vụ COD, không nhân toàn bộ số tiền theo số kiện chỉ vì các kiện được chia sang nhiều tuyến. Cần có quy tắc thu một lần hoặc phân bổ đã được phê duyệt.

Khi chuyển `K-21` sang người giao khác, danh sách COD phải phản ánh đúng phần nghĩa vụ còn hiệu lực. Nếu bảng kê thu hộ của `K-20` đã có chênh lệch, việc đổi tuyến `K-21` không tự xóa chênh lệch đó. Sự lệch tiền cần đi theo quy trình đối soát riêng, có liên kết với lần giao và chứng từ liên quan.

## 11. Tiêu chí nghiệm thu cho ba cấp chia chọn

Các tiêu chí dưới đây mô tả hành vi có thể quan sát. Khi đưa vào dự án, cần thay mã minh họa và quyền thao tác bằng cấu hình thực tế đã thống nhất.

| Ca kiểm tra | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| Đúng vùng | Tại công đoạn chia vùng, quét `K-04` vào vật chứa `V-DONG` còn mở, đúng điểm nhận tiếp theo | Chấp nhận; tăng đúng một kiện; chưa ghi nhận `BC-B` đã nhận |
| Đúng vùng nhưng sai bưu cục | Tại công đoạn chia bưu cục, quét `K-04` vào bao chỉ dành cho `BC-A` | Từ chối và chỉ rõ đích đúng là `BC-B`; bao không tăng số kiện |
| Đúng bưu cục nhưng sai tuyến | Quét `K-03` của `TG-A2` vào nhóm `TG-A1` trong cùng đợt | Không báo hoàn tất chia tuyến; không sửa đích kiện cho khớp ô sai |
| Chưa đủ chi tiết tuyến | Quét `K-06` tại nơi chỉ yêu cầu chia đến `BC-A`, quy trình cho phép chuyển tiếp | Có thể hoàn tất cấp bưu cục; tuyến vẫn “chưa xác định”; chuyển tiếp trách nhiệm bổ sung thông tin |
| Chưa đủ chi tiết tại công đoạn bắt buộc tuyến | Quét `K-06` vào thao tác chốt tuyến | Không gán mặc định; đưa vào hàng chờ xử lý với lý do và người/đơn vị phụ trách |
| Trùng bản gửi | Gửi lại cùng lượt thêm `K-01` vào cùng bao | Trả kết quả đã ghi nhận; số kiện không đổi; không tạo sự kiện bàn giao mới |
| Quét lại hoặc đổi vật chứa | Quét lại `K-01` vào bao hiện tại, rồi thử quét vào bao khác | Lần quét lại không tăng đếm; lần đổi bao yêu cầu quy trình chuyển có nguồn/đích |
| Bao đã đóng | Thêm một kiện đúng đích vào bao đã chốt | Không thêm theo thao tác thông thường; bảng kê đã chốt không tự thay đổi |
| Tuyến hết hiệu lực | Chọn tuyến tồn tại trong lịch sử nhưng không còn dùng cho đợt mới | Không chấp nhận chỉ vì mã còn tra được; hướng dẫn chọn theo phương án hiệu lực |
| Cập nhật đến muộn | Sau khi đã ghi nhận bàn giao, nhận lượt chia cũ của kiện | Không đưa trạng thái hiện hành lùi về đang chia; kiểm tra chứng từ và đưa chênh lệch vào xử lý nếu cần |
| Quét ngoại tuyến | Thiết bị lưu thao tác khi mất mạng rồi gửi lên sau khi kế hoạch thay đổi | Hiển thị được kết quả đối chiếu; không đếm trùng, không âm thầm ghi đè kế hoạch hoặc xuất bao còn xung đột trái quy định |
| Sửa sai bưu cục | Gỡ `K-03` khỏi bao `BC-B`, chuyển sang bao `BC-A` theo quyền hợp lệ | Thành phần và số lượng hai bao khớp thực tế; giữ lịch sử, lý do, người xử lý |
| Đơn giao một phần | Chia lại `K-21` trong khi `K-20` cùng đơn đã giao | Chỉ cập nhật phần cần xử lý; không thu hồi bằng chứng giao của `K-20`, không đánh dấu `K-21` đã giao |
| Chuyển tuyến có COD | Chuyển kiện còn phải thu sang tuyến khác | Không tự tạo tiền đã thu, không nhân đôi nghĩa vụ; truy được khoản còn phải thu và bảng kê liên quan |

Với các ca bị từ chối, nên kiểm tra cả phản hồi cho nhân viên **và** tác động dữ liệu: không tăng đếm, không thêm vào bảng kê, không chuyển trách nhiệm và không sinh tiến độ giả. Với các ca được chấp nhận, cần kiểm tra mã kiện, đích, cấp chia và bằng chứng đều truy xuất được.

## 12. Đo chất lượng mà không làm đẹp số liệu bằng cách gộp cấp

### 12.1. Các chỉ tiêu nên tách

- **Số kiện hoàn tất chia theo cấp:** đếm kiện duy nhất có kết quả hiệu lực tại vùng, bưu cục hoặc tuyến; không đếm tổng lượt quét.
- **Tỷ lệ sai vùng:** số kiện xác nhận sai luồng vùng trên tổng số kiện đã được kiểm tra ở cấp tương ứng.
- **Tỷ lệ sai bưu cục trong vùng:** giúp thấy lỗi mà chỉ tiêu đúng vùng không thể hiện.
- **Tỷ lệ sai tuyến trong bưu cục:** cần gắn với đợt và phương án, tránh coi mọi đổi tuyến được duyệt là lỗi chia.
- **Tồn chưa xác định đích:** tách theo cấp thiếu, lý do và thời gian chờ.
- **Số lần chia lại:** phân biệt sai thao tác với thay đổi địa chỉ, kế hoạch hoặc tải được phê duyệt.
- **Chênh lệch bảng kê với thực nhận:** tách chênh lệch số bao khỏi chênh lệch số kiện.
- **Lỡ mốc chốt do chia chọn:** cho thấy tác động đến chuyến tiếp theo và cam kết giao, không chỉ tốc độ quét.

Mẫu số cần nói rõ là toàn bộ kiện đã xử lý, số kiện được kiểm tra mẫu hay số kiện được bên nhận đối chiếu. Không so sánh hai hub nếu một bên dùng tổng hàng còn bên kia chỉ dùng mẫu kiểm tra.

### 12.2. Ba ngộ nhận dễ gặp

**“Đúng vùng là đã chia đúng.”** Chỉ đúng nếu phạm vi cam kết của công đoạn dừng ở vùng. Nếu phải chia đến bưu cục, đúng vùng mới là điều kiện cần.

**“Chia càng sâu tại hub càng hiệu quả.”** Có thể giảm thao tác ở đầu cuối nhưng cũng có thể làm phát sinh chia lại khi tuyến chưa ổn định. Cần xét tổng thao tác, số lần mở vật chứa, thời gian chờ và tỷ lệ lỡ chuyến trên toàn luồng.

**“Tuyến được gán là đã bàn giao phát.”** Gán tuyến là quyết định công việc. Bàn giao phát cần tập kiện thực tế, bên nhận và bằng chứng nhận trách nhiệm. Kết quả giao còn cần một lần giao và bằng chứng riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ so vùng ở mọi công đoạn; cho kiện của `BC-B` vào bao `BC-A` vì cùng `V-DONG` | Bỏ qua độ chi tiết đích của vật chứa; hàng đến đúng nhánh nhưng sai đơn vị phát | Sai: `vùng khớp → luôn cho vào`. Đúng: lấy cấp chia bắt buộc của công đoạn và đích vật chứa để so bưu cục hoặc tuyến tương ứng |
| Dùng mã nhân viên làm mã tuyến cố định | Một nhân viên có thể nhận nhiều tuyến/đợt; thay người làm mất lịch sử phân tuyến hoặc gán nhầm tập hàng | Lưu tuyến cùng bưu cục, phương án và đợt; lưu việc giao tuyến cho nhân viên như phân công riêng, có thời điểm và bằng chứng nhận kiện |
| Gán tuyến đầu tiên cho kiện thiếu chi tiết địa chỉ | Báo cáo đẹp nhưng giấu tồn chưa xác định; kiện phát sinh chia lại hoặc lỡ đợt | Giữ giá trị chưa xác định và lý do; chỉ cho đi tiếp ở cấp đã đủ dữ liệu nếu quy trình cho phép; chuyển hàng chờ cho đơn vị có trách nhiệm bổ sung |
| Xem việc gợi ý đích hoặc quét chia tuyến là đã bàn giao phát | Trộn quyết định với bằng chứng chuyển trách nhiệm; không xác định được ai thực giữ hàng khi thất lạc | Tách kết quả tra đích, xác nhận đặt vào vật chứa và bàn giao; kiểm tra bên nhận cùng tập kiện trước khi chuyển trách nhiệm |
| Đếm số lượt quét làm số kiện trong bao | Bản gửi lại và quét lại tăng đếm, gây lệch bảng kê dù hàng thực không đổi | Nhận diện mã thao tác gửi lại; kiểm tra thành phần kiện duy nhất của vật chứa; quét cùng kiện sang bao khác phải qua chuyển nguồn/đích có kiểm soát |
| Lấy cập nhật tới sau ghi đè vị trí hiện hành, kể cả lượt quét ngoại tuyến cũ | Thứ tự nhận bản tin khác thứ tự vận hành; kiện đã nhận ở bưu cục có thể bị báo đang tại hub | Lưu cả thời điểm thao tác và tiếp nhận; đối chiếu phương án, mốc chốt, bảng kê và bằng chứng bàn giao; đưa xung đột vào xử lý, không lùi tiến độ tự động |
| Đổi tuyến là nhân lại COD hoặc chuyển chênh lệch đã thu sang kiện còn lại | Không tách nghĩa vụ phải thu với tiền thực thu và bảng kê nộp tiền; có thể thu khách hai lần hoặc che thiếu tiền | Giữ khoản phải thu đã phê duyệt theo đối tượng quản lý; chỉ chuyển phần công việc còn hiệu lực, giữ chênh lệch gắn lần giao và bảng kê gốc; không dùng quét chia để ghi đã thu |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với sản phẩm mẫu; mọi dữ kiện đều giả định. Mỗi bài yêu cầu sản phẩm nghiệp vụ có thể đối chiếu, không yêu cầu chọn công nghệ triển khai.

### 1. Lập kết quả chia theo ba cấp

Phương án `PA-H1` quy định `V-N` gồm `BC-N1`, `BC-N2` và đi qua `H-N`; `V-S` gồm `BC-S1` và đi qua `H-S`. Các tuyến trong bảng đều hợp lệ ở đợt `DOT-H1`. `H-X` hiện chỉ được yêu cầu chia đến vùng; bưu cục chưa xác nhận nhận kiện nào.

| Đơn hàng | Kiện | Bưu cục đích | Tuyến giao |
|---|---|---|---|
| `Q-11` | `X-11` | `BC-N1` | `TG-N1A` |
| `Q-11` | `X-12` | `BC-N1` | `TG-N1B` |
| `Q-12` | `X-13` | `BC-N2` | `TG-N2A` |
| `Q-13` | `X-14` | `BC-S1` | `TG-S1A` |

**Đầu ra:** Lập bảng kết quả gom và số kiện ở từng cấp vùng, bưu cục, tuyến; ghi điểm nhận chặng tiếp từ `H-X`. Nêu hai kết luận chưa được phép đưa ra sau khi `H-X` hoàn tất chia vùng và chỉ rõ nên dùng số đơn hay số kiện để đối chiếu hàng vật lý.

### 2. Đối chiếu lượt quét trùng với thành phần vật chứa

Tại công đoạn chia bưu cục, `C-21`, `C-22` đều thuộc `BC-M`. Ban đầu hai bao `B-M` chỉ dành cho `BC-M` và `B-X` chỉ dành cho `BC-X` đều rỗng, còn mở; mọi điều kiện khác hợp lệ. Nhật ký được xử lý lần lượt:

| Mã lượt thao tác | Nội dung |
|---|---|
| `T-101` | Thêm `C-21` vào `B-M`, lần đầu |
| `T-102` | Thêm `C-22` vào `B-M`, lần đầu |
| `T-101` | Gửi lại nguyên thao tác do mất phản hồi |
| `T-103` | Quét mới `C-21` vào `B-M` lần nữa |
| `T-104` | Quét `C-21` vào `B-X`, không có lệnh chuyển hay đổi bưu cục |

**Đầu ra:** Ghi kết quả, mức tăng số kiện của từng dòng; chốt danh sách thành phần hai bao. Phân biệt dòng gửi lại với dòng quét mới, và nêu vì sao không được coi `T-104` là chuyển vị trí thành công.

### 3. Xử lý chia tuyến ngoại tuyến gặp đổi phương án

`C-31` thuộc `BC-M`. Lúc 09:58, thiết bị ngoại tuyến dùng `PA-31` hướng dẫn và lưu tạm việc đặt `C-31` vào bao `B-1` của `TG-M1`, đợt `DOT-2`. Lúc 10:00, `PA-32` có hiệu lực, chuyển `C-31` sang `TG-M2` cùng bưu cục và đợt. Lúc 10:03, bản ghi ngoại tuyến mới tới hệ thống. `B-1` chưa chốt, chưa bàn giao; trung tâm chưa chấp nhận thành phần `C-31` vào bao nào. `B-2` cho `TG-M2` còn mở và chưa có kiện. Khi kiểm tra thực tế, nhân viên xác nhận `C-31` đang trong `B-1`.

Chính sách đã duyệt của bài này: hàng chưa chốt tại thời điểm phương án mới có hiệu lực phải chia lại theo phương án mới; thao tác ngoại tuyến chỉ là lưu tạm cho đến khi đối chiếu. Người xử lý có quyền điều chỉnh và phải lưu lịch sử cả quyết định cũ lẫn mới.

**Đầu ra:** Viết kết quả tiếp nhận bản ghi 09:58, các bước điều chỉnh vật lý/dữ liệu và điều kiện để `C-31` được tính hoàn tất chia tuyến. Nêu vị trí, đích hiệu lực và số thành phần hiệu lực của `C-31` trong từng bao sau xử lý; liệt kê ít nhất bốn dữ kiện phải lưu để giải thích quyết định.

### 4. Đặc tả chuyển tuyến khi đơn đã giao một phần và lệch COD

Đơn `Q-40` gồm `C-40` và `C-41`. Nghĩa vụ COD tổng 500.000 đồng đã được phê duyệt phân bổ: `C-40` thu 300.000 đồng, `C-41` thu 200.000 đồng; không có phê duyệt thay đổi phân bổ. `C-40` có kết quả giao thành công và bằng chứng giao hợp lệ ở lần `L-40`, ghi nhận thực thu 280.000 đồng; bảng kê thu hộ `TH-40` cũng ghi 280.000 đồng, khoản thiếu so với phải thu chưa giải quyết. `C-41` chưa giao, chưa thu tiền, còn trong vật chứa mở `P-1` tại `BC-P`, chưa bàn giao phát. Lệnh điều hành hợp lệ đổi `C-41` từ `TG-P1` sang `TG-P2` trong cùng đợt; vật chứa `P-2` của tuyến mới còn mở, trống và phù hợp.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then kiểm chứng việc chuyển tuyến, bảo toàn kết quả giao, COD còn phải thu và chênh lệch. Lập số liệu COD sau chuyển, chỉ rõ khoản nào không được tự điều chỉnh; nêu bằng chứng cần có để kết luận vật lý đã chuyển xong và khi nào trách nhiệm được bàn giao phát.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Kết quả theo kế hoạch là:

   | Cấp | Kết quả gom |
   |---|---|
   | Vùng tại `H-X` | `V-N`: `X-11`, `X-12`, `X-13` = 3 kiện, điểm nhận tiếp `H-N`; `V-S`: `X-14` = 1 kiện, điểm nhận tiếp `H-S` |
   | Bưu cục khi đến công đoạn tương ứng | `BC-N1`: 2; `BC-N2`: 1; `BC-S1`: 1 |
   | Tuyến khi đến công đoạn tương ứng | `TG-N1A`, `TG-N1B`, `TG-N2A`, `TG-S1A`: mỗi tuyến 1 kiện của `DOT-H1` |

   Hai kết luận không được suy ra là bưu cục đã nhận đủ và các kiện đã bàn giao cho bên phát, vì chưa có bằng chứng bàn giao tương ứng. Kết quả ở các cấp sâu hơn trong bảng là phân nhóm theo kế hoạch, không tự tạo các mốc hoàn tất đó tại `H-X`. Đối chiếu hàng vật lý bằng 4 mã kiện duy nhất, không bằng 3 đơn; hai kiện cùng `Q-11` vẫn phải có hai xác nhận vật lý.

2. **Bài 2:** Kết quả từng dòng:

   | Dòng thao tác | Kết quả | Tăng số kiện |
   |---|---|---|
   | `T-101` lần đầu | Chấp nhận thêm `C-21` vào `B-M` | `B-M` +1 |
   | `T-102` | Chấp nhận thêm `C-22` vào `B-M` | `B-M` +1 |
   | `T-101` gửi lại | Trả kết quả đã có của cùng thao tác | 0 |
   | `T-103` | Báo `C-21` đã có trong `B-M`, không tạo thành phần mới | 0 |
   | `T-104` | Từ chối do bao sai bưu cục; giữ vị trí hiệu lực cũ | 0 ở cả hai bao |

   Cuối cùng `B-M` gồm `C-21`, `C-22` = 2 kiện, `B-X` rỗng. Gửi lại nhận diện bằng cùng mã thao tác; quét mới có mã khác nên phải kiểm tra thành phần kiện hiện hành. `T-104` vừa sai đích vừa không có quy trình chuyển nguồn/đích; không thể tự gỡ kiện ở bao cũ hay tạo hai vị trí hiện hành.

3. **Bài 3:** Tiếp nhận bản ghi 09:58 vào lịch sử với kết quả không áp dụng vào thành phần hiệu lực, chuyển xử lý chia lại do chính sách hàng chưa chốt và `PA-32` đã có hiệu lực. Không được gọi thao tác đã lưu tạm là đã hoàn tất chỉ vì gửi lên thành công.

   - Xác nhận `C-31` và hai bao, kiểm tra quyền điều chỉnh, tình trạng chưa chốt/chưa bàn giao và lưu lý do đổi phương án.
   - Lấy kiện thật ra khỏi `B-1`; ghi nhận việc xử lý vị trí vật lý và liên kết với bản ghi tạm cũ, không dựng một thao tác gỡ thành phần trung tâm vốn chưa được chấp nhận.
   - Đối chiếu `TG-M2`, `BC-M`, `DOT-2`, `PA-32`; đưa kiện thật vào `B-2`, quét xác nhận kiện/vật chứa và nhận kết quả chấp nhận. Chỉ lúc đó mới tính hoàn tất chia tuyến.
   - Sau xử lý, đích hiệu lực là `TG-M2`, vị trí là `B-2`, trách nhiệm vẫn tại `BC-M` vì chưa bàn giao phát. Thành phần hiệu lực của `C-31`: 0 ở `B-1`, 1 ở `B-2`.

   Lưu mã kiện, mã thao tác ngoại tuyến và điều chỉnh, giờ thao tác/giờ tiếp nhận, `PA-31`/`PA-32`, đợt, bao nguồn/đích, người xử lý, lý do và bằng chứng xác nhận vị trí. Những dữ kiện này giải thích được vì sao hướng dẫn cũ không còn được áp dụng nhưng lịch sử không bị xóa.

4. **Bài 4:** Một bộ tiêu chí đáp ứng đầu ra gồm:

   - **Given** `C-41` còn ở `P-1`, chưa chốt và có lệnh hợp lệ; **When** người có quyền xác nhận gỡ khỏi `P-1` và thêm vào `P-2` sau kiểm tra đích/đợt; **Then** `C-41` chỉ thuộc `P-2`, số lượng hai vật chứa thay đổi tương ứng và có lịch sử nguồn/đích.
   - **Given** `C-40` đã giao thành công với bằng chứng ở `L-40`; **When** đổi tuyến `C-41`; **Then** giữ nguyên kết quả và bằng chứng của `C-40`, không tạo lần giao hay kết quả giao thành công cho `C-41`.
   - **Given** phân bổ COD còn hiệu lực; **When** lập danh sách công việc tuyến `TG-P2` cho `C-41`; **Then** khoản phải thu của kiện này là 200.000 đồng, thực thu vẫn 0; không đưa toàn bộ 500.000 đồng hoặc cộng thêm phần thiếu của `C-40` vào đây.
   - **Given** `L-40` và `TH-40` ghi thực thu 280.000 đồng so với phải thu 300.000 đồng; **When** chuyển tuyến thành công; **Then** chênh lệch thiếu 20.000 đồng vẫn mở và liên kết `L-40`/`TH-40`, không bị xóa hoặc coi là đã bù bởi việc đổi tuyến.

   Sau chuyển: phải thu được phân bổ vẫn 500.000 đồng; thực thu ghi nhận toàn đơn 280.000 đồng; còn 200.000 đồng thuộc công việc chưa thực hiện của `C-41`, và thiếu 20.000 đồng của `C-40` chờ xử lý. Tổng chưa thu đủ là 220.000 đồng nhưng không được gom thành nghĩa vụ thu mới của `C-41`. Cần nhật ký xác nhận kiện ra khỏi `P-1`, vào `P-2`, đối chiếu thành phần và lệnh điều hành để kết luận chuyển vật lý xong. Trách nhiệm tại `BC-P` chưa tự thay đổi; chỉ bàn giao phát khi bên nhận xác nhận tập kiện theo bảng kê, không phải khi sửa mã tuyến.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng đúng sáu kiện ở mục 5 và xét các câu độc lập sau:

1. Ở công đoạn chia vùng, `K-01` và `K-04` cùng vào một vật chứa `V-DONG`, vật chứa này giao cho `H-DONG`. Có đủ cơ sở kết luận sai không?
2. Ở công đoạn chia bưu cục, cả hai kiện đó cùng vào bao chỉ dành cho `BC-A`. Kiện nào sai, và một cảnh báo “đúng vùng” có đủ để cho qua không?
3. Công đoạn chia tuyến báo hoàn tất 6/6 kiện, nhưng `K-06` vẫn thiếu dữ liệu chọn tuyến. Cần nghi ngờ quy tắc nào?
4. `K-01` được gửi lên hai lần do mất phản hồi mạng. Một báo cáo tính theo lượt quét cho thấy `BC-A` có 5 kiện thay vì 4. Cách đếm nào cần thay đổi?
5. Sau khi bảng kê đã chốt, quản lý phê duyệt đổi `K-03` từ `TG-A2` sang `TG-A3` cùng thuộc `BC-A`. Có thể chỉ sửa trường tuyến và bỏ qua vật chứa không?
6. Một thiết bị gửi muộn lượt chia vùng của `K-02` trong khi bưu cục đã có bằng chứng nhận hàng hợp lệ. Trạng thái kiện có được lùi về “đang chia vùng tại H-0” không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa đủ cơ sở kết luận sai. Hai kiện cùng thuộc `V-DONG`; cần kiểm tra vật chứa có thực sự chỉ yêu cầu cấp vùng, cùng điểm nhận tiếp theo và đủ điều kiện dịch vụ không.
2. `K-04` sai vì thuộc `BC-B`. Đúng vùng không thay thế kiểm tra bưu cục ở công đoạn này.
3. Có thể hệ thống dùng tuyến mặc định, lấy “đã quét” thay cho “đã xác định tuyến”, hoặc gộp hoàn tất bưu cục thành hoàn tất tuyến. Theo dữ kiện, chỉ 5 kiện có thể hoàn tất cấp tuyến.
4. Phải đếm kiện duy nhất với kết quả hiện hành hợp lệ, đồng thời nhận diện bản gửi lại của cùng thao tác. Đếm lượt quét có thể hữu ích để phân tích thao tác nhưng không phải số kiện trong bao.
5. Không. Cần xét mốc khóa, đợt phát, vật chứa và chứng từ nào bị ảnh hưởng. Quyết định điều hành được duyệt không tự chứng minh kiện đã được chuyển vật lý.
6. Không. Cần tiếp nhận sự kiện muộn theo quy tắc đối chiếu; giữ trạng thái có căn cứ hiện hành và lịch sử bàn giao, không lấy thứ tự nhận bản tin làm thứ tự vận hành.

</details>

## Checklist nghiệm thu

- [ ] Mỗi công đoạn nêu rõ cấp phải hoàn tất là vùng, bưu cục hay tuyến; điều kiện hoàn tất của ba cấp không dùng chung một cờ không phân biệt.
- [ ] Mã kiện được nhận diện riêng; đối chiếu tổng kiện không dựa vào số đơn, số vận đơn chung hoặc tổng lượt quét.
- [ ] Trường vùng, bưu cục đích, điểm nhận chặng tiếp và tuyến/đợt có ý nghĩa riêng; ca đổi hub không tự đổi bưu cục cuối.
- [ ] Quan hệ vùng–bưu cục–tuyến được kiểm tra theo đúng phương án và đợt có hiệu lực, kể cả mã cũ còn tra cứu lịch sử được.
- [ ] Mỗi ô/vật chứa quy định cấp đích, điểm nhận và tình trạng mở/chốt; ca đúng vùng nhưng sai bưu cục bị chặn khi công đoạn yêu cầu bưu cục.
- [ ] Kiện thiếu đích ở cấp bắt buộc có lý do, vị trí chờ và bên xử lý; không dùng tuyến mặc định để tăng số hoàn tất.
- [ ] Kết quả tra đích không được tính như xác nhận vật lý; vị trí thực tế và trách nhiệm giữ hàng truy được bằng bằng chứng phù hợp.
- [ ] Cả gửi lại cùng mã thao tác và quét mới cùng kiện đều không tăng đếm; chuyển sang vật chứa khác kiểm tra nguồn/đích và quyền điều chỉnh.
- [ ] Thử nghiệm bản ghi ngoại tuyến đến muộn và đổi phương án không làm lùi vị trí/trách nhiệm có căn cứ, không âm thầm sửa bảng kê chốt.
- [ ] Chênh lệch kiểm nhận nêu rõ phạm vi bao/niêm phong hay từng kiện; sửa sai giữ lịch sử và đối chiếu lại tập hàng bị ảnh hưởng.
- [ ] Ca chia lại phần chưa giao giữ nguyên bằng chứng giao của phần đã giao; hoàn tất chia tuyến không sinh giao thành công hay tiền đã thu.
- [ ] Chuyển tuyến có COD giữ nguyên phân bổ được duyệt, không nhân đôi phải thu và không xóa chênh lệch của lần giao/bảng kê cũ.

## Kết luận

**Chia đến vùng** chọn nhánh mạng lưới; **chia đến bưu cục** chọn đơn vị tổ chức phát; **chia đến tuyến giao** chọn nhóm công việc phát trong một đợt cụ thể. Cả ba đều phải gắn với kiện được nhận diện, phương án hiệu lực, vị trí thực tế và phạm vi bằng chứng.

Một đặc tả đủ dùng cho vận hành phải trả lời được: đang chia ở cấp nào, đủ dữ liệu để quyết định chưa, ai nhận ở bước kế tiếp, kiện đã nằm ở đâu, bảng kê nào đã chốt và sự kiện nào mới có quyền chuyển trách nhiệm. Khi các ranh giới đó rõ, quét trùng, cập nhật muộn, giao một phần hay lệch COD sẽ không bị xử lý bằng một trạng thái “đã chia” quá chung chung.

## Tài liệu tham khảo

1. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc)  
   Tra cứu định danh đơn vị logistics để thiết kế nhận diện vật chứa/đơn vị được vận chuyển và đối chiếu bảng kê; không coi một mã vật chứa là bằng chứng đã kiểm đủ mọi kiện bên trong.
2. [GS1 — Global Location Number (GLN)](https://www.gs1.org/standards/id-keys/gln)  
   Tra cứu định danh bên và địa điểm phục vụ việc tách điểm xử lý, điểm nhận và đơn vị trách nhiệm; mã vùng/bưu cục/tuyến nội bộ trong bài không mặc nhiên là GLN.
3. [GS1 — EPCIS](https://www.gs1.org/standards/epcis)  
   Tra cứu mô hình chia sẻ sự kiện truy xuất theo đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ, hữu ích khi đặc tả nhật ký quét và quan hệ kiện–vật chứa qua các lần chia/bàn giao.

Các nguồn trên hỗ trợ chuẩn hóa định danh và bằng chứng truy xuất, không quy định doanh nghiệp phải dùng đúng ba tầng hay các mã trong ví dụ. Cấp chia tại từng hub, mốc chốt, quyền sửa sai và chính sách COD vẫn phải được xác nhận bằng quy trình vận hành của mạng lưới đang phân tích.
