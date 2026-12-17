# Đối chiếu sản lượng đầu vào, đầu ra và hàng còn trong khu khai thác

> **Trọng tâm bài học:** Đối chiếu đầu vào, đầu ra và tồn tại hub theo cùng ranh giới trách nhiệm, mã kiện và thời điểm chốt, không lấy số lần quét làm sản lượng. **Nguyên tắc cốt lõi:** Chỉ ghi biến động khi đủ bằng chứng chuyển trách nhiệm; kiểm tra cả danh tính kiện và tổng số, đồng thời giữ dấu vết dữ liệu trễ, quét lặp và ngoại lệ chưa xác minh.

## Mục tiêu học tập

- Phân biệt số bản tin, số lần chuyển trách nhiệm, số kiện duy nhất và tồn tại một thời điểm.
- Tính tồn sổ cuối kỳ từ tồn đầu, nhập, xuất và điều chỉnh hợp lệ trong cùng phạm vi.
- Đối chiếu danh sách kiện để tách kiện khớp, chưa tìm thấy và có thực tế chưa khớp sổ.
- Thiết kế quy tắc xử lý quét trùng, bàn giao một phần, nhập lại, mất kết nối và sự kiện sai thứ tự.
- Viết báo cáo đối chiếu và tiêu chí nghiệm thu có thể truy ngược đến sự kiện, bảng kê và người xử lý.

## Bối cảnh nghiệp vụ

Một ca chia chọn có thể quét hàng chục nghìn lần nhưng số lần quét không phải số kiện đã nhận hoặc đã xuất. Một kiện được quét tại cửa nhận, băng chuyền, ô chia, vị trí đóng bao và cửa xuất vẫn chỉ là một kiện đang đi qua hub. Ngược lại, một kiện xuất đi rồi được bàn giao ngược về hub tạo ra hai lần dịch chuyển qua ranh giới trách nhiệm, không phải một bản ghi trùng.

Đối chiếu sản lượng nhằm trả lời đồng thời ba câu hỏi:

- Trong kỳ, hub thực sự nhận và bàn giao đi bao nhiêu kiện?
- Tại thời điểm chốt, hub còn chịu trách nhiệm với những kiện nào, chúng nằm ở đâu?
- Phần chênh lệch đến từ sự kiện dữ liệu, chứng từ bàn giao hay việc không tìm thấy hàng thực tế?

Bài học xét hàng hóa thông thường trong một hub chia chọn. Các số liệu và mã kiện bên dưới là dữ liệu giả định phục vụ phân tích nghiệp vụ, không phải định mức áp dụng chung cho mọi mạng lưới vận chuyển.

## 1. Chốt phạm vi trước khi chốt con số

### 1.1. Chọn đúng ranh giới quản lý

Một báo cáo phải nêu rõ hub, khu vực, kỳ đối chiếu và thời điểm dữ liệu được biết đến. Ví dụ:

> Hub H01, toàn bộ khu khai thác đã nhận trách nhiệm, ca 06:00–14:00 ngày D, múi giờ UTC+7. Tồn đầu kỳ là trạng thái ngay trước 06:00; sự kiện trong kỳ có thời điểm nghiệp vụ từ 06:00 trở đi và trước 14:00. Tồn cuối kỳ là trạng thái ngay trước 14:00. Báo cáo được lập với dữ liệu nhận đến 14:15.

Quy ước khoảng thời gian nửa kín `[06:00, 14:00)` làm cho sự kiện đúng 14:00 thuộc kỳ tiếp theo. Nếu doanh nghiệp dùng quy ước khác, phải thể hiện nhất quán trên cả sổ sự kiện, chứng từ và ảnh chụp tồn. Không được dùng tồn lúc 14:10 so trực tiếp với biến động chỉ tính đến 14:00.

Ranh giới quản lý không nhất thiết trùng với cửa vật lý. Cần thống nhất khi nào trách nhiệm được nhận hoặc chuyển giao:

| Tình huống | Xử lý trong sổ tồn của hub H01 |
|---|---|
| Hàng đã được bên nhận của hub xác nhận tiếp nhận theo quy tắc bàn giao | Tăng đầu vào của H01 |
| Kiện đi qua ô chia hoặc chuyển từ khu nhận sang khu đóng bao trong cùng phạm vi | Không tăng đầu vào, không tăng đầu ra toàn hub |
| Kiện đã quét xếp xe nhưng còn chờ xác nhận bàn giao | Chưa giảm tồn chỉ vì có lần quét xếp xe |
| Kiện đã được bàn giao ra theo bằng chứng hợp lệ và quy tắc trách nhiệm đã thống nhất | Tăng đầu ra, giảm tồn H01 |
| Kiện bị giữ do hư hỏng, sai tuyến hoặc thiếu nhãn | Vẫn thuộc tồn nếu hub còn chịu trách nhiệm |
| Kiện đã xuất, sau đó được nhận lại từ chặng sau | Ghi một lần xuất và một lần nhập lại, có liên kết hai lần bàn giao |

Nếu hàng mới dỡ xuống đang ở khu chờ kiểm đếm và chưa thuộc sổ trách nhiệm được chọn, phải theo dõi riêng “hàng hiện diện nhưng chờ nhận trách nhiệm”. Khi kiểm đếm toàn bộ mặt bằng, tách nhóm đó ra để so cùng phạm vi. Không gọi chúng là tồn thừa chỉ vì chúng có mặt trong tòa nhà nhưng chưa nằm trong sổ đã nhận.

### 1.2. Một sự kiện có thể tác động khác nhau theo cấp báo cáo

Chuyển 30 kiện từ khu chia chọn A sang khu chờ xuất B:

- Với A: giảm 30 kiện.
- Với B: tăng 30 kiện.
- Với toàn H01: không đổi.

Sổ khu vực cần mã giao dịch chuyển nội bộ chung để hai phía đối chiếu. Nếu cộng nhập khu B vào đầu vào toàn hub, sản lượng hub bị đếm hai lần. Khi tổng hợp toàn hub, phải loại các luồng chuyển nội bộ tương ứng, không chỉ cộng tất cả dòng “nhập” và “xuất” của từng khu.

## 2. Chọn đơn vị đối chiếu: kiện, không phải đơn hoặc số lượt quét

### 2.1. Phân biệt các đối tượng

| Đối tượng | Ý nghĩa đối với đối chiếu tại hub |
|---|---|
| Đơn hàng | Yêu cầu thương mại; có thể được đóng thành nhiều kiện, không nhất thiết đi cùng một lượt |
| Kiện hàng | Đơn vị vật lý được nhận diện để khai thác và bàn giao; thường là đơn vị đếm chính của bài toán này |
| Vận đơn | Chứng từ hoặc đối tượng quản lý vận chuyển; quan hệ với đơn và kiện phụ thuộc mô hình doanh nghiệp, không mặc định luôn là một-một |
| Bao, lồng, pallet hoặc thùng chứa | Đơn vị gom chứa nhiều kiện; cần danh sách thành viên và phiên bản danh sách để quy đổi về kiện |
| Lần giao | Một lần thử thực hiện giao nhận ở chặng giao; nhiều lần giao của cùng kiện không tạo nhiều kiện tồn tại hub |
| Sự kiện quét | Một quan sát hoặc thao tác; chỉ làm biến động sản lượng khi thỏa quy tắc nghiệp vụ tương ứng |

Ví dụ, đơn DH01 gồm ba kiện K01, K02, K03. K01 và K02 vào H01 trong ca sáng, K03 còn ở điểm lấy hàng. Đầu vào H01 là hai kiện, không phải một đơn hoặc ba kiện. Khi chỉ K01 được bàn giao ra, đầu ra là một kiện; không được đánh dấu cả đơn đã qua hub rồi suy ra cả ba kiện đã xuất.

