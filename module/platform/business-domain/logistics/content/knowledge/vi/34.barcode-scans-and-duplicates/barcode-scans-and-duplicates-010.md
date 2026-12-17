# Thực hành xác định số kiện thực nhận từ nhật ký có quét trùng và quét nhầm

> **Trọng tâm bài học:** Xác định số kiện nhận đúng bảng kê và số kiện đang được kho giữ từ nhật ký có gửi lại, quét lại và quét nhầm. **Nguyên tắc cốt lõi:** Mỗi kết luận số lượng phải gắn với đúng kiện, phạm vi bàn giao, hiệu lực sự kiện và bằng chứng vật lý; không dùng số dòng quét hoặc tổng dư thiếu bù trừ làm kết quả nhận hàng.

## Mục tiêu học tập

- Phân biệt dòng nhật ký, sự kiện quét, kiện hàng và lần nhận hợp lệ để chọn đúng đơn vị đếm.
- Phân loại bản gửi lại, quét lại, kiểm tra và hủy nhận, đồng thời nêu được tác động số lượng của từng loại.
- Lập bảng đối chiếu theo kiện để tính nhận đúng bảng kê, thiếu, ngoài bảng kê và hiện diện vật lý.
- Tái dựng báo cáo tạm theo dữ liệu đã lên hệ thống và giải thích dữ liệu ngoại tuyến đến muộn mà không sửa mất lịch sử.
- Viết quy tắc cùng tiêu chí nghiệm thu bảo đảm nhận một phần, điều chỉnh sai thao tác và nhận ở điểm kế tiếp được phản ánh đúng.

Một bảng nhật ký có 15 dòng quét nhận không có nghĩa kho đã nhận 15 kiện. Cùng một kiện có thể được quét lại, một sự kiện có thể được gửi lại khi thiết bị kết nối lại, và một mã thuộc làn bên cạnh có thể bị ghi vào nhầm phiên nhận. Ngược lại, kiện đã được bàn giao thực tế có thể chưa xuất hiện ngay trên màn hình do thiết bị đang ngoại tuyến.

Bài thực hành này đặt người phân tích nghiệp vụ vào thời điểm chốt nhận một chuyến trung chuyển. Mục tiêu là xác định được **bao nhiêu kiện đúng bảng kê đã được nhận**, **bao nhiêu kiện đang hiện diện vật lý**, và **chênh lệch nào còn phải xử lý**, thay vì chỉ làm sạch một cột mã rồi đếm.

Các mã, thời điểm và quy tắc dưới đây là tình huống học tập giả định cho hàng hóa thông thường. Đây không phải quy định mặc định của mọi doanh nghiệp logistics.

## 1. Chốt đơn vị đếm trước khi mở nhật ký

Trong ca này, các đối tượng được hiểu như sau:

| Đối tượng | Ý nghĩa trong bài | Có dùng làm đơn vị đếm thực nhận không? |
|---|---|---|
| Đơn hàng | Yêu cầu mua và giao hàng của khách | Không. Một đơn có thể tách thành nhiều kiện |
| Kiện hàng | Đơn vị vật lý có mã nhận diện riêng, được giao nhận tại kho | Có, đây là đơn vị cần đếm |
| Vận đơn | Hồ sơ vận chuyển liên kết với một hoặc nhiều kiện | Không được thay số kiện bằng số vận đơn |
| Lần giao | Một lần nhân viên giao hàng thực hiện việc giao cho người nhận cuối | Không có lần giao khách hàng nào trong ca nhận trung chuyển này |
| Phiên nhận | Phạm vi nghiệp vụ của một lần đối chiếu, nhận bàn giao tại một điểm nhận | Dùng để phân biệt việc quét lại trong cùng phiên với lần nhận hợp lệ khác |
| Sự kiện quét | Bản ghi một thao tác do thiết bị phát sinh | Là bằng chứng đầu vào, không tự nó là một kiện mới |

Cụm từ “thực nhận” cần được làm rõ trong yêu cầu báo cáo. Trong bài này có hai chỉ tiêu riêng:

- **Kiện thực nhận đúng bảng kê:** các kiện nằm trong bảng kê của chuyến, có bằng chứng nhận hợp lệ tại điểm nhận và không bị hủy nghiệp vụ nhận.
- **Kiện hiện diện vật lý khi chốt:** tất cả kiện thực tế đang được điểm nhận quản lý tại khu nhận của phiên, kể cả kiện ngoài bảng kê phải lập ngoại lệ.

Một kiện ngoài bảng kê không được cộng vào số nhận đúng bảng kê, nhưng cũng không được biến mất khỏi trách nhiệm quản lý hàng chỉ vì không khớp kế hoạch.

## 2. Hồ sơ tình huống

### 2.1. Bàn giao cần đối chiếu

- Chuyến trung chuyển: `CK-072`, từ kho `BG-B` đến kho `HN-C`.
- Phiên nhận: `PN-072`, khu nhận `C3` tại `HN-C`.
- Bảng kê đã xác nhận trước khi nhận: `BK-072`, phiên bản `v1`.
- Thời điểm lập số liệu tạm: `08:40:00`.
- Thời điểm chốt có đối chiếu hiện trường: `08:45:00`, cùng ngày.
- Tất cả giờ trong bài là giờ địa phương tại hai kho; ca này đã đối chiếu đồng hồ thiết bị, không có sai lệch đồng hồ cần xử lý.
- Mỗi mã `K-xx` nhận diện một kiện riêng. Không có mã tái sử dụng, nhãn nhiều kiện dùng chung, tách kiện, gộp kiện, xuất trả hoặc nhận lại trong phiên này.

Bảng kê đầu vào:

| Đơn hàng | Vận đơn | Danh sách kiện phải nhận tại HN-C | Số kiện kế hoạch |
|---|---|---|---:|
| `DH-501` | `VD-901` | `K-01`, `K-02`, `K-03` | 3 |
| `DH-502` | `VD-902` | `K-04`, `K-05` | 2 |
| `DH-503` | `VD-903` | `K-06` | 1 |
| `DH-504` | `VD-904` | `K-07`, `K-08` | 2 |
| **Tổng** | **4 vận đơn** | **8 mã kiện khác nhau** | **8** |

Ở đây có bốn đơn hàng, bốn vận đơn và tám kiện kế hoạch. Việc bốn đơn tình cờ tương ứng bốn vận đơn không phải một quy tắc chung để suy số lượng.

### 2.2. Quy ước đọc nhật ký

- `NHAN`: thao tác đề nghị ghi nhận kiện đã được bàn giao vào phiên nhận.
- `KIEM_TRA`: thao tác tra cứu/kiểm đếm, không tạo thêm nghiệp vụ nhận.
- `HUY_NHAN`: hủy hiệu lực một sự kiện nhận được chỉ rõ; không xóa bản ghi gốc.
- `event_id`: mã sự kiện do thiết bị tạo. Khi gửi lại chính sự kiện đó, thiết bị giữ nguyên mã và nội dung nghiệp vụ.
- `phat_sinh`: thời điểm thao tác xảy ra trên thiết bị.
- `len_he_thong`: thời điểm máy chủ nhận dòng nhật ký. Cột này quyết định dòng đã được biết ở lần lập báo cáo nào.
- Cột “Dòng” chỉ giúp thảo luận. Nó không phải định danh kiện hoặc định danh sự kiện.