BA cần xác nhận khóa nhận diện kiện có ổn định qua đổi nhãn hay không. Nếu thay tem từ K01 sang K01-M, hệ thống phải biết đó là cùng một vật thể, tránh phát sinh một kiện thiếu và một kiện thừa giả. Nếu thực sự tách hoặc gộp các đơn vị vật lý, phải có nghiệp vụ chuyển đổi, liên kết trước-sau và quy tắc cân bằng riêng; không thể xử lý như quét lại nhãn.

### 2.2. Đếm bao không được thay thế tùy tiện cho đếm kiện

Bao B01 có danh sách chốt gồm 40 kiện. Một lần quét bao được phép đại diện cho 40 kiện chỉ khi quy trình chấp nhận kiểu bằng chứng đó, danh sách thành viên xác định được và tình trạng niêm phong đáp ứng quy định. Không cộng “1 bao + 40 kiện” thành 41 đơn vị sản lượng.

Nếu bao được mở để rút hai kiện trước khi xuất, cần phiên bản danh sách mới hoặc chứng từ điều chỉnh thành viên. Dùng danh sách ban đầu để ghi nhận 40 kiện đã xuất trong khi chỉ có 38 kiện được bàn giao là lỗi nghiệp vụ, dù mã bao được quét thành công.

Có thể báo cáo đồng thời số kiện, số bao và khối lượng, nhưng từng chỉ tiêu có đơn vị riêng. Khối lượng gần khớp không chứng minh danh sách kiện đã khớp; hai kiện khác nhau có thể có cùng khối lượng.

## 3. Phương trình cân bằng và ý nghĩa của chênh lệch

Với một phạm vi, một đơn vị đếm và một kỳ đã thống nhất:

```text
Tồn sổ cuối kỳ
  = Tồn sổ đầu kỳ
  + Nhập đã xác nhận trong kỳ
  - Xuất đã xác nhận trong kỳ
  + Điều chỉnh tăng được duyệt
  - Điều chỉnh giảm được duyệt

Chênh lệch ròng
  = Số kiện thực tế tại thời điểm chốt - Tồn sổ cuối kỳ
```

Trong đó:

- **Tồn đầu kỳ** là tập kiện còn thuộc trách nhiệm hub ở mốc đầu kỳ, không phải tổng số kiện đã từng đi qua hub.
- **Nhập trong kỳ** gồm các lần nhận hợp lệ từ ngoài phạm vi, kể cả nhận lại hàng đã xuất nếu thực sự có bàn giao ngược.
- **Xuất trong kỳ** gồm các lần chuyển trách nhiệm hợp lệ ra ngoài phạm vi, không chỉ các trạng thái “sẵn sàng xuất” hoặc “đã lên kế hoạch”.
- **Điều chỉnh** phải có căn cứ, người duyệt, lý do và liên kết hồ sơ. Không dùng điều chỉnh để làm báo cáo tự khớp.

Một kiện có thể nhập, xuất rồi nhập lại trong cùng ca. Khi đó, luồng của kiện này là nhập hai lần, xuất một lần và cuối ca còn một kiện. Do đó:

- Báo cáo **số lần nhận/xuất qua ranh giới** cộng các dịch chuyển hợp lệ.
- Báo cáo **số kiện duy nhất được xử lý** đếm mã kiện phân biệt trong tập đã nêu.
- Báo cáo **tồn tại một thời điểm** đếm mỗi kiện hiện hữu trong phạm vi đúng một lần.

Ba chỉ tiêu khác nhau này phải có tên khác nhau. Không đưa `COUNT(DISTINCT mã_kiện)` cho toàn bộ lịch sử trong ngày vào phương trình thay cho số lần nhập nếu có tái nhập.

### Không chỉ kiểm tra tổng ròng

Gọi `S` là tập kiện có trong sổ cuối kỳ và `P` là tập kiện kiểm đếm thực tế đã chuẩn hóa mã:

```text
Khớp đúng danh tính:       S giao P
Có trong sổ, chưa tìm thấy: S trừ P
Có thực tế, chưa có trong sổ: P trừ S
```

Nếu sổ có 100 kiện và kiểm thực tế cũng có 100 kiện, vẫn có thể thiếu K10 và xuất hiện thêm K99 không thuộc sổ. Tổng ròng bằng 0 không có nghĩa là không có sai lệch.

Trong báo cáo, nên dùng “chưa tìm thấy theo kiểm đếm” trước khi có kết luận mất hàng. Tương tự, “có thực tế nhưng chưa khớp sổ” không tự động đồng nghĩa với được phép nhận thêm hàng vào sổ.

## 4. Dữ liệu tối thiểu để truy vết một con số

Một dòng “đã nhận 492 kiện” chỉ có giá trị vận hành khi mở ra được danh sách kiện và bằng chứng hình thành số đó.

### 4.1. Các lớp dữ liệu cần liên kết

| Lớp dữ liệu | Nội dung cần có | Câu hỏi được trả lời |
|---|---|---|
| Nhật ký quét/sự kiện | Mã sự kiện, mã kiện, thao tác, hub/khu, thiết bị, người thực hiện, thời điểm nghiệp vụ và thời điểm hệ thống nhận | Ai ghi nhận điều gì, ở đâu, lúc nào? |
| Biên bản và bảng kê bàn giao | Mã bàn giao, bên giao/nhận, danh sách dự kiến, danh sách thực nhận, xác nhận, phần thiếu/thừa và trạng thái chứng từ | Trách nhiệm đã chuyển với những kiện nào? |
| Danh sách bao/lồng | Mã vật chứa, các mã kiện thành viên, phiên bản, thời điểm chốt/mở lại | Một lần quét vật chứa đại diện cho tập kiện nào? |
| Sổ trách nhiệm tại mốc chốt | Mã kiện, lần lưu tại hub, trạng thái, vị trí, chứng từ nhận/xuất liên quan | Kiện đang được tính ở đâu và vì sao? |
| Kiểm đếm thực tế | Phiên kiểm đếm, mã kiện/vật chứa, vị trí, thời điểm, người kiểm, kết quả xác minh | Có tìm được hàng trong phạm vi không? |
| Hồ sơ ngoại lệ/điều chỉnh | Loại sai lệch, bằng chứng, người xử lý, phê duyệt và liên kết sự kiện gốc | Chênh lệch được giải quyết bằng căn cứ nào? |

Hai mốc thời gian có vai trò khác nhau:

- `event_time`: thời điểm nghiệp vụ được xác nhận là đã xảy ra.
- `received_at`: thời điểm nền tảng nhận được sự kiện.

Nên có thêm số thứ tự cục bộ của thiết bị khi thiết bị hỗ trợ làm việc mất kết nối, cùng mã lần gửi hoặc mã sự kiện ổn định để nhận biết gửi lại. Chúng hỗ trợ khôi phục trình tự nhưng không thay thế bằng chứng bàn giao.

Một mã “lần lưu tại hub” hoặc khóa tương đương giúp phân biệt chuyến đi đầu tiên với lần nhập lại của cùng kiện. Nếu không tách được các chu kỳ này, một lượt quét lặp có thể bị hiểu nhầm thành nhập lại, hoặc nhập lại thật lại bị loại là trùng.

### 4.2. Lưu sự kiện gốc, tách kết quả được công nhận

Không nên sửa đè lịch sử chỉ để trạng thái hiện tại nhìn hợp lý. Có thể giữ:

1. Dữ liệu gốc đã nhận.
2. Kết quả chuẩn hóa và quy đổi về kiện.
3. Quyết định công nhận, loại trùng hoặc chờ xác minh cho từng sự kiện.
4. Biến động tồn và chứng từ giải thích biến động.