Toàn bộ các dòng dưới đây đều đang được gắn với `PN-072`, điểm nhận `HN-C`, khu nhận `C3`. Việc được gắn vào phiên này chưa chứng minh thao tác là đúng.

### 2.3. Nhật ký cần xử lý

| Dòng | event_id | Mã kiện | Thao tác | Thiết bị | phat_sinh | len_he_thong | Tham chiếu |
|---|---|---|---|---|---|---|---|
| L01 | `e01` | `K-01` | NHAN | D1 | 08:30:02 | 08:30:03 | — |
| L02 | `e02` | `K-02` | NHAN | D1 | 08:30:05 | 08:30:06 | — |
| L03 | `e03` | `K-02` | NHAN | D1 | 08:30:07 | 08:30:08 | — |
| L04 | `e04` | `K-03` | NHAN | D1 | 08:30:09 | 08:30:10 | — |
| L05 | `e05` | `K-04` | NHAN | D1 | 08:30:13 | 08:30:14 | — |
| L06 | `e06` | `K-04` | KIEM_TRA | D1 | 08:30:18 | 08:30:19 | — |
| L07 | `e07` | `K-05` | NHAN | D1 | 08:30:22 | 08:30:23 | — |
| L08 | `e08` | `K-10` | NHAN | D1 | 08:30:25 | 08:30:26 | — |
| L09 | `e09` | `K-06` | NHAN | D1 | 08:30:29 | 08:30:30 | — |
| L10 | `e10` | `K-09` | NHAN | D1 | 08:30:33 | 08:30:34 | — |
| L11 | `e11` | `K-02` | NHAN | D2 | 08:30:38 | 08:30:39 | — |
| L12 | `e07` | `K-05` | NHAN | D1 | 08:30:22 | 08:31:00 | Gửi lại L07 |
| L13 | `e12` | `K-01` | NHAN | D1 | 08:35:02 | 08:35:03 | — |
| L14 | `e13` | `K-09` | KIEM_TRA | D2 | 08:36:00 | 08:36:01 | — |
| L15 | `e14` | `K-06` | NHAN | D2 | 08:37:00 | 08:37:01 | — |
| L16 | `e15` | `K-07` | NHAN | D2 | 08:31:10 | 08:42:10 | Lưu ngoại tuyến |
| L17 | `e15` | `K-07` | NHAN | D2 | 08:31:10 | 08:42:15 | Gửi lại L16 |
| L18 | `e16` | `K-10` | HUY_NHAN | D1 | 08:43:00 | 08:43:01 | Hủy `e08` |

L12 và L17 có cùng nội dung nghiệp vụ với sự kiện gốc tương ứng. Khác biệt về giờ máy chủ nhận không tạo ra một sự kiện quét mới.

### 2.4. Bằng chứng bổ sung được cung cấp trước giờ chốt

1. Biên bản kiểm đếm `BB-072`, lập lúc `08:44`, có xác nhận của bên giao và bên nhận, ghi danh sách kiện tại khu C3 là: `K-01`, `K-02`, `K-03`, `K-04`, `K-05`, `K-06`, `K-07`, `K-09`. Không có `K-08` hoặc `K-10` trong khu nhận này.
2. Đối chiếu nhãn và bảng kê liên quan xác nhận `K-09` thuộc chuyến `CK-073`, không thuộc `BK-072 v1`. Kiện này đã bị dỡ nhầm vào C3 và đang được HN-C giữ tại khu hàng ngoại lệ. Hồ sơ ngoại lệ `NL-09` ghi nhận người giữ hàng và yêu cầu điều phối xử lý, chưa có nghiệp vụ xuất chuyển tiếp.
3. Biên bản sai thao tác `SC-10` xác nhận nhân viên đã quét nhầm nhãn `K-10` tại làn C4 vào phiên `PN-072`. Kiện đó không được bàn giao cho PN-072. Sự kiện hủy `e16` tham chiếu đúng `e08` và được người có thẩm quyền duyệt.
4. D2 có thời gian mất kết nối. Hàng đợi đã được gửi hết trước `08:44`; `e15` là một lần nhận `K-07` lúc `08:31:10`, không phải hai lần nhận. Biên bản kiểm đếm xác nhận kiện này hiện diện.
5. Các lần quét `e03`, `e11`, `e12`, `e14` là quét lại những kiện đã nhận trong chính PN-072. Không có bàn giao ngược, chuyển điểm giữ hàng hoặc một lần nhận mới xen giữa.
6. Không có bằng chứng giao cho khách, lần giao khách hàng hoặc khoản thu COD nào trong bộ dữ liệu này.

Phân biệt rõ hai sai lệch: `K-09` là **hàng có thật nhưng đi nhầm chuyến/khu nhận**, còn `K-10` là **bản ghi nhận nhầm, không có hàng bàn giao cho phiên này**. Không dùng cùng một cách “xóa mã lạ” để xử lý cả hai.

## 3. Yêu cầu đầu ra của tình huống mẫu

Ba hạng mục dưới đây là yêu cầu bàn giao cho ca CK-072. Có thể tự lập kết quả trước khi xem bộ sản phẩm hoàn chỉnh ở mục 5 và các quy tắc nghiệm thu ở mục 6.

### 3.1. Hạng mục A: Đếm và phân loại

1. Có bao nhiêu dòng nhật ký, bao nhiêu dòng `NHAN` và bao nhiêu sự kiện `NHAN` khác nhau theo `event_id` trước khi xét tính hợp lệ nghiệp vụ?
2. Chỉ ra các dòng gửi lại cùng sự kiện, các sự kiện quét lại cùng kiện, dòng kiểm tra và dòng hủy. Giải thích vì sao các nhóm này không tương đương nhau.
3. Lập bảng một dòng cho mỗi kiện đã xuất hiện trong nhật ký hoặc bảng kê. Với từng kiện, ghi: thuộc bảng kê hay không, bằng chứng vật lý, sự kiện nhận còn hiệu lực, có tính vào nhận đúng bảng kê không, ngoại lệ phải theo dõi.
4. Tính số kiện thực nhận đúng bảng kê và số kiện hiện diện vật lý lúc `08:45`. Nêu số thiếu theo bảng kê, số ngoài bảng kê và danh sách mã tương ứng.
5. Phân bổ kết quả theo vận đơn. Có được đánh dấu cả bốn vận đơn “đã nhận đủ” không?

### 3.2. Hạng mục B: Hai thời điểm báo cáo

Tại `08:40`, hệ thống chỉ biết các dòng có `len_he_thong <= 08:40:00`; biên bản kiểm đếm cuối ca và quyết định hủy chưa có. Hãy nêu:

- Số mã kiện thuộc bảng kê đã có sự kiện nhận được ghi lên máy chủ.
- Những mã ngoài bảng kê phải treo xác minh, không tự coi là hàng đã bàn giao thực tế.
- Vì sao không nên chốt thiếu hàng chắc chắn ở thời điểm đó.
- Cách giải thích chênh lệch giữa kết quả tạm và kết quả chốt mà không sửa mất lịch sử.

### 3.3. Hạng mục C: Quy tắc và nghiệm thu

Viết quy tắc để việc nhận lại L12, L17 hoặc quét lại `K-02` không tăng số kiện. Đồng thời, quy tắc không được chặn một lần nhận hợp lệ của cùng kiện tại một điểm trung chuyển khác trong tương lai.