Nếu một sự kiện được sửa, lưu liên kết sự kiện bị thay thế hoặc bị hủy và lý do. Báo cáo phải truy được phiên bản đã dùng, thay vì âm thầm đổi con số của ca đã chốt.

Bằng chứng giao hàng ở chặng cuối hoặc bảng kê COD có thể hỗ trợ phát hiện bất thường của hành trình, nhưng không tự thay thế bằng chứng nhận/xuất tại hub. Ví dụ, cập nhật “giao thành công” đến sai thứ tự không được tự động xóa một kiện khỏi tồn H01 nếu chưa xác minh được lần bàn giao ra tương ứng. Đối chiếu tiền COD có đơn vị và phạm vi riêng, không cộng bù chênh lệch tiền vào chênh lệch kiện.

## 5. Chuẩn hóa sự kiện trước khi cộng sản lượng

### 5.1. Phân biệt gửi lại, quét lặp và dịch chuyển thật

- **Gửi lại cùng sự kiện:** thiết bị không nhận phản hồi nên gửi lại cùng mã sự kiện. Hệ thống chỉ công nhận biến động một lần, dù nhận nhiều bản tin.
- **Quét lặp cùng thao tác:** có nhiều mã sự kiện khác nhau nhưng cùng kiện, cùng lần lưu và cùng nghiệp vụ đã hoàn tất. Giữ lịch sử thao tác, không tạo thêm lần nhập/xuất nếu không có chuyển giao mới.
- **Nhập lại thực sự:** kiện đã có lần xuất hợp lệ, sau đó có bàn giao nhận lại hợp lệ. Phải ghi tăng tồn một lần cho lần nhận mới.

Không đặt quy tắc “mỗi mã kiện chỉ được nhập một lần mỗi ngày”. Cũng không dùng riêng khoảng cách vài giây giữa hai lần quét để kết luận trùng. Cần xét mã nghiệp vụ, lần bàn giao, lần lưu, nguồn gửi và bằng chứng liên quan.

### 5.2. Không lấy thứ tự bản tin đến làm thứ tự nghiệp vụ

Giả sử H01 nhận bản tin xuất lúc 10:05 nhưng bản tin nhập tương ứng chỉ đồng bộ lên lúc 10:12. Nếu thời điểm nghiệp vụ nhập là 09:30 và có bằng chứng hợp lệ, trình tự nghiệp vụ vẫn có thể đúng. Hệ thống cần:

- Giữ bản tin xuất ở trạng thái có cảnh báo hoặc chờ xác minh theo quy tắc, không tự tạo một lần nhập giả.
- Khi dữ liệu nhập đến, ghép đúng lần lưu và tính lại kết quả trong kỳ bị ảnh hưởng.
- Nếu thời điểm, vị trí hoặc chứng từ vẫn mâu thuẫn, chuyển ngoại lệ cho người có trách nhiệm, không tự hợp thức hóa theo thời gian thiết bị.

Thiết bị đặt sai giờ có thể tạo thứ tự giả. Vì vậy, `event_time` cần được kiểm tra cùng số thứ tự thiết bị, thời gian máy chủ và bằng chứng nghiệp vụ; không chấp nhận vô điều kiện mọi thời điểm do máy quét gửi lên.

### 5.3. Mất kết nối tạo ra hai cách nhìn báo cáo

Một kiện được tiếp nhận thực tế lúc 13:58 nhưng sự kiện hợp lệ đến nền tảng lúc 14:12:

- Báo cáo ca lập lúc 14:05 chưa biết sự kiện này, phải thể hiện mức độ hoàn tất đồng bộ hoặc trạng thái tạm tính.
- Báo cáo ca được cập nhật với dữ liệu đến 14:15 có thể đưa kiện vào đầu vào ca trước nếu bằng chứng xác nhận thời điểm 13:58 và chính sách chốt sổ cho phép.
- Không đẩy kiện sang đầu vào ca sau chỉ vì bản tin đến sau 14:00, trừ khi báo cáo đó được định nghĩa là thống kê theo thời điểm tiếp nhận dữ liệu, không phải theo thời điểm nghiệp vụ.

Nếu kỳ đã khóa, áp dụng quy trình mở lại hoặc ghi nhận điều chỉnh hồi tố theo chính sách của doanh nghiệp. Luôn giữ mốc dữ liệu, phiên bản báo cáo và lý do thay đổi. Không sửa tồn đầu kỳ sau mà không nối lại được với tồn cuối kỳ trước.

## 6. Quy trình đối chiếu ba chiều tại cuối ca

Sơ đồ dưới đây tách luồng dữ liệu khỏi quyết định điều chỉnh, để một con số lệch không tự biến thành thay đổi trách nhiệm:

```mermaid
flowchart TD
    A["Chốt hub, phạm vi, kỳ và mốc dữ liệu"] --> B["Chuẩn hóa mã kiện, sự kiện và lần lưu"]
    B --> C["Đối chiếu chứng từ và xác nhận bàn giao"]
    C --> D["Lập sổ cuối kỳ từ biến động được công nhận"]
    A --> E["Kiểm đếm và quy đổi về cùng mốc chốt"]
    D --> F["So danh tính kiện và tổng số"]
    E --> F
    F --> G{"Đủ bằng chứng khớp?"}
    G -->|Có| H["Chốt báo cáo có phiên bản và danh sách kiện"]
    G -->|Không| I["Mở ngoại lệ, giao người xử lý và giữ trạng thái chờ"]
    I --> J["Xác minh căn cứ, quyền duyệt và kỳ bị ảnh hưởng"]
    J --> K["Ghi sửa hoặc điều chỉnh có tham chiếu nếu được duyệt"]
    K --> D
    I --> H
```

Nhánh từ ngoại lệ đến báo cáo cho phép công bố kết quả còn chờ xác minh, không có nghĩa ngoại lệ đã đóng. Nếu chưa đủ điều kiện chốt chính thức, báo cáo phải ghi rõ là tạm tính và liệt kê dữ liệu còn thiếu.

### Bước 1: Cố định phạm vi và ảnh chụp dữ liệu

Ghi lại mã hub/khu, kỳ, đơn vị, mốc dữ liệu nhận đến, phiên bản báo cáo và danh sách thiết bị chưa đồng bộ. Nếu vẫn có luồng hàng chạy trong lúc kiểm đếm, cần quy tắc đánh dấu kiện đã kiểm và nhật ký dịch chuyển từ thời điểm kiểm đến mốc chốt. Phương án khác là tạm ngừng dịch chuyển ở khu đang kiểm theo kế hoạch vận hành.

Một vòng kiểm từ 13:40 đến 14:20 không tự nhiên là ảnh chụp tồn lúc 14:00. Phải quy đổi các dịch chuyển trong khoảng đó hoặc công bố đúng thời điểm mà kết quả đại diện.

### Bước 2: Lập sổ nhập/xuất từ các sự kiện được công nhận

Chuẩn hóa mã kiện, loại gửi lại, phân loại quét lặp, gắn chứng từ và lần lưu. Tách riêng:

- Bản tin gốc đã nhận.
- Số quan sát hợp lệ sau xử lý trùng.
- Số lần nhận/xuất được công nhận.
- Số kiện duy nhất và số kiện đang chờ xác minh.

Chỉ lớp thứ ba dùng trực tiếp cho biến động trong phương trình. Các lớp còn lại giúp giải thích vì sao số lần quét lớn hơn số lần chuyển trách nhiệm.

### Bước 3: So với chứng từ bàn giao

Đối chiếu theo mã bàn giao và mã kiện, không chỉ theo tổng chuyến xe:

- Dự kiến giao bao nhiêu kiện?
- Đã quét xếp/đóng bao bao nhiêu kiện?
- Bên nhận đã công nhận nhận bao nhiêu kiện?
- Những kiện còn lại thuộc trách nhiệm ai và đang nằm ở đâu?

Khi chỉ bàn giao được một phần bảng kê, ghi nhận phần được xác nhận, giữ phần chưa bàn giao trong tồn thích hợp và lập ngoại lệ. Không buộc toàn bộ bảng kê chỉ có hai trạng thái “chưa xuất” hoặc “đã xuất hết” nếu vận hành cho phép xuất một phần.

### Bước 4: So sổ cuối kỳ với kiểm đếm thực tế

Kiểm tra danh tính ở cấp kiện. Khi kiểm theo bao/lồng, chỉ mở rộng ra danh sách kiện nếu bằng chứng niêm phong và danh sách thành viên đủ điều kiện; nếu không, phải kiểm chi tiết theo quy trình.

Đầu ra tối thiểu gồm tập khớp, tập chưa tìm thấy, tập có thực tế chưa khớp sổ và tập chưa thể xác minh. Đếm một kiện tại hai vị trí là xung đột cần xử lý, không phải hai kiện tồn.

### Bước 5: Khoanh nguyên nhân và người xử lý

| Dấu hiệu | Hướng kiểm tra trước | Vai trò xử lý thường phù hợp |
|---|---|---|
| Có sự kiện nhưng không có chứng từ nhận tương ứng | Nguồn quét, mã bàn giao, điều kiện công nhận sự kiện | Giám sát nhận hàng, người quản lý dữ liệu khai thác |
| Bảng kê đã đóng nhưng kiện vẫn còn ở ô chờ xuất | Xác nhận nhận thực tế, phần bàn giao thiếu, phiên bản bảng kê | Giám sát xuất hàng |
| Sổ có kiện nhưng kiểm không thấy | Vị trí cuối, bao chứa, lần chuyển khu, biên bản bàn giao và lượt kiểm lại | Trưởng ca và người phụ trách khu |
| Có kiện thực tế nhưng không có trong sổ | Tem cũ/mới, hub nhận trách nhiệm, bản tin chưa đồng bộ, hàng chờ nhận | Giám sát khu nhận, bộ phận kiểm soát |
| Nhiều kiện lệch tại cùng một mốc giờ/thiết bị | Đồng bộ, sai giờ, lỗi gửi lặp, sự kiện bị treo | Vận hành phối hợp bộ phận hệ thống |

Tên vai trò và thời hạn xử lý phải theo tổ chức thực tế. BA cần làm rõ ai được xác minh, ai được duyệt điều chỉnh và ai được mở lại kỳ, không mặc định người thực hiện kiểm đếm có tất cả các quyền đó.

### Bước 6: Chốt kết quả có thể truy vết

Báo cáo chốt phải giữ được số đã xác nhận, số còn chờ và danh sách ngoại lệ chưa đóng. Nếu chênh lệch chưa có đủ căn cứ, để mở ngoại lệ và xác định trách nhiệm tiếp tục xử lý. Không đổi trạng thái kiện thành “mất”, “đã xuất” hoặc “đã hoàn” chỉ để tồn cuối bằng số kiểm.

## 7. Sản phẩm mẫu: đối chiếu ca H01 từ dữ liệu đến hồ sơ xử lý

### 7.1. Dữ kiện của ca H01

Ca giả định từ 06:00 đến trước 14:00, toàn bộ số liệu đã quy về cùng phạm vi trách nhiệm và mốc chốt. Không có điều chỉnh tăng/giảm được duyệt trong ca.

| Thành phần | Dữ kiện đã xác minh |
|---|---:|
| Tồn sổ đầu kỳ | 120 kiện |
| Bản tin quét nhận trong ca | 500 bản tin |
| Trong đó gửi lại/quét lặp không tạo lần nhận mới | 8 bản tin |
| Lần nhận hợp lệ còn lại | 492 lần, gồm 480 nhận mới và 12 nhận lại từ chặng sau |
| Bản tin quét xếp xuất | 452 bản tin |
| Trong đó bản tin lặp | 10 bản tin |
| Kiện có quét xếp xuất không lặp | 442 kiện |
| Kiện được xác nhận bàn giao ra | 440 kiện |
| Hai kiện còn lại | Được giữ lại tại khu chờ xuất; chưa chuyển trách nhiệm |
| Kiểm đếm thực tế trong phạm vi tại mốc chốt | 171 kiện |

Để ví dụ không bị lẫn với tái lưu nhiều lần, 492 lần nhận thuộc 492 kiện khác nhau và không trùng 120 kiện tồn đầu kỳ. Các lần xuất là những kiện thuộc tập đã có tại H01. Trong 12 kiện nhận lại, lần xuất trước đó xảy ra trước ca hoặc từ một phạm vi khác; không cộng thêm một lần xuất trong ca nếu không có nghiệp vụ đó.

Danh sách dự kiến xuất có hai bảng kê: bảng kê A dự kiến và nhận đủ 250 kiện; bảng kê B dự kiến 192 kiện nhưng xác nhận nhận 190 kiện. Tổng dự kiến là 442, tổng thực bàn giao là 440. Hai kiện bị giữ lại vẫn nằm trong tồn H01.

### 7.2. Tính đúng biến động tồn

```text
Nhập được công nhận = 500 - 8 = 492
Xuất được công nhận = 452 - 10 - 2 = 440

Tồn sổ cuối kỳ = 120 + 492 - 440 = 172 kiện
Chênh lệch ròng = 171 - 172 = -1 kiện
```

Nếu dùng số quét xếp xuất không lặp là 442 thay cho số bàn giao 440, hệ thống sẽ tính tồn 170 và thấy thực tế 171, rồi báo thừa một kiện. Kết luận đó sai hướng vì đã giảm tồn cho hai kiện chưa xuất.

Nếu dùng nguyên số bản tin nhận và xuất, kết quả còn sai hơn: `120 + 500 - 452 = 168`. So với 171 thực tế, báo cáo sẽ thể hiện thừa ba kiện. Đây là lý do phải giải thích được từng lớp “bản tin”, “thao tác” và “dịch chuyển được công nhận”.

### 7.3. So tổng chưa đủ để kết luận thiếu một kiện

Sau chuẩn hóa mã, đối chiếu danh sách phát hiện:

- 170 kiện vừa có trong sổ, vừa được tìm thấy thực tế.
- Hai kiện K111 và K112 có trong sổ nhưng chưa tìm thấy.
- Một kiện X901 có thực tế nhưng chưa khớp sổ H01.

Như vậy:

```text
Sổ:      170 khớp + 2 chưa tìm thấy = 172
Thực tế: 170 khớp + 1 chưa khớp sổ = 171
```

Có ba trường hợp phải xác minh, không phải chỉ một trường hợp. Không được dùng X901 bù cho K111 hoặc K112.

Trong 171 kiện kiểm được, nhóm vị trí/trạng thái quản lý được gán loại trừ nhau như sau:

| Nhóm kiểm đếm | Số kiện |
|---|---:|
| Chờ phân tuyến hoặc đóng bao | 95 |
| Đã đóng bao/chờ xuất, gồm cả hai kiện chưa được bàn giao | 63 |
| Giữ do hư hỏng hoặc kiểm tra khác | 10 |
| Chờ xác minh nhãn/hồ sơ, gồm X901 | 3 |
| **Tổng thực tế** | **171** |

Các nhóm trên chỉ là cách chia tập thực tế, không phải các khoản cộng thêm ngoài tồn. “Hàng ngoại lệ” cũng phải có vị trí, người giữ và lý do; không được loại khỏi kiểm đếm vì chưa có tuyến đi tiếp.

### 7.4. Kết luận được phép đưa ra

Tại mốc chốt đã chọn, sổ trách nhiệm là 172 kiện, kiểm thực tế ghi nhận 171 kiện; hai kiện trong sổ chưa tìm thấy và một kiện thực tế chưa khớp sổ. Hai kiện quét xếp xuất nhưng chưa bàn giao vẫn thuộc tồn. Chưa đủ căn cứ ghi giảm mất hàng hoặc ghi tăng cho X901.

Hồ sơ xử lý cần tra vị trí cuối, danh sách bao, các lần chuyển khu và chứng từ liên quan cho K111/K112; kiểm mã định danh, đầu vào và khả năng đồng bộ trễ của X901. Nếu tìm được nguyên nhân, cập nhật bằng nghiệp vụ có căn cứ và lưu phiên bản báo cáo mới, không chỉnh trực tiếp số tổng 172 thành 171.

### 7.5. Sản phẩm đầu ra hoàn chỉnh của ca H01

Mẫu báo cáo dưới đây là kết quả bàn giao phân tích cho trưởng ca, không phải lệnh tự điều chỉnh tồn. Chọn phiên bản V1 với dữ liệu nhận đến 14:15 ngày D; mọi số kiểm đếm đã quy về ngay trước 14:00.

| Trường báo cáo | Giá trị và căn cứ |
|---|---|
| Phạm vi | H01, toàn khu đã nhận trách nhiệm, đơn vị kiện, UTC+7 |
| Kỳ và phiên bản | Ngày D, khoảng từ 06:00 đến trước 14:00; dữ liệu đến 14:15; V1 |
| Tồn đầu / nhập / xuất / điều chỉnh | 120 / 492 / 440 / 0; nhập và xuất là số lần chuyển trách nhiệm hợp lệ |
| Tồn sổ / thực tế / chênh lệch ròng | 172 / 171 / −1 kiện |
| Tập khớp danh tính | 170 kiện; hai kiện chưa bàn giao thuộc nhóm tồn này, không được tính xuất |
| Ngoại lệ chưa tìm thấy | K111, K112; trưởng ca phối hợp phụ trách khu kiểm vị trí cuối, chuyển khu và bao chứa |
| Ngoại lệ hiện diện chưa khớp sổ | X901; giám sát nhận xác minh tem, bàn giao đầu vào và dữ liệu chưa đồng bộ |
| Bàn giao một phần | A: 250/250; B: 190/192; hai kiện còn lại được giữ tại khu chờ xuất, trách nhiệm H01 |
| Trạng thái kết luận | Đã lập đối chiếu V1, còn ba hồ sơ danh tính chờ xác minh; chưa kết luận mất hàng, chưa tăng/giảm tồn |
| Căn cứ đóng hồ sơ | Bổ sung bằng chứng và quyết định xử lý từng mã; sửa số liệu phải truy được lý do, người duyệt và phiên bản mới |

Tiêu chí nghiệm thu gắn với sản phẩm:

1. **Cho trước** 500 bản tin nhận có tám bản tin không tạo lần nhận mới, **khi** lập biến động, **thì** nhập bằng 492 và truy được tám bản tin bị loại khỏi phép cộng, không xóa bản gốc.
2. **Cho trước** bảng kê B dự kiến 192 nhưng xác nhận 190, **khi** tính đầu ra, **thì** chỉ ghi 190 cho B; tổng đầu ra 440, hai mã chưa bàn giao còn trong danh sách tồn và có vị trí chờ xuất.
3. **Cho trước** sổ 172 và kiểm 171 có 170 mã khớp, **khi** đối chiếu, **thì** mở riêng K111, K112 và X901; không chỉ tạo một hồ sơ thiếu ròng một kiện.
4. **Cho trước** chưa đủ căn cứ về X901, **khi** trưởng ca xem V1, **thì** thấy kiện này ở tập hiện diện chưa khớp sổ, không tự tăng nhập và không dùng kết quả COD hay trạng thái giao thành công để hợp thức hóa.

### 7.6. Ba lựa chọn thiết kế và nhánh biên

- **Lấy chuyển trách nhiệm làm căn cứ biến động:** phân biệt 442 kiện quét xếp với 440 kiện đã bàn giao. Thiết kế này giữ đúng hai kiện còn ở hub thay vì tạo tồn thừa giả khi kiểm đếm.
- **Đối chiếu theo tập danh tính bên cạnh tổng:** lưu riêng tập khớp, thiếu và chưa khớp sổ, vì chênh lệch ròng −1 che khuất ba trường hợp cần xử lý khác nhau.
- **Gắn con số với phiên bản và bằng chứng:** chốt kỳ, mốc dữ liệu 14:15, danh sách kiện và hồ sơ ngoại lệ cùng nhau để người duyệt kiểm tra lại được kết luận V1.

**Nhánh biên độc lập để kiểm thiết kế:** giả sử sau V1 mới nhận được bản tin của X901, có bằng chứng hợp lệ chứng minh hub đã nhận trách nhiệm lúc 13:58 và chưa có lần nhận nào được ghi cho kiện này. Đây là dữ kiện bổ sung giả định, không phải kết luận của V1. Chỉ khi được xác minh và chính sách kỳ cho phép, V2 mới tăng nhập từ 492 lên 493, tồn sổ từ 172 lên 173; kiểm thực tế vẫn 171, tập khớp tăng từ 170 lên 171, còn hai kiện K111/K112 chưa tìm thấy. Như vậy bổ sung nhập trễ có thể làm chênh lệch ròng thành −2 nhưng làm rõ danh tính; không được bác sự kiện chỉ vì con số trông xấu hơn. Nếu kỳ đã khóa hoặc chứng từ không đủ, giữ X901 ở hồ sơ chờ, không tự mở kỳ.

## 8. Chuyển kết quả phân tích thành quy tắc và tiêu chí nghiệm thu

Các tình huống dưới đây giúp kiểm tra hệ thống có phản ánh đúng vận hành, không chỉ hiển thị đúng một tổng số.

| Tình huống kiểm tra | Kết quả cần quan sát |
|---|---|
| Cùng mã sự kiện nhận được gửi ba lần | Chỉ tăng tồn một lần; truy được ba lần nhận bản tin và kết quả loại lặp |
| Cùng kiện được quét nhận hai lần trong cùng lần bàn giao, khác mã sự kiện | Không tăng thành hai kiện; có quy tắc nhận biết thao tác lặp và lưu dấu xử lý |
| Một kiện nhận, xuất rồi nhận lại bằng bàn giao mới | Hai lần nhập, một lần xuất; tồn cuối tăng ròng một kiện nếu đầu kỳ không có kiện đó |
| Bảng kê dự kiến 100 kiện, xác nhận bàn giao 97 | Đầu ra 97; ba kiện còn lại không tự mất khỏi tồn, có danh sách và người chịu trách nhiệm xác minh |
| Quét bao 40 kiện đồng thời nhận thêm 40 bản tin quét con cho cùng lần bàn giao | Công nhận 40 kiện, không phải 80 hoặc 81; truy được quan hệ bao-con |
| Bản tin xuất đến trước bản tin nhập | Không tạo nhập giả hoặc làm sai âm thầm tồn; có chờ xác minh/tái tính theo quy tắc khi đủ bằng chứng |
| Nhận thực tế 13:58, bản tin đến 14:12 | Báo cáo phân biệt mốc nghiệp vụ và mốc dữ liệu; thay đổi kỳ đã chốt phải có phiên bản và xử lý theo quyền |
| Đổi tem cho cùng kiện | Giữ một danh tính vật lý; không phát sinh thiếu/thừa giả giữa tem cũ và tem mới |
| Sổ và kiểm cùng tổng nhưng có một mã khác nhau | Hiển thị cả kiện chưa tìm thấy và kiện chưa khớp sổ, không đánh dấu đối chiếu hoàn tất chỉ theo tổng |
| Hủy xác nhận xuất bị ghi nhầm | Có tham chiếu sự kiện gốc và kiểm tra trách nhiệm thực tế; không vừa xóa lịch sử vừa tạo thêm nhập lại không có thật |