Viết ít nhất ba tiêu chí nghiệm thu: một cho gửi lại sự kiện, một cho quét nhầm và một cho dữ liệu ngoại tuyến đến muộn. Mỗi tiêu chí phải kiểm tra được cả số lượng lẫn dấu vết giải thích kết quả.

## 4. Cách tiếp cận nghiệp vụ

### 4.1. Tách bốn lớp, không biến nhật ký thô thành báo cáo cuối

```mermaid
flowchart TD
    A["Giữ nguyên nhật ký thô và thời điểm tiếp nhận"] --> B{"Cùng định danh sự kiện nguồn?"}
    B -->|"Có, cùng nội dung"| C["Liên kết bản gửi lại, không tạo sự kiện mới"]
    B -->|"Có, khác nội dung trọng yếu"| D["Treo xung đột để xác minh, không tự chọn bản ghi"]
    B -->|"Không"| E["Xét thao tác nhận, kiểm tra và hủy có tham chiếu"]
    C --> E
    E --> F["Xác định một đóng góp nhận cho mỗi kiện trong phạm vi bàn giao"]
    F --> G["Đối chiếu bảng kê phiên bản đã chốt và bằng chứng vật lý"]
    G --> H["Lập số nhận đúng, thiếu và ngoài bảng kê theo từng mã kiện"]
    H --> I["Chốt kết quả, trách nhiệm giữ hàng và lịch sử tính toán"]
    D --> J["Bổ sung bằng chứng và quyết định xử lý được phê duyệt"]
    J --> E
```

Nhánh xung đột chưa xác minh không được tự đóng góp thêm số lượng. Một kiện chỉ được ghi nhận theo bằng chứng hợp lệ đã có; không coi nội dung mâu thuẫn là bản gửi lại an toàn.

**Lớp một: bản ghi thô.** Giữ cả L07 và L12 để giải thích thiết bị đã gửi gì, máy chủ nhận lúc nào. “Không tăng số kiện” không có nghĩa là xóa dấu vết gửi lại.

**Lớp hai: sự kiện logic.** L07 và L12 cùng `e07` chỉ đại diện một sự kiện. L02 và L03 khác mã sự kiện, nên vẫn là hai thao tác quét, dù cuối cùng cùng nói về một kiện trong một lần nhận.

**Lớp ba: hiệu lực nhận.** `e08` bị `e16` hủy theo bằng chứng sai thao tác. Việc giữ lại e08 trong nhật ký không có nghĩa kết quả nhận cuối vẫn phải tính K-10.

**Lớp bốn: kết quả hàng hóa.** K-09 có mặt thực tế nhưng ngoài kế hoạch. K-08 nằm trong kế hoạch nhưng chưa được nhận. Hai trường hợp phải nằm ở hai danh sách, không bù trừ chỉ vì cùng có một kiện.

### 4.2. Chọn khóa đúng cho hai dạng trùng

| Vấn đề | Cơ sở phân biệt trong ca này | Kết quả mong muốn |
|---|---|---|
| Một sự kiện bị gửi lại | Nguồn thiết bị và `event_id` ổn định, nội dung nghiệp vụ trùng khớp | Một sự kiện logic; giữ dấu vết các lần gửi |
| Nhiều lần quét của một lần nhận | Cùng phiên nhận, cùng kiện, cùng nghiệp vụ nhận, không có biến động bàn giao hợp lệ xen giữa | Một đóng góp số lượng cho kiện đó |
| Cùng kiện ở phiên khác | Khác lần bàn giao hoặc khác điểm nhận, có bằng chứng nghiệp vụ phù hợp | Xét là nghiệp vụ khác; không tự loại bằng quy tắc toàn cục |
| Cùng mã sự kiện nhưng nội dung mâu thuẫn | Khác kiện, khác thao tác hoặc khác thông tin trọng yếu | Cảnh báo xung đột, không tùy tiện chọn dòng đầu hoặc dòng cuối |

Để đặc tả rõ cho đội phát triển, BA có thể gọi khóa đóng góp số lượng trong bài là `(phiên nhận, mã kiện chuẩn, nghiệp vụ nhận)`. Đây là phạm vi cho ca không có xuất trả/nhận lại. Nếu thực tế cho phép nhiều chu kỳ nhận trong cùng phiên, phải bổ sung định danh lần bàn giao hoặc quan hệ đảo nghiệp vụ; không ép mọi thao tác cùng kiện thành một sự kiện.

Không chọn “cùng mã trong vòng 5 giây” làm định nghĩa trùng nghiệp vụ. L13 quét lại K-01 sau năm phút vẫn không phải kiện thứ hai. Ngược lại, một mã ở một lần bàn giao khác không trở thành trùng chỉ vì xảy ra gần thời gian.

### 4.3. Đối chiếu ba tập hợp thay vì chỉ trả một con số

Gọi:

- `E`: tập kiện phải nhận theo `BK-072 v1`.
- `V`: tập kiện đã được xác minh thực tế bàn giao và còn trong phạm vi quản lý của PN-072 khi chốt, sau xử lý bản ghi sai.
- `A`: tập kiện nhận đúng bảng kê, bằng phần giao của `E` và `V` trong điều kiện ca này.

Vì ca này không có xuất trả, tách/gộp hoặc nhận lại, có thể tính:

```text
Kiện nhận đúng bảng kê = E ∩ V
Kiện thiếu theo bảng kê = E \ V
Kiện ngoài bảng kê     = V \ E
```

Quan trọng: `V` không phải tập mã khác nhau đọc từ tất cả dòng `NHAN`. Nó đã được kiểm chứng bằng nhận bàn giao, biên bản kiểm đếm và hồ sơ điều chỉnh. Nếu chưa có đủ bằng chứng, phải để trạng thái “chờ xác minh”, không tự đưa mã lạ vào V hoặc tự loại nó khỏi trách nhiệm kho.

### 4.4. Quy tắc thời gian và chốt phiên

Sự kiện của K-07 phát sinh trước `08:40` nhưng lên hệ thống sau đó. Vì vậy hai câu hỏi sau cho kết quả khác nhau mà không mâu thuẫn:

- “Lúc 08:40 hệ thống đã biết gì?” dùng thời gian lên hệ thống để tái dựng báo cáo tạm.
- “Đến lúc chốt, bằng chứng cho thấy đã nhận những gì trong phiên?” xét thời gian phát sinh, hiệu lực nghiệp vụ và bằng chứng đã đối chiếu.

Khi dữ liệu ngoại tuyến đến, hệ thống phải kiểm tra đúng phiên, đúng kiện và quan hệ nghiệp vụ rồi cập nhật kết quả phiên. Không dùng quy tắc “dòng đến sau luôn thắng” để ghi đè trạng thái hàng hóa. Trong ca này, e15 được bổ sung trước giờ chốt và có đối chiếu vật lý nên có thể hoàn thiện kết quả PN-072.

Nếu sự kiện đến sau khi phiên đã khóa, cần luồng đối soát hoặc mở điều chỉnh có thẩm quyền theo quy trình doanh nghiệp. Không âm thầm thay số của một biên bản đã ký. Bản kết quả mới phải chỉ ra kết quả trước đó, thay đổi do sự kiện nào và ai xác nhận.

## 5. Sản phẩm mẫu: Bộ kết quả chốt nhận CK-072