Đối với mỗi loại sự kiện làm thay đổi tồn, đặc tả nghiệp vụ nên trả lời được:

- Điều kiện công nhận là gì, bằng chứng nào bắt buộc và bên nào xác nhận?
- Tác động lên hub nào, khu nào, kiện nào và lần lưu nào?
- Khi gửi lại, đến trễ hoặc sai thứ tự thì xử lý thế nào?
- Khi sửa hoặc hủy, phải đảo tác động nào, tại kỳ nào và ai được duyệt?
- Người vận hành thấy kiện ở danh sách nào trong thời gian chờ xác minh?

Một màn hình hoặc tệp báo cáo hữu ích nên cho phép đi từ tổng số đến danh sách mã kiện, từ mã kiện đến sự kiện và chứng từ. Mỗi ngoại lệ cần có loại sai lệch, hub/khu, vị trí cuối, số ngày hoặc thời gian đang chờ, người phụ trách, bằng chứng còn thiếu và trạng thái xử lý.

Có thể theo dõi các chỉ tiêu như số kiện chưa tìm thấy, số kiện chưa khớp sổ, số bản tin lặp, số sự kiện chờ xác minh và số thiết bị chưa đồng bộ. Nếu biểu diễn bằng tỷ lệ, phải ghi rõ mẫu số. “Tỷ lệ thiếu” tính trên tồn sổ cuối kỳ khác với tính trên tổng kiện được xử lý trong ca. Không dùng một ngưỡng phần trăm nhỏ để tự động bỏ qua việc xác minh các mã kiện cụ thể.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng mọi lần quét nhận/xuất vào sản lượng | Một kiện đi qua nhiều thao tác hoặc thiết bị gửi lại, làm phình cả nhập và xuất | Tách bản tin, thao tác và chuyển trách nhiệm; 500 bản tin nhận trong ca mẫu chỉ tạo 492 lần nhận hợp lệ |
| Đếm mỗi mã kiện tối đa một lần nhập mỗi ngày | Nhầm kiện duy nhất với luồng; bỏ sót nhập lại thực sự sau khi đã xuất | Gắn lần lưu và mã bàn giao; nhận → xuất → nhận lại bằng chứng từ mới được tính hai nhập, một xuất |
| Cho toàn bảng kê đã xuất ngay khi quét xếp xe | Nhầm chuẩn bị xuất với chuyển giao; hàng còn chờ bị xóa khỏi tồn | Ghi thực nhận từng mã; dự kiến 192, nhận 190 thì xuất 190 và giữ hai kiện chưa bàn giao trong tồn |
| Cộng chuyển nội bộ vào đầu vào toàn hub | Trộn phạm vi khu với hub, khiến cùng kiện bị tăng sản lượng lần nữa | Dùng chung mã giao dịch chuyển khu; giảm A, tăng B nhưng tác động toàn hub bằng không |
| Chốt khớp vì tổng sổ bằng tổng kiểm | Thiếu kiện này bị bù bởi kiện lạ khác, dẫn đến bỏ sót trách nhiệm | So tập mã: sổ 95, kiểm 95, khớp 93 phải mở hai thiếu và hai chưa khớp sổ, không đóng đối chiếu |
| Dùng giờ nhận bản tin làm giờ nghiệp vụ rồi sửa đè ca cũ | Mất kết nối hoặc sai thứ tự làm nhập lệch kỳ, mất khả năng giải thích lịch sử | Lưu hai thời điểm, kiểm căn cứ nghiệp vụ, công bố mốc dữ liệu và phiên bản; mở lại/điều chỉnh theo quyền khi kỳ khóa |
| Cộng cả bao và kiện con hoặc dùng danh sách bao cũ | Nhầm đơn vị và phiên bản thành viên, ghi xuất quá số thực bàn giao | Quy về kiện, dùng danh sách đã chốt đúng phiên bản; bao 40 đã rút hai chỉ được đại diện 38 khi hồ sơ đã cập nhật hợp lệ |
| Dùng giao thành công hoặc COD để xóa lệch tồn hub | Trạng thái chặng cuối và tiền thu có phạm vi khác, không chứng minh đúng bàn giao tại hub | Giữ ngoại lệ kiện, xác minh chứng từ nhận/xuất; lập hồ sơ COD riêng và không bù tiền với số kiện |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định của chính từng bài; không cộng thêm số liệu ca H01.

### Bài 1. Tính tồn và kiểm tra danh tính

Một khu khai thác có 80 kiện tồn đầu kỳ. Trong ca có 210 bản tin nhận, trong đó 10 bản tin gửi lại cùng các sự kiện đã có; 200 lần nhận còn lại đều hợp lệ và thuộc 200 kiện khác nhau. Có 190 kiện được quét xếp xuất, nhưng chứng từ xác nhận chỉ bàn giao 185 kiện; năm kiện còn lại được giữ tại khu chờ xuất. Không có điều chỉnh tồn và không có tái nhập trong ca.

Tại cùng mốc chốt, kiểm đếm thấy 95 kiện. Khi so danh sách, 93 kiện khớp với sổ, hai kiện thực tế chưa khớp sổ.

**Yêu cầu đầu ra:** Tính đầu vào, đầu ra, tồn sổ, chênh lệch ròng; xác định số kiện chưa tìm thấy, số kiện hiện diện chưa khớp sổ và tổng hồ sơ danh tính cần xác minh. Viết một câu kết luận vì sao chưa được đóng đối chiếu.

### Bài 2. Phân biệt quét lặp và nhập lại

Hub H02 không có tồn đầu kỳ. Trong cùng ca, toàn bộ mốc thời gian và chứng từ sau đã được xác minh:

| Sự kiện | Dữ kiện |
|---|---|
| E01 lúc 08:10 | Nhận K201 theo BG-IN1; cùng mã E01 được truyền đến hệ thống ba lần |
| E02 lúc 08:11 | Quét nhận lại K201, khác mã sự kiện nhưng vẫn BG-IN1 và cùng lần lưu, không có bàn giao mới |
| E03 lúc 09:20 | Xác nhận bàn giao K201 ra ngoài theo BG-OUT1 |
| E04 lúc 11:10 | Nhận lại K201 từ chặng sau theo BG-IN2 mới, có xác nhận nhận |
| E05 lúc 11:30 | Chuyển K201 từ khu nhận sang khu chờ chia trong H02 |

**Yêu cầu đầu ra:** Lập bảng phân loại E01–E05 với tác động nhập/xuất toàn H02; tính số lần nhập, xuất, số kiện duy nhất đã xử lý và tồn cuối ca. Nêu dữ liệu lịch sử phải giữ để kiểm chứng việc không tính trùng E01/E02.

### Bài 3. Mốc chốt khi mất kết nối

Hub H03 có 12 kiện tồn đầu ca, gồm K303, và không có biến động nào ngoài bảng sau. Ca là khoảng từ 06:00 đến trước 14:00, UTC+7. Các thời điểm nghiệp vụ đều có chứng từ hợp lệ, không có quét trùng.