Bộ sản phẩm đầu-cuối gồm bảng đếm theo tầng, phân loại từng dòng, đối chiếu từng kiện, tổng hợp theo vận đơn và giải trình từ báo cáo tạm đến báo cáo chốt. Các đầu ra dưới đây dùng đúng BK-072 v1, BB-072, NL-09 và SC-10; mục 6 chuyển kết luận thành bộ quy tắc và tiêu chí nghiệm thu có thể kiểm thử.

### 5.1. Đếm đúng từng tầng

| Chỉ tiêu | Kết quả | Ý nghĩa |
|---|---:|---|
| Tổng dòng nhật ký | 18 | Bao gồm nhận, kiểm tra, hủy và các lần gửi lại |
| Dòng mang thao tác NHAN | 15 | Chưa loại trùng gửi và chưa xét sai thao tác |
| Sự kiện NHAN khác nhau trước xét hiệu lực | 13 | Loại hai bản gửi lại: L12 và L17 |
| Mã kiện khác nhau trong các dòng NHAN | 9 | K-01 đến K-07, K-09, K-10; đây vẫn chưa phải thực nhận |
| Kiện thực nhận đúng bảng kê khi chốt | **7** | K-01 đến K-07 |
| Kiện ngoài bảng kê có mặt vật lý | **1** | K-09, đang giữ theo ngoại lệ NL-09 |
| Kiện hiện diện vật lý thuộc phạm vi kiểm đếm PN-072 | **8** | Bảy kiện đúng kế hoạch và một kiện ngoài bảng kê |
| Kiện thiếu theo bảng kê | **1** | K-08 |

Có 16 mã sự kiện khác nhau trên toàn bộ nhật ký: 13 sự kiện NHAN, hai sự kiện KIEM_TRA và một sự kiện HUY_NHAN. Số này chỉ dùng kiểm tra việc phân loại, không phải số lượng kiện.

### 5.2. Dấu vết phân loại nhật ký

| Dòng | Cách xử lý | Tác động số lượng lúc chốt |
|---|---|---|
| L01 | Nhận đầu tiên K-01 | Đóng góp 1 kiện đúng bảng kê |
| L02 | Nhận đầu tiên K-02 | Đóng góp 1 kiện đúng bảng kê |
| L03 | Quét lại K-02, sự kiện khác L02 | Không tăng thêm |
| L04 | Nhận K-03 | Đóng góp 1 kiện đúng bảng kê |
| L05 | Nhận K-04 | Đóng góp 1 kiện đúng bảng kê |
| L06 | Kiểm tra K-04 | Không tạo nhận mới |
| L07 | Nhận K-05 | Đóng góp 1 kiện đúng bảng kê |
| L08 | Nhận nhầm K-10, đã được hủy bởi e16 | Không tính là hàng nhận PN-072 |
| L09 | Nhận K-06 | Đóng góp 1 kiện đúng bảng kê |
| L10 | K-09 được xác minh có mặt nhưng ngoài bảng kê | Không tăng nhận đúng bảng kê; ghi 1 kiện ngoại lệ |
| L11 | Quét lại K-02 trên D2 | Không tăng thêm; đổi thiết bị không tạo kiện mới |
| L12 | Bản gửi lại e07 | Không tạo sự kiện nhận logic mới |
| L13 | Quét lại K-01 sau năm phút | Không tăng thêm |
| L14 | Kiểm tra K-09 | Không tạo nhận mới và không xóa ngoại lệ |
| L15 | Quét lại K-06 | Không tăng thêm |
| L16 | Nhận K-07 ngoại tuyến, đã đồng bộ và được xác minh | Đóng góp 1 kiện đúng bảng kê |
| L17 | Bản gửi lại e15 | Không tạo sự kiện nhận logic mới |
| L18 | Hủy đúng e08 theo SC-10 | Loại hiệu lực nhận nhầm; không phải xuất một kiện có thật khỏi C3 |

Có bốn sự kiện quét lại về mặt nghiệp vụ: e03, e11, e12 và e14. Chúng khác hai dòng gửi lại cùng sự kiện là L12 và L17. Nếu chỉ lọc trùng theo `event_id`, vẫn còn dư số lượng do các lần quét lại mang mã sự kiện mới.

Không được suy rằng mọi thao tác HUY_NHAN đều là “trừ một kiện khỏi tồn vật lý”. Trong ca K-10, đó là điều chỉnh một bản ghi sai; không hề có một kiện K-10 rời C3. Nếu thực tế có hàng đã nhận rồi được bàn giao ra, phải ghi đúng nghiệp vụ xuất/bàn giao và trách nhiệm giữ hàng tương ứng.

### 5.3. Bảng đối chiếu theo kiện

| Kiện | Thuộc BK-072 v1 | Có trong BB-072 | Kết luận lúc 08:45 | Tính vào nhận đúng bảng kê |
|---|---|---|---|---:|
| K-01 | Có | Có | Đã nhận, các lần quét lại không tăng số lượng | 1 |
| K-02 | Có | Có | Đã nhận, gồm quét lại trên hai thiết bị | 1 |
| K-03 | Có | Có | Đã nhận | 1 |
| K-04 | Có | Có | Đã nhận; kiểm tra không phải nhận thêm | 1 |
| K-05 | Có | Có | Đã nhận; gửi lại e07 không tăng số lượng | 1 |
| K-06 | Có | Có | Đã nhận; quét lại không tăng số lượng | 1 |
| K-07 | Có | Có | Đã nhận; chứng cứ ngoại tuyến đã được đồng bộ | 1 |
| K-08 | Có | Không | Thiếu so với bảng kê, cần theo dõi trách nhiệm chênh lệch | 0 |
| K-09 | Không | Có | Hàng ngoài bảng kê, giữ theo NL-09 | 0 |
| K-10 | Không | Không | Quét nhầm làn, nhận sai đã hủy theo SC-10 | 0 |

Các tập hợp cuối cùng:

```text
E = {K-01, K-02, K-03, K-04, K-05, K-06, K-07, K-08}
V = {K-01, K-02, K-03, K-04, K-05, K-06, K-07, K-09}
A = {K-01, K-02, K-03, K-04, K-05, K-06, K-07}

Thiếu:           {K-08}
Ngoài bảng kê:   {K-09}
Quét nhầm loại:  {K-10}
```

Kiểm tra chéo số học:

- Kế hoạch `8 = 7 nhận đúng + 1 thiếu`.
- Hiện diện vật lý `8 = 7 nhận đúng + 1 ngoài bảng kê`.
- Kế hoạch và hiện diện cùng bằng tám, nhưng **không có nghĩa nhận đủ đúng tám kiện**.

Không lấy “một dư trừ một thiếu bằng không” để đóng hết chênh lệch. K-08 vẫn chưa rõ vị trí trong lần bàn giao này, còn K-09 vẫn có chủ thể và chuyến vận chuyển đúng cần được xử lý.

### 5.4. Kết quả theo vận đơn

| Vận đơn | Kế hoạch | Nhận đúng | Thiếu | Kết luận nhận tại HN-C |
|---|---:|---:|---:|---|
| VD-901 | 3 | 3 | 0 | Nhận đủ các kiện của vận đơn trong phiên |
| VD-902 | 2 | 2 | 0 | Nhận đủ các kiện của vận đơn trong phiên |
| VD-903 | 1 | 1 | 0 | Nhận đủ các kiện của vận đơn trong phiên |
| VD-904 | 2 | 1 | 1 | Nhận một phần, thiếu K-08 |
| **Tổng** | **8** | **7** | **1** | **Không được đánh dấu toàn bộ đã nhận đủ** |

“Nhận đủ tại kho HN-C” không đồng nghĩa “đã giao thành công cho khách”. K-09 không được tự gán thêm vào VD-904 để đủ hai kiện. Không tạo lần giao hay xác nhận thu COD từ nhật ký nhận kho này; không có bằng chứng giao hàng hoặc bảng kê thu hộ để làm căn cứ.

### 5.5. Báo cáo tạm lúc 08:40

Tại thời điểm này, hệ thống chưa nhận e15 của K-07 và chưa có quyết định hủy e08. Theo dữ liệu đã lên máy chủ:

- Có sáu kiện thuộc bảng kê đã có dấu vết NHAN: K-01 đến K-06.
- K-07 và K-08 chưa có nhận trên máy chủ, nên là hai kiện cần xác minh, chưa phải hai kết luận mất hàng.
- K-09 và K-10 là hai mã ngoài bảng kê đang chờ xác minh. Chỉ nhật ký không đủ để biết mã nào là hàng có thật và mã nào là quét nhầm.
- Chưa thể kết luận số kiện hiện diện vật lý cuối cùng. Đặc biệt, D2 còn dữ liệu chưa đồng bộ.

Một mô tả phù hợp là: “Tạm ghi nhận 6/8 kiện thuộc bảng kê; 2 kiện chưa thấy nhận trên hệ thống; 2 mã ngoài bảng kê cần đối chiếu; phiên chưa chốt.”

Khi chốt lúc 08:45, kết quả là 7/8, thiếu K-08, một kiện ngoài bảng kê là K-09. Phần giải thích thay đổi phải chỉ ra e15 đến muộn cho K-07, e16 hủy nhận nhầm K-10, cùng BB-072 và NL-09 xác nhận hàng hiện diện. Không sửa lại báo cáo tạm thành “08:40 đã biết có bảy kiện” nếu thời điểm đó máy chủ thực tế mới biết sáu.

### 5.6. Vì sao chọn cách thiết kế này?

1. **Tách nhận dạng sự kiện khỏi đếm kiện:** L12 không tạo sự kiện mới, còn L03 là sự kiện mới nhưng không tạo thêm lần nhận. Hai lớp quy tắc giải quyết hai dạng trùng khác nhau và vẫn giữ được dấu vết thao tác của nhân viên.
2. **Đối chiếu theo mã kiện trước khi tổng hợp vận đơn:** VD-904 còn thiếu K-08 dù tổng hiện diện bằng kế hoạch. Thiết kế này tránh chốt đủ nhầm và giữ đúng trách nhiệm đối với K-09 đang ở khu ngoại lệ.
3. **Giữ hai trục thời gian và phiên bản kết quả:** báo cáo 08:40 phản ánh thông tin máy chủ biết lúc đó; báo cáo 08:45 bổ sung bằng chứng đến sau. Nhờ vậy người vận hành giải thích được thay đổi mà không phải sửa ngược lịch sử.
4. **Phân biệt điều chỉnh bản ghi với dịch chuyển hàng:** e16 đảo hiệu lực e08 theo SC-10 chứ không tạo xuất kho giả. Hồ sơ giữ hàng K-09 vẫn tồn tại đến khi có bàn giao ra thực tế.

**Biên cần khóa bằng quy tắc:** nếu một sự kiện đến sau khi PN-072 đã khóa, hoặc cùng định danh nguồn nhưng khác mã kiện, không tự cộng vào kết quả đã ký. Đưa vào đối soát, liên kết bằng chứng và người có thẩm quyền; chỉ phát hành phiên bản điều chỉnh khi có quyết định, đồng thời giữ nguyên phiên bản trước để tra cứu.

## 6. Chuyển kết quả thành quy tắc nghiệp vụ kiểm thử được

Các quy tắc sau áp dụng cho mô hình ca thực hành; khi triển khai cần thống nhất người chịu trách nhiệm và quyền phê duyệt tương ứng với quy trình thực tế.

| Mã | Quy tắc | Tác động vận hành cần bảo đảm |
|---|---|---|
| Q1 | Một sự kiện nguồn hợp lệ gửi lại với cùng định danh và nội dung không tạo đóng góp số lượng mới | Mất kết nối và thao tác thử gửi lại không làm phình số nhận |
| Q2 | Một kiện chỉ đóng góp một lần nhận trong cùng phạm vi bàn giao hợp lệ | Quét lại hoặc đổi máy quét không làm tăng số kiện |
| Q3 | KIEM_TRA không tạo nhận mới | Nhân viên được kiểm tra hàng mà không làm sai số nhận |
| Q4 | Hủy nhận phải tham chiếu sự kiện đích, có lý do và phê duyệt theo quyền | Điều chỉnh được sai thao tác nhưng còn truy vết, không xóa hàng vật lý bằng một nút hủy |
| Q5 | Mã ngoài bảng kê đi vào hàng chờ đối chiếu; hiện diện thật phải có hồ sơ giữ hàng ngoại lệ | Không biến mã lạ thành kiện đúng kế hoạch, cũng không bỏ quên hàng đang giữ |
| Q6 | Chốt phiên phải xử lý dữ liệu chưa đồng bộ và đối chiếu bằng chứng theo quy định | Không chốt thiếu chỉ vì mạng chậm; cũng không dùng lời báo miệng thay bằng chứng |
| Q7 | Số thiếu được xác định theo từng mã kiện trên đúng phiên bản bảng kê | Một kiện ngoài kế hoạch không bù cho một kiện kế hoạch vắng mặt |
| Q8 | Trạng thái tổng hợp theo vận đơn phải phản ánh mức nhận của các kiện con | Một kiện VD-904 đã nhận không kéo cả vận đơn sang “nhận đủ” |

### Ví dụ tiêu chí nghiệm thu

**Gửi lại cùng sự kiện**

```text
Cho trước: e07 của K-05 đã được xử lý trong PN-072.
Khi: máy chủ nhận lại L12 có cùng định danh và nội dung nghiệp vụ.
Thì: số kiện nhận đúng bảng kê không đổi; chỉ có một sự kiện nhận logic e07;
     cả hai lần máy chủ tiếp nhận vẫn truy vết được.
```

**Quét lại bằng thiết bị khác**

```text
Cho trước: K-02 đã được nhận hợp lệ bằng e02 trong PN-072.
Khi: D2 gửi e11 cho cùng kiện, cùng phiên và không có bàn giao mới.
Thì: K-02 vẫn chỉ đóng góp một kiện; e11 được lưu là quét lại,
     không bị mô tả sai thành bản truyền lại của e02.
```

**Quét nhầm và điều chỉnh đúng bản ghi**

```text
Cho trước: e08 ghi nhầm K-10 vào PN-072; SC-10 xác nhận không có bàn giao.
Khi: e16 hủy e08 được người có thẩm quyền duyệt.
Thì: K-10 không nằm trong kết quả nhận cuối;
     e08, e16, lý do và người duyệt vẫn truy vết được;
     hệ thống không ghi một lần xuất kho vật lý giả cho K-10.
```

**Dữ liệu đến muộn nhưng trước khi chốt**