| Kiện / nghiệp vụ | Thời điểm nghiệp vụ | Thời điểm hệ thống nhận |
|---|---|---|
| K301 nhận vào | 13:57 | 14:12 |
| K302 nhận vào | 14:00 | 14:01 |
| K303 bàn giao ra | 13:59 | 14:02 |

Tại ngay trước 14:00, kiểm thực tế đúng phạm vi là 12 kiện. Báo cáo V1 được lập lúc 14:05; báo cáo V2 được xem xét lúc 14:15. Chính sách giả định cho phép trưởng ca xác minh và phát hành lại trước khi khóa kỳ.

**Yêu cầu đầu ra:** Tính nhập, xuất, tồn sổ và chênh lệch tại V1 và V2; chỉ rõ kiện thuộc ca sau. Nêu trạng thái báo cáo V1, điều kiện phát hành V2 và cách nối tồn cuối ca với tồn đầu ca sau. Nếu kỳ đã khóa, chỉ ra điều không được tự làm.

### Bài 4. Thiết kế báo cáo đối chiếu có bàn giao một phần

Hub H04 có bảy kiện tồn đầu kỳ. Trong ca đã nhận trách nhiệm với bốn kiện mới A, B, C, D, mỗi kiện đúng một lần. C và D nằm trong bao BL05 có danh sách chốt, niêm phong hợp lệ; một quét bao được phép đại diện cho đúng C, D. Hệ thống đồng thời nhận thêm quét con C, D cho cùng lần bàn giao đó. Hai kiện chuyển khu nội bộ không vượt ranh giới H04. Không có tái nhập, điều chỉnh hoặc dữ liệu trễ.

Bảng kê xuất dự kiến A, B, C; bên nhận chỉ xác nhận A, C. B còn tại ô chờ xuất. Kiểm thực tế đúng mốc thấy chín kiện, trong đó tám kiện khớp sổ và một kiện X401 chưa khớp sổ. Chưa có căn cứ xác minh X401.

**Yêu cầu đầu ra:** Soạn một bảng quy tắc cho quét bao/con, chuyển khu và xuất một phần; tính nhập, xuất, tồn sổ, chênh lệch và các tập ngoại lệ. Viết bốn tiêu chí nghiệm thu dạng Cho trước–Khi–Thì, bao gồm điều kiện không được tự điều chỉnh và yêu cầu truy vết đến chứng từ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài thực hành 1–4</summary>

1. **Bài 1:** Nhập = 210 − 10 = 200; xuất = 185; tồn sổ = 80 + 200 − 185 = 95; chênh lệch = 95 − 95 = 0. Sổ có 95 − 93 = hai kiện chưa tìm thấy; thực tế có 95 − 93 = hai kiện chưa khớp sổ, nên có bốn hồ sơ danh tính. Năm kiện chỉ quét xếp xuất vẫn ở tồn. Chưa thể đóng đối chiếu vì bằng tổng không chứng minh đúng các mã kiện và trách nhiệm.

2. **Bài 2:** Phân loại tác động toàn H02:

   | Sự kiện | Nhập | Xuất | Giải thích |
   |---|---:|---:|---|
   | E01 được truyền ba lần | 1 | 0 | Một nghiệp vụ nhận BG-IN1, ba lần nhận cùng bản tin không tạo ba lần nhập |
   | E02 | 0 | 0 | Quét lặp trong BG-IN1 và cùng lần lưu, không có chuyển giao mới |
   | E03 | 0 | 1 | BG-OUT1 xác nhận chuyển trách nhiệm ra ngoài |
   | E04 | 1 | 0 | BG-IN2 xác nhận nhận lại sau xuất, tạo lần lưu mới |
   | E05 | 0 | 0 | Chỉ chuyển khu nội bộ, không vượt ranh giới H02 |

   Kết quả hai lần nhập, một lần xuất, một kiện duy nhất, tồn cuối = 0 + 2 − 1 = một kiện. Giữ các bản tin gốc, mã sự kiện, mã bàn giao, thời điểm, lần lưu, liên kết nhận lại và quyết định loại lặp để chứng minh vì sao E01/E02 không làm tăng thêm tồn.

3. **Bài 3:** V1 đã biết xuất K303 nhưng chưa biết nhập K301: nhập 0, xuất 1, tồn sổ 11, chênh lệch 12 − 11 = +1. V1 là tạm tính, cần ghi mốc dữ liệu 14:05 và phần đồng bộ chưa hoàn tất; chưa kết luận thừa hàng. V2 có bằng chứng nhận K301 lúc 13:57: nhập 1, xuất 1, tồn sổ 12, chênh lệch 0. K302 đúng 14:00 thuộc ca sau theo khoảng nửa kín, không tính vào ca này dù đã biết tại V1. Phát hành V2 sau xác minh, giữ V1 cùng lý do thay đổi; tồn đầu ca sau phải liên kết tồn cuối V2 là 12, rồi mới cộng nhận K302 ở ca sau, không tính hai lần. Nếu kỳ đã khóa, không tự sửa số hoặc mở lại; chuyển theo quy trình phê duyệt/mở kỳ hay điều chỉnh hồi tố đã thống nhất.

4. **Bài 4:** Bộ quy tắc và báo cáo có thể trình bày như sau:

   | Điều kiện | Quyết định | Căn cứ kiểm chứng |
   |---|---|---|
   | Quét BL05 và quét C, D cho cùng lần bàn giao | Chỉ ghi nhận C, D một lần mỗi kiện; nhập toàn ca là bốn, không phải sáu hoặc bảy | Danh sách BL05 đúng phiên bản, niêm phong và mã bàn giao |
   | Chuyển khu trong H04 | Không tăng nhập/xuất toàn hub; chỉ đổi tồn khu | Giao dịch chuyển khu chung hai phía |
   | Xuất dự kiến A, B, C nhưng chỉ xác nhận A, C | Xuất hai; B vẫn thuộc tồn tại ô chờ xuất | Danh sách bên nhận xác nhận từng mã |
   | X401 hiện diện chưa có căn cứ | Giữ hồ sơ ngoại lệ, không tự ghi nhập hoặc bù cho mã thiếu | Kết quả kiểm đếm, tem và hồ sơ nhận đang xác minh |

   Nhập = 4; xuất = 2; tồn sổ = 7 + 4 − 2 = 9; thực tế = 9; chênh lệch ròng = 0. Có tám kiện khớp, một kiện trong sổ chưa tìm thấy và một kiện X401 hiện diện chưa khớp sổ: tổng hai hồ sơ, không phải không có sai lệch. B thuộc tập khớp và vẫn ở khu chờ xuất theo dữ kiện, không thể là kiện thiếu.

   - **Tiêu chí 1:** Cho trước BL05 đại diện C, D và các quét con cùng bàn giao, khi tổng hợp nhận, thì C, D chỉ tạo hai lần nhận, toàn ca nhập bốn và mở được danh sách thành viên cùng sự kiện gốc.
   - **Tiêu chí 2:** Cho trước có chuyển khu nội bộ, khi xem báo cáo toàn H04, thì nhập/xuất toàn hub không tăng; báo cáo khu truy được cùng mã giao dịch hai phía.
   - **Tiêu chí 3:** Cho trước bảng kê dự kiến A, B, C nhưng chỉ nhận A, C, khi chốt xuất, thì đầu ra hai, B vẫn trong tồn và tra được bảng kê xác nhận từng mã cùng vị trí chờ.
   - **Tiêu chí 4:** Cho trước tổng sổ và thực tế đều chín nhưng chỉ tám mã khớp, khi đối chiếu, thì hiển thị riêng một mã chưa tìm thấy và X401, giao người xử lý, không tự tăng/giảm tồn khi chưa có bằng chứng và phê duyệt phù hợp.

   Các quy tắc này giữ đơn vị kiện, ranh giới trách nhiệm và danh tính nhất quán, thay vì ép tổng khớp bằng điều chỉnh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số kiện duy nhất được xử lý trong ca không luôn thay được số lần nhập trong phương trình tồn?