```text
Cho trước: báo cáo tạm 08:40 có 6 kiện đúng bảng kê và phiên chưa chốt.
Khi: e15 của K-07 lên hệ thống lúc 08:42:10, được kiểm tra đúng phiên
     và đối chiếu với BB-072 trước khi chốt.
Thì: kết quả chốt có 7 kiện đúng bảng kê;
     L17 gửi lại e15 không nâng lên 8;
     báo cáo tạm vẫn tái dựng được đúng dữ liệu đã biết lúc 08:40.
```

**Có dư và thiếu đồng thời**

```text
Cho trước: BB-072 có K-09 nhưng không có K-08; BK-072 v1 yêu cầu K-08.
Khi: lập đối chiếu chốt PN-072.
Thì: báo cáo có 7 nhận đúng, 1 thiếu K-08, 1 ngoài bảng kê K-09;
     không kết luận đủ chỉ vì tổng kiểm đếm và tổng kế hoạch đều bằng 8;
     K-09 có hồ sơ ngoại lệ và người chịu trách nhiệm giữ hàng.
```

**Nhận hợp lệ ở điểm trung chuyển tiếp theo**

```text
Cho trước: K-01 đã được nhận trong PN-072 tại HN-C.
Khi: sau một lần bàn giao hợp lệ, K-01 được nhận ở điểm khác trong phiên mới.
Thì: hệ thống xét lần nhận mới theo phạm vi bàn giao mới,
     không loại chỉ vì mã K-01 đã từng xuất hiện trong lịch sử.
```

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đếm dòng NHAN và báo nhận 15 kiện | Lẫn quét lại, truyền lại và nhận sai; có thể chốt vượt số hàng thật | Tách dòng thô, sự kiện logic rồi đối chiếu kiện. Với CK-072, 15 dòng NHAN không thay thế kết quả 7 kiện nhận đúng |
| Chỉ đếm event_id và báo 13 kiện | Khử gửi lại chưa loại nhiều thao tác nhận cho cùng kiện | Giữ e03, e11 là sự kiện riêng nhưng gắn cùng đóng góp nhận của K-02 trong PN-072 |
| Lấy 9 mã kiện khác nhau trong NHAN làm thực nhận | Tập mã còn có K-10 quét nhầm và K-09 ngoài kế hoạch | Kiểm tra hủy e08 bằng e16, rồi tách 7 nhận đúng và 1 ngoài bảng kê có hàng thật |
| Lọc mã thuộc bảng kê rồi bỏ toàn bộ mã lạ | Có thể ra đúng chỉ tiêu nhận đúng nhưng làm rơi trách nhiệm với hàng ngoài bảng kê | Giữ K-09 trong danh sách ngoại lệ NL-09, có người giữ hàng; không đưa vào số nhận đúng BK-072 |
| Loại trùng theo cửa sổ vài giây hoặc trên toàn lịch sử | Bỏ sót quét lại xa thời gian, đồng thời chặn nhầm nhận ở kho sau | Xét cùng kiện trong đúng phạm vi bàn giao. L13 sau năm phút vẫn là quét lại; phiên tại kho sau được xét riêng |
| Lấy dòng đến sau làm trạng thái cuối | Thứ tự truyền không phản ánh thứ tự bàn giao hoặc hiệu lực hủy | Dùng tham chiếu hủy, thời điểm phát sinh và bằng chứng. e15 bổ sung cho PN-072 chứ không tùy tiện ghi đè trạng thái mới hơn |
| Sửa bảng kê cho khớp tổng hàng đang có hoặc bù dư với thiếu | Mất căn cứ truy tìm K-08 và nguồn gốc K-09 | Giữ BK-072 v1; báo riêng thiếu K-08 và ngoài bảng kê K-09, chỉ đổi bảng kê qua quy trình được duyệt |
| Kết luận thất lạc ngay từ số liệu chưa đồng bộ | Nhầm chậm truyền dữ liệu với thiếu hàng thực tế | Lúc 08:40 ghi chưa thấy nhận, kiểm tra hàng đợi D2 và đối chiếu hiện trường trước khi kết luận chênh lệch |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và không cộng dồn số liệu với CK-072. Mỗi mã kiện là một đơn vị vật lý riêng; không có tách/gộp, trả hàng hoặc nhận lại trong cùng phiên, trừ lần bàn giao sang điểm khác được nêu ở bài 4. Các dữ kiện đều giả định cho hàng hóa thông thường.

### Bài 1. Tách gửi lại và quét lại

**Đầu vào:** PN-A phải nhận A-01, A-02, A-03. Nhật ký đã đồng bộ đầy đủ trước khi chốt:

| Dòng | Thiết bị nguồn | event_id | Kiện | Thao tác |
|---|---|---|---|---|
| A1 | M1 | a1 | A-01 | NHAN |
| A2 | M1 | a2 | A-02 | NHAN |
| A3 | M1 | a2 | A-02 | NHAN |
| A4 | M2 | b1 | A-02 | NHAN |
| A5 | M1 | a3 | A-03 | KIEM_TRA |

A3 là bản gửi lại đúng nội dung A2. A4 là thao tác quét lại cùng lần nhận. Biên bản chốt xác nhận chỉ A-01 và A-02 được bàn giao; A-03 chưa tới kho.

**Đầu ra:** nêu số dòng NHAN, số sự kiện NHAN logic, danh sách truyền lại/quét lại; tính nhận đúng và thiếu theo mã kiện. Giải thích vì sao A5 không chứng minh đã nhận A-03.

### Bài 2. Hàng ngoài bảng kê khác với quét nhầm

**Đầu vào:** PN-B có bảng kê B-01, B-02. Nhật ký có u1 nhận B-01, u2 nhận B-09, u3 nhận B-08 và u4 hủy đúng u3. Quyết định u4 đã được phê duyệt vì B-08 bị quét nhầm tại làn khác và chưa từng được bàn giao cho PN-B. Biên bản chốt xác nhận hiện diện B-01, B-09; B-09 thuộc chuyến khác, đang được thủ kho giữ theo hồ sơ NL-B09. Không có bản gửi lại hoặc hàng đợi chưa đồng bộ.

**Đầu ra:** lập bảng bốn dòng cho B-01, B-02, B-08, B-09 với kết luận, đóng góp số nhận đúng và trách nhiệm cần theo dõi. Nêu tổng kế hoạch, nhận đúng, thiếu, ngoài bảng kê và hiện diện vật lý; kết luận có được chốt nhận đủ không.

### Bài 3. Dữ liệu đến sau khi kết quả đã khóa

**Đầu vào:** PN-C phải nhận C-01, C-02, C-03. Sự kiện c1 nhận C-01 phát sinh 09:00, lên máy chủ 09:00:01. Sự kiện c2 nhận C-02 phát sinh 09:01 nhưng lên máy chủ 09:12:00; bản gửi lại cùng nội dung đến lúc 09:12:02. Không có sự kiện C-03. Báo cáo tạm được lập 09:05. Phiên bản kết quả v1 đã bị khóa lúc 09:10 với 1 kiện nhận đúng. Đối chiếu hiện trường BB-C lúc 09:13 xác nhận C-01, C-02 đã được bàn giao trong PN-C; C-03 chưa đến. Quy trình doanh nghiệp yêu cầu người phụ trách duyệt và phát hành phiên bản điều chỉnh khi bổ sung bằng chứng sau khóa.

**Đầu ra:** viết một câu báo cáo tạm 09:05; nêu cách xử lý c2 lúc 09:12 khi chưa được duyệt; tính kết quả v2 nếu điều chỉnh được duyệt theo BB-C. Viết hai tiêu chí nghiệm thu kiểm tra giữ lịch sử và bản gửi lại.

### Bài 4. Thiết kế quy tắc khi xung đột định danh và đổi điểm nhận

**Đầu vào:** VD-D có hai kiện D-01, D-02, phải nhận tại điểm N trong PN-D. Các dữ kiện sau thuộc cùng hồ sơ này:

- h1 từ máy M nhận D-01, có bằng chứng bàn giao hợp lệ; bản gửi lại h1 giữ nguyên nội dung.
- h3 là thao tác quét lại D-01 trong PN-D, không có bàn giao mới xen giữa.
- Máy M gửi h2 mang D-02, sau đó cũng gửi h2 nhưng mang D-09. Chưa có bằng chứng độc lập cho hai mã này tại lúc phát hiện xung đột.
- Người phụ trách sau đó xác minh D-02 được bàn giao trong PN-D, D-09 không được bàn giao; một hồ sơ điều chỉnh được duyệt liên kết hai bản h2 và bằng chứng nhận D-02. Bản ghi thô không bị sửa đè.
- Ngày kế tiếp, D-01 được bàn giao hợp lệ từ N đến điểm P và được nhận trong PN-E. Có chứng từ giao và nhận tại hai điểm; không có nhận D-02 tại P trong dữ kiện này.

**Đầu ra:** lập bảng quyết định cho năm trường hợp: gửi lại h1, quét lại h3, h2 xung đột chưa xác minh, điều chỉnh h2 được duyệt và nhận D-01 tại PN-E. Ghi số nhận đúng của PN-D cùng trạng thái VD-D trước/sau xử lý h2; ghi số nhận được xác minh của PN-E. Viết ít nhất năm tiêu chí nghiệm thu bao phủ năm trường hợp, có số lượng và dấu vết kiểm tra được.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Có 4 dòng NHAN và 3 sự kiện NHAN logic: a1, a2, b1. A3 gửi lại a2 nên không tạo sự kiện mới; b1 là sự kiện khác nhưng quét lại A-02 trong cùng lần nhận, không tăng số kiện. Nhận đúng là 2 kiện A-01, A-02; thiếu 1 kiện A-03. a3 chỉ là KIEM_TRA và biên bản xác nhận A-03 chưa bàn giao, nên không tạo bằng chứng nhận hợp lệ.

### Bài 2

| Kiện | Kết luận | Nhận đúng | Theo dõi |
|---|---|---:|---|
| B-01 | Có trong kế hoạch và hiện diện | 1 | Nhận hợp lệ qua u1 và biên bản |
| B-02 | Có trong kế hoạch, chưa bàn giao | 0 | Chênh lệch thiếu B-02 cần xác minh trách nhiệm |
| B-08 | Nhận nhầm đã hủy, không có hàng tại PN-B | 0 | Giữ u3, u4, lý do và người duyệt; không tạo xuất kho giả |
| B-09 | Hàng thật ngoài bảng kê | 0 | Giữ theo NL-B09 và thủ kho đang chịu trách nhiệm |

Kế hoạch 2 = nhận đúng 1 + thiếu 1. Hiện diện vật lý 2 = nhận đúng 1 + ngoài bảng kê 1. Không chốt đủ: B-09 không thay B-02 dù hai tổng cùng bằng 2.

### Bài 3

- Báo cáo tạm: “09:05 hệ thống ghi nhận 1/3 kiện đúng bảng kê là C-01; chưa thấy nhận C-02 và C-03 trên máy chủ, cần xác minh dữ liệu ngoại tuyến và hiện trường.” Không gọi hai kiện này là mất hàng chỉ từ báo cáo tạm.
- Lúc 09:12, giữ c2 và lần gửi lại trong hồ sơ đến muộn; chuyển đối soát theo quy trình sau khóa, chưa âm thầm sửa v1. BB-C bổ sung lúc 09:13 và phê duyệt sau đó mới là căn cứ phát hành v2.
- Nếu được duyệt, v2 có 2/3 kiện nhận đúng C-01, C-02; thiếu C-03; hiện diện vật lý 2; ngoài bảng kê 0. c2 không bị tính hai lần vì hai lần truyền cùng định danh và nội dung.
- Tiêu chí 1: Cho trước v1 đã khóa ở mức 1; khi điều chỉnh theo c2 và BB-C được duyệt; thì v2 bằng 2, v1 vẫn tra cứu được bằng 1, có liên kết phiên bản, sự kiện, bằng chứng và người duyệt. Điều này bảo toàn việc hệ thống đã biết gì ở từng thời điểm.
- Tiêu chí 2: Cho trước c2 đã được liên kết vào hồ sơ đối soát; khi nhận lại lúc 09:12:02; thì hồ sơ vẫn chỉ có một sự kiện c2, v1 giữ mức 1 khi chưa được duyệt và cả hai lần tiếp nhận được lưu. Sau khi điều chỉnh được duyệt, v2 là 2 chứ không phải 3; bản gửi lại không tạo thêm quyền sửa phiên hoặc thêm kiện.

### Bài 4

| Trường hợp | Quyết định nghiệp vụ | Đóng góp số lượng và dấu vết |
|---|---|---|
| Gửi lại h1 cùng nội dung | Liên kết bản truyền lại | D-01 vẫn đóng góp 1 cho PN-D; giữ hai lần tiếp nhận |
| h3 quét lại cùng lần nhận | Lưu thao tác riêng, gắn với đóng góp nhận đã có | PN-D không tăng; giữ quan hệ h3 với D-01 và phạm vi PN-D |
| h2 đổi mã kiện trong cùng định danh nguồn | Treo xung đột, không chọn dòng đầu/cuối làm kết luận | Chỉ xác minh được 1/2 kiện PN-D là D-01; D-02 chờ xác minh, VD-D chưa được chốt nhận đủ |
| Điều chỉnh h2 được duyệt | Ghi kết luận nhận D-02 từ hồ sơ điều chỉnh và bằng chứng | PN-D thành 2/2, VD-D nhận đủ tại N; hai bản h2, lý do và người duyệt vẫn truy vết được; D-09 không tạo hàng nhận |
| D-01 nhận tại PN-E ở P | Xét lần bàn giao mới, không khử theo lịch sử toàn cục | PN-E xác minh được 1 kiện D-01; việc đó không biến thành nhận D-02 tại P và không cộng lại vào PN-D |

Năm tiêu chí nghiệm thu có thể viết:

1. Cho trước h1 đã xử lý ở PN-D; khi h1 cùng nội dung được gửi lại; thì số nhận đúng vẫn là 1 trước xử lý h2, chỉ một sự kiện logic h1 nhưng đủ hai dấu vết tiếp nhận.
2. Cho trước D-01 đã nhận; khi h3 đến trong cùng PN-D, không có bàn giao mới; thì D-01 đóng góp 1, h3 vẫn là sự kiện quét lại riêng, không bị gọi là bản truyền lại h1.
3. Cho trước hai bản h2 từ cùng nguồn M khác mã kiện và chưa có bằng chứng độc lập; khi đối chiếu; thì không bản nào tự tạo đóng góp mới, số nhận đúng đã xác minh vẫn là 1, VD-D chưa nhận đủ và có hồ sơ xung đột liên kết cả hai bản.
4. Cho trước xung đột h2; khi hồ sơ điều chỉnh nhận D-02 được duyệt; thì PN-D tăng đúng từ 1 lên 2, VD-D nhận đủ tại N, D-09 không được tính và không sửa đè hai bản gốc. Kết luận dựa trên bằng chứng mới, không dựa vào thứ tự truyền.
5. Cho trước D-01 đã nhận tại N và có bàn giao hợp lệ tới P; khi nhận D-01 trong PN-E; thì PN-E ghi nhận 1 kiện, giữ liên kết chứng từ giao/nhận, số của PN-D không đổi. Không gán VD-D nhận đủ tại P vì chưa có dữ kiện nhận D-02 ở P.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khử trùng theo event_id chưa đủ để xác định số kiện nhận đúng?
2. Khi tổng hiện diện vật lý bằng tổng kế hoạch, điều kiện nào còn phải kiểm tra trước khi kết luận nhận đủ?
3. Vì sao HUY_NHAN không mặc nhiên làm giảm một kiện đang được kho giữ?
4. Hai câu hỏi “máy chủ đã biết gì lúc lập báo cáo?” và “nghiệp vụ xảy ra lúc nào?” cần dùng mốc thời gian nào? Vì sao không lấy dòng đến sau luôn thắng?
5. Vì sao khóa theo mã kiện trên toàn lịch sử có thể làm sai kết quả ở kho trung chuyển tiếp theo?
6. Có thể dùng trạng thái nhận đủ tại kho để xác nhận giao thành công cho khách hoặc đã thu COD không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Các thao tác quét lại một kiện có thể có event_id khác nhau, và một sự kiện nhận còn có thể bị hủy hợp lệ. Cần xét thêm phạm vi bàn giao, kiện và hiệu lực nghiệp vụ, rồi đối chiếu bảng kê cùng bằng chứng.
2. Phải khớp từng mã kiện với đúng phiên bản bảng kê và hiệu lực nhận. Một kiện ngoài bảng kê có thể làm tổng bằng kế hoạch dù vẫn thiếu một kiện bắt buộc; dư và thiếu không tự bù nhau.
3. Hủy nhận sửa hiệu lực của một sự kiện đích. Với quét nhầm không có bàn giao, không có hàng thật rời kho; nếu hàng thật được chuyển ra, cần nghiệp vụ bàn giao ra và trách nhiệm giữ hàng phù hợp, không suy từ lệnh hủy.
4. Câu thứ nhất dùng thời điểm máy chủ tiếp nhận để tái dựng dữ liệu đã biết; câu thứ hai dùng thời điểm phát sinh đã được kiểm chứng và quan hệ nghiệp vụ. Mạng chậm có thể đảo thứ tự tiếp nhận nên bản đến sau chưa chắc là trạng thái mới hơn hoặc hợp lệ hơn.
5. Cùng kiện đi qua nhiều điểm có các lần bàn giao riêng. Khử trùng toàn cục sẽ chặn nhận hợp lệ tại điểm sau; cần phạm vi phiên/lần bàn giao và điểm nhận, không chỉ mã kiện.
6. Không. Nhận tại kho chỉ chứng minh chặng bàn giao tại kho theo bằng chứng tương ứng; giao khách cần bằng chứng giao hàng, thu COD cần hồ sơ thu hộ và đối soát tiền. Không được tự tạo các nghiệp vụ này từ nhật ký nhận kho.

</details>

## Checklist nghiệm thu

- [ ] Chốt rõ đơn vị đếm là kiện và phân biệt với đơn hàng, vận đơn, lần giao khách hàng.
- [ ] Cố định đúng phiên nhận, điểm nhận và phiên bản bảng kê làm căn cứ đối chiếu.
- [ ] Phân loại đủ NHAN, KIEM_TRA, HUY_NHAN; không cộng kiểm tra thành nhận mới.
- [ ] Nhận diện bản gửi lại bằng định danh nguồn ổn định cùng nội dung; nội dung mâu thuẫn được đưa vào xác minh.
- [ ] Các sự kiện quét lại cùng kiện trong một lần bàn giao chỉ tạo một đóng góp số lượng, kể cả đổi thiết bị hoặc cách xa thời gian.
- [ ] Mọi hủy nhận truy được sự kiện đích, lý do và phê duyệt; không tự sinh xuất hàng vật lý.
- [ ] Lập riêng các danh sách nhận đúng, thiếu, ngoài bảng kê và quét nhầm; mỗi mã có bằng chứng hoặc trạng thái chờ xác minh rõ ràng.
- [ ] Kiểm tra cả hai đẳng thức: kế hoạch = nhận đúng + thiếu; hiện diện = nhận đúng + ngoài bảng kê trong phạm vi ca không có xuất trả.
- [ ] Kiểm tra hàng đợi ngoại tuyến và mốc tiếp nhận; báo cáo tạm tái dựng được, điều chỉnh sau khóa có phiên bản cùng người duyệt.
- [ ] Trạng thái từng vận đơn phản ánh các kiện con; một phần không bị ghi thành nhận đủ hoặc giao khách thành công.
- [ ] Hàng ngoài bảng kê có người chịu trách nhiệm giữ và hồ sơ xử lý; không bị xóa chỉ vì không thuộc kế hoạch.
- [ ] Tiêu chí nghiệm thu thử cả nhận ở điểm kế tiếp; không suy ra lần giao khách hàng hoặc thu COD khi chưa có bằng chứng tương ứng.

## Ghi nhớ

Kết luận cần bàn giao của bài không chỉ là “7 kiện”. Kết luận đầy đủ là: **PN-072 nhận đúng 7/8 kiện theo BK-072 v1; thiếu K-08; có thêm K-09 đang giữ theo ngoại lệ; K-10 là quét nhầm đã hủy, không phải hàng thực nhận. Tổng hiện diện vật lý trong phạm vi kiểm đếm là 8 kiện.** Mỗi phần của kết luận đều phải lần ngược được tới mã kiện, sự kiện và bằng chứng bàn giao tương ứng.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ chuẩn hóa định danh và cách diễn giải sự kiện; không tự quy định số kiện của CK-072 hay thay thế quy trình phê duyệt doanh nghiệp. Liên kết tới cổng chính thức khi không chỉ định một phiên bản tài liệu; tra cứu theo đúng tên chuẩn được nêu.

1. [GS1 General Specifications](https://www.gs1.org/): tra cứu nguyên tắc mã nhận dạng, mã vạch và SSCC cho đơn vị logistics; dùng để làm rõ mã đang nhận diện đối tượng nào, không mặc định mọi mã quét là một kiện riêng.
2. [GS1 EPCIS Standard](https://www.gs1.org/standards/epcis): tra cứu mô hình dữ liệu sự kiện, định danh sự kiện, thời gian xảy ra/ghi nhận và cơ chế khai báo sai sót; dùng để thảo luận dấu vết chuỗi bàn giao và điều chỉnh thay vì xóa lịch sử.
3. [GS1 Core Business Vocabulary (CBV)](https://www.gs1.org/): tra cứu bộ từ vựng bước nghiệp vụ, trạng thái và địa điểm đi kèm EPCIS; dùng để thống nhất ý nghĩa nhận hàng, kiểm tra và dịch chuyển trước khi ánh xạ trạng thái nội bộ.