2. Chênh lệch ròng bằng không có đủ để xác nhận đối chiếu hoàn tất không? Cần xem thêm tập nào?
3. Khi nào một quét bao được phép đại diện cho các kiện bên trong, và vì sao phải biết phiên bản danh sách thành viên?
4. Một kiện đã có bằng chứng giao hàng chặng cuối hoặc đã xuất hiện trên bảng kê COD thì có được tự xóa khỏi tồn hub không? Vì sao?
5. Hàng đã ở trong tòa nhà nhưng chưa được nhận trách nhiệm khác gì hàng đang bị giữ do hư hỏng sau khi đã nhận?
6. Vì sao không thể chỉ sắp theo thứ tự bản tin đến hoặc tin hoàn toàn vào đồng hồ thiết bị để tái dựng luồng nhập/xuất?
7. Khi phát hiện xác nhận xuất bị ghi nhầm ở ca đã khóa, tại sao không nên xóa sự kiện gốc và tạo một lần nhập lại cho nhanh?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–7</summary>

1. **Không cùng loại chỉ tiêu:** một kiện có thể nhận, xuất rồi nhận lại trong một ca, tạo hai lần nhập nhưng chỉ một mã kiện duy nhất. Phương trình cần luồng chuyển trách nhiệm, còn số kiện duy nhất dùng đo độ phủ xử lý.
2. **Không đủ:** cần xem tập trong sổ chưa tìm thấy, tập hiện diện chưa khớp sổ và các trường hợp chưa xác minh. Tổng ròng có thể bằng không vì một mã thiếu được bù số lượng bởi một mã khác, không phải vì hàng khớp đúng.
3. **Khi bằng chứng đủ điều kiện theo quy trình:** xác định được danh sách đã chốt đúng phiên bản, niêm phong và lần bàn giao. Danh sách thay đổi sau khi mở bao phải được cập nhật hợp lệ; nếu vẫn dùng bản cũ sẽ ghi biến động cho cả kiện đã rút khỏi bao.
4. **Không:** bằng chứng giao hàng và COD có thể gợi ý bất thường của hành trình nhưng không tự chứng minh lần chuyển trách nhiệm tại hub. Phải xác minh chứng từ hub, giữ riêng ngoại lệ hàng và tiền, tránh lấy một trạng thái đến sai thứ tự để ghi xuất giả.
5. **Khác phạm vi trách nhiệm:** nhóm chờ nhận được theo dõi riêng với phạm vi sổ đang xét; nhóm hư hỏng đã nhận vẫn thuộc tồn cho đến khi có nghiệp vụ chuyển trách nhiệm/điều chỉnh hợp lệ. Cả hai nhóm đều cần vị trí khi kiểm mặt bằng, nhưng không được gộp sai vào cùng sổ trách nhiệm.
6. **Vì có trễ đồng bộ và sai giờ:** bản tin nhập có thể đến sau xuất, còn giờ thiết bị có thể sai. Cần ghép bằng chứng, lần lưu, thời điểm nghiệp vụ, giờ nhận và số thứ tự thiết bị nếu có; mâu thuẫn chưa giải được phải thành ngoại lệ, không tự tạo luồng cho đẹp lịch sử.
7. **Vì sửa sai không phải nhận lại thật:** xóa gốc mất dấu vết kiểm soát, còn tạo nhập lại bịa ra một bàn giao chưa xảy ra. Phải giữ liên kết sửa/hủy với sự kiện gốc, xác minh trách nhiệm thực tế và xử lý kỳ khóa theo quyền, có phiên bản báo cáo giải thích tác động.

</details>

## Checklist nghiệm thu

- [ ] Báo cáo nêu rõ hub/khu, đơn vị kiện, múi giờ, khoảng kỳ, mốc dữ liệu và phiên bản; sự kiện đúng mốc cuối được phân kỳ nhất quán.
- [ ] Tồn đầu nối được với tồn cuối kỳ trước; nhập, xuất, điều chỉnh và tồn cuối cùng phạm vi trách nhiệm.
- [ ] Mỗi con số nhập/xuất mở được danh sách kiện, mã bàn giao và bằng chứng bên xác nhận; quét chuẩn bị không tự chuyển trách nhiệm.
- [ ] Gửi lại cùng mã sự kiện và quét lặp cùng nghiệp vụ không tạo thêm biến động, nhưng lịch sử gốc vẫn tra được.
- [ ] Nhập lại có bàn giao mới sau xuất được tính là lần nhận mới, không bị quy tắc đếm mã duy nhất loại nhầm.
- [ ] Bàn giao một phần ghi đúng các kiện đã xác nhận; phần chưa giao còn trong tồn với vị trí và người phụ trách.
- [ ] Chuyển nội bộ không làm tăng sản lượng toàn hub; chuyển khu hai phía dùng cùng giao dịch để kiểm tra.
- [ ] Quy đổi bao/lồng dùng danh sách thành viên đúng phiên bản và điều kiện niêm phong; không cộng trùng quét bao với quét con.
- [ ] Kiểm thực tế được đưa về cùng thời điểm chốt; xuất đủ tập khớp, chưa tìm thấy, hiện diện chưa khớp sổ và chưa xác minh.
- [ ] Dữ liệu trễ/sai thứ tự có trạng thái xử lý, tách thời điểm nghiệp vụ với giờ nhận; sửa kỳ khóa phải có căn cứ, quyền duyệt và liên kết phiên bản.
- [ ] Mỗi ngoại lệ có mã kiện, vị trí cuối hoặc tình trạng chưa rõ, người xử lý và bằng chứng còn thiếu; không tự kết luận mất hoặc tự điều chỉnh để ép khớp.
- [ ] Trạng thái giao hàng và COD không được dùng để tự bù chênh lệch kiện; hồ sơ đối chiếu tiền và trách nhiệm kiện được tách nhưng có thể liên kết tra cứu.

## Tổng kết

**Điểm cốt lõi:** sản lượng đầu vào/đầu ra đo những lần chuyển trách nhiệm hợp lệ qua một ranh giới đã chọn; tồn đo tập kiện tại một thời điểm. Nhật ký quét cho biết thao tác, chứng từ xác định việc bàn giao và kiểm đếm xác minh hiện diện. Chỉ khi ba lớp đó được nối bằng mã kiện, thời điểm và lần lưu, con số cân bằng mới giúp hub kiểm soát hàng thật.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ mô hình hóa sự kiện và mã nhận diện, không thay doanh nghiệp quyết định ranh giới trách nhiệm, quyền điều chỉnh hay quy trình khóa kỳ.

1. [GS1 — EPCIS, tiêu chuẩn chia sẻ dữ liệu sự kiện](https://www.gs1.org/standards/epcis). Tra cứu cấu trúc sự kiện về đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ để thiết kế nhật ký truy vết, liên kết vật chứa với kiện và phân biệt thời điểm sự kiện với thời điểm ghi nhận.
2. [GS1 — Core Business Vocabulary (CBV), danh mục tài liệu tiêu chuẩn chính thức](https://ref.gs1.org/). Tra cứu tài liệu CBV về bước nghiệp vụ, tình trạng đối tượng và kiểu giao dịch khi chuẩn hóa ý nghĩa sự kiện; không suy trạng thái trách nhiệm chỉ từ tên thao tác quét.
3. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc). Tra cứu mã nhận diện đơn vị logistics, làm rõ phân biệt vật chứa/đơn vị gom với kiện thành viên và liên kết chúng trong đối chiếu bàn giao.
