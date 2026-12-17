# Tách hàng cần xử lý riêng khỏi luồng chia chọn thông thường

> **Trọng tâm bài học:** Thiết kế quyết định tách theo từng kiện, bàn giao có bằng chứng và cổng kiểm soát nhập lại luồng chia chọn tại hub. **Nguyên tắc cốt lõi:** Yêu cầu tách, xác nhận đang giữ và quyết định giải tỏa là các sự kiện khác nhau; chỉ cho kiện đi tiếp khi mọi nguyên nhân chặn liên quan đã được giải quyết và nơi nhận thực tế đã xác nhận.

## Mục tiêu học tập

- Phân biệt đối tượng bị tách là kiện hàng với đơn hàng, vận đơn và lần giao để không lan truyền sai trạng thái.
- Lập ma trận quyết định luồng thường, luồng thủ công theo kế hoạch và khu xử lý ngoại lệ theo bằng chứng cụ thể.
- Xác định dữ liệu bàn giao, người đang giữ và các điều kiện chặn/giải tỏa cho một hồ sơ xử lý riêng.
- Kiểm chứng tồn khu riêng và lịch sử vị trí khi có quét trùng, sự kiện đến sai thứ tự hoặc mất kết nối.
- Viết tiêu chí nghiệm thu cho nhập lại luồng, chờ cùng bộ và chỉ dẫn COD mà không tự tạo kết quả giao hàng.

## 1. Bối cảnh và phạm vi nghiệp vụ tại hub

Một kiện hàng đã đến hub không đồng nghĩa với việc kiện đó đủ điều kiện đi tiếp qua mọi công đoạn chia chọn. Kiện có bao bì rách, nhãn không đọc được, kích thước không phù hợp với thiết bị hoặc thông tin tuyến chưa được xác minh cần một luồng xử lý khác. Nếu tiếp tục đưa vào luồng thường, hub có thể làm tăng hư hỏng, chuyển nhầm điểm đến hoặc mất dấu trách nhiệm.

Tách hàng là quyết định **ngừng cho một đơn vị hàng cụ thể đi tiếp trong luồng thường, đưa đến nơi xử lý phù hợp và ghi nhận người đang chịu trách nhiệm**. Tách hàng không phải chỉ gắn nhãn “ngoại lệ” trên màn hình. Ngược lại, chuyển kiện sang một góc kho nhưng không ghi nhận cũng chưa tạo thành một lần tách có kiểm soát.

Bài học xét hàng hóa thông thường trong quy trình vận chuyển hợp lệ. Các quy tắc về hàng nguy hiểm, hàng bị cấm hoặc nghiệp vụ chuyên ngành không thuộc phạm vi. Mã trạng thái, thời hạn và số liệu dưới đây là ví dụ thiết kế để phân tích, không phải quy định chung của mọi doanh nghiệp.

Một thiết kế tốt cần đạt đồng thời bốn kết quả:

- Kiện cần xử lý riêng không tiếp tục bị chia vào luồng không phù hợp.
- Kiện vẫn có vị trí, người giữ và hồ sơ truy vết rõ ràng.
- Các kiện đủ điều kiện khác không bị giữ theo một cách không cần thiết.
- Kiện chỉ quay lại luồng thường sau khi nguyên nhân đã được xử lý và điều kiện đi tiếp đã được kiểm tra lại.

## 2. Tách đúng đối tượng và đúng loại vấn đề

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài toán | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu giao hàng của khách, có thể gồm nhiều kiện | Một kiện bị giữ không mặc nhiên làm toàn bộ đơn “thất bại” |
| Kiện hàng | Đơn vị vật lý được nhận diện và xử lý tại hub | Không coi mã đơn là đủ để xác định kiện phải tách |
| Vận đơn | Hồ sơ/chứng từ vận chuyển liên kết với đơn vị hàng theo mô hình của doanh nghiệp | Không mặc định một vận đơn luôn chỉ có một kiện hoặc một đơn |
| Lần giao | Một lần thực hiện giao đến người nhận ở chặng cuối | Quét tách tại hub không phải một lần giao không thành công |

Quan hệ giữa bốn đối tượng phải được khai báo theo mô hình thực tế của doanh nghiệp. Ví dụ xuyên suốt sử dụng đơn DH-210 gồm hai kiện K-210A và K-210B, cùng vận đơn VD-210. Doanh nghiệp trong ví dụ cho phép xử lý riêng từng kiện, còn việc xuất chặng sau phụ thuộc chính sách giao một phần.

Nếu K-210B cần kiểm tra bao bì, hệ thống phải chỉ rõ **K-210B** bị giữ. K-210A có thể tiếp tục chia chọn nếu đủ điều kiện. Tuy nhiên, “được chia chọn” chưa có nghĩa “được xuất đi riêng”: cần kiểm tra thêm điều kiện đồng bộ bộ kiện, cam kết dịch vụ và cách phân bổ COD.

### 2.2. Luồng riêng theo kế hoạch và ngoại lệ phát sinh

Không phải mọi luồng riêng đều là sự cố.

- **Luồng riêng đã biết trước:** kiện hàng thông thường nhưng quá khổ so với giới hạn thiết bị; kiện dễ vỡ được chỉ định xử lý thủ công. Đây có thể là tuyến xử lý bình thường của loại dịch vụ đó.
- **Ngoại lệ phát sinh:** bao bì rách, nhãn mất khả năng đọc, dữ liệu điểm đến mâu thuẫn, kiện đến sai hub hoặc không khớp bảng kê.

Hai nhóm có thể dùng chung một số điểm bàn giao nhưng không nên dùng chung toàn bộ mã nguyên nhân, thời hạn hoặc báo cáo lỗi. Nếu gộp tất cả thành “hàng lỗi”, báo cáo sẽ đánh đồng khối lượng xử lý thủ công đã dự kiến với chất lượng vận hành kém.

### 2.3. Tín hiệu không phải kết luận

Một lần đọc mã thất bại là tín hiệu cần kiểm tra, chưa đủ chứng minh nhãn hỏng. Có thể kiện bị xoay mặt hoặc đầu đọc chưa đọc được. Tương tự, một thông điệp “sai tuyến” từ thiết bị phải được đối chiếu với phiên bản kế hoạch tuyến và vị trí hiện hành.

Cần phân biệt ba bước:

1. Phát hiện tín hiệu có thể cần tách.
2. Xác nhận kiện và căn cứ áp dụng quy tắc tách.
3. Xác nhận kiện đã thực sự đến vị trí xử lý riêng.

Không được dùng cùng một trạng thái để đại diện cả ba bước.

## 3. Điểm phát hiện và cách quyết định luồng

### 3.1. Các điểm phát hiện trong hành trình hub

```mermaid
flowchart TD
    A["Nhận và đối chiếu kiện tại hub"] --> B["Phát hiện tín hiệu cần kiểm tra"]
    B --> C["Xác minh định danh và căn cứ tách"]
    C --> D{"Cần luồng riêng?"}
    D -->|Không| N["Tiếp tục luồng thường nếu đủ điều kiện"]
    D -->|Có| E["Tạo yêu cầu tách và áp dụng chặn phù hợp"]
    E --> F{"Nơi nhận đã sẵn sàng?"}
    F -->|Chưa| G["Chờ tại vị trí hợp lệ và có người giữ"]
    G --> F
    F -->|Có| H["Xác nhận bàn giao thực tế vào luồng riêng"]
    H --> I["Kiểm tra và khắc phục từng nguyên nhân"]
    I --> J{"Đủ bằng chứng và hết chặn liên quan?"}
    J -->|Chưa| I
    J -->|Có| K["Phê duyệt đủ điều kiện đi tiếp"]
    K --> L{"Điểm quay lại và tuyến còn hợp lệ?"}
    L -->|Chưa| M["Chờ kế hoạch phù hợp và giữ trách nhiệm"]
    M --> L
    L -->|Có| O["Điểm chia chọn xác nhận nhận lại kiện"]
    O --> P["Kiểm tra bộ kiện và chỉ dẫn COD trước khi xuất"]
```

Phát hiện muộn không được làm mất dấu các bước đã thực sự xảy ra. Ví dụ, kiện đã được đóng vào bao chờ xuất thì việc đưa ra xử lý riêng cần ghi nhận thao tác tháo khỏi bao, cập nhật thành phần bao/bảng kê và trách nhiệm bàn giao. Không chỉ đổi vị trí trên màn hình mà để bảng kê cũ vẫn thể hiện kiện đang chờ xuất.

### 3.2. Ma trận quyết định mẫu

| Tình huống quan sát | Căn cứ cần xác minh | Luồng xử lý phù hợp | Điều kiện tối thiểu trước khi đi tiếp |
|---|---|---|---|
| Kiện quá khổ đối với thiết bị hiện hành | Số đo, đơn vị đo, giới hạn thiết bị, mã kiện | Luồng thủ công dành cho kích thước đó | Luồng nhận phù hợp, kiện được nhận bàn giao và kế hoạch chặng ra hợp lệ |
| Kiện dễ vỡ đã khai báo | Thuộc tính dịch vụ và dấu hiệu nhận diện được xác thực | Luồng thao tác riêng theo dịch vụ | Quy cách xử lý và phương tiện chứa phù hợp |
| Bao bì rách hoặc ướt | Quan sát thực tế, ảnh, phạm vi ảnh hưởng | Khu kiểm tra bao bì | Kết luận kiểm tra, biện pháp bảo vệ được phép, đủ điều kiện vận chuyển |
| Mã trên kiện không đọc được | Kiểm tra lại nhãn, đối chiếu hồ sơ và bằng chứng nhận dạng | Khu xác minh định danh | Xác định chắc chắn kiện, liên kết nhãn thay thế với mã gốc |
| Điểm đến hoặc tuyến có mâu thuẫn | Hồ sơ vận chuyển, phiên bản tuyến, lịch sử sửa có thẩm quyền | Khu chờ xác minh tuyến nếu quy tắc yêu cầu giữ vật lý | Tuyến được xác nhận và điều kiện đưa vào chuyến còn hiệu lực |
| Có kiện thực tế nhưng chưa khớp bảng kê nhận | Mã kiện, bao/chuyến đến, biên bản bàn giao | Khu đối soát nhận hàng | Giải thích chênh lệch, ghi nhận bên đang giữ và quyết định tiếp nhận |
| Dữ liệu COD tại các nguồn không khớp | Số tiền, tiền tệ, phiên bản chỉ dẫn thu hộ và nguồn có thẩm quyền | Hồ sơ đối soát; giữ kiện nếu chính sách yêu cầu | Chỉ dẫn thu hộ hợp lệ, không còn xung đột cản trở xuất hàng |

Ma trận không có nghĩa mọi sai khác dữ liệu đều phải bê kiện sang một khu khác. Cần định nghĩa trường hợp được sửa lỗi nhập liệu ngay tại điểm kiểm tra, trường hợp chỉ chặn xuất và trường hợp phải tách vật lý. Sự khác nhau này giúp tránh tạo luồng xử lý riêng quá tải.

Khi một kiện có nhiều nguyên nhân, lưu tất cả nguyên nhân còn mở. Có thể chọn một nguyên nhân chính để phân công, nhưng không được bỏ mất nguyên nhân khác. Khắc phục nhãn xong không làm tự hết yêu cầu kiểm tra bao bì.

## 4. Hợp đồng bàn giao vào luồng riêng

### 4.1. Hai xác nhận độc lập

**Yêu cầu tách** trả lời: vì sao không được tiếp tục luồng thường và ai cần thực hiện?

**Xác nhận tiếp nhận** trả lời: kiện nào đã đến đâu, lúc nào và ai đang giữ?

Ví dụ, lúc 09:10 nhân viên đầu vào phát hiện K-210B bị rách bao bì và tạo yêu cầu XL-301. Đến 09:13, nhân viên khu xử lý riêng nhận kiện tại vị trí XR-02. Từ 09:10 đến 09:13, trạng thái đúng là “chờ đưa vào xử lý riêng”, không phải “đã nằm tại XR-02”. Trong khoảng này, phải biết người được giao di chuyển hoặc vị trí chờ có kiểm soát.

### 4.2. Thông tin cần có tại mỗi lần bàn giao

| Nhóm dữ liệu | Nội dung cần ghi | Giá trị vận hành |
|---|---|---|
| Nhận diện | Mã kiện; mã vận đơn liên quan; số hồ sơ xử lý | Không xử lý nhầm kiện cùng đơn |
| Nguồn đi | Vị trí, bao/lồng chứa hoặc chuyến đang gắn với kiện | Cập nhật tồn và thành phần đơn vị chứa đúng |
| Nơi đến | Khu và ô/vị trí hoặc đơn vị chứa đã được phê duyệt | Có thể tìm được kiện thực tế |
| Trách nhiệm | Người/bộ phận giao, người/bộ phận nhận | Xác định ai đang giữ và ai cần xử lý |
| Nguyên nhân | Mã lý do, mô tả, mức ưu tiên và căn cứ | Tránh một hàng đợi “khác” không có hướng giải quyết |
| Thời gian | Thời điểm thao tác, thời điểm hệ thống nhận sự kiện | Phân biệt chậm thao tác với chậm đồng bộ |
| Bằng chứng | Ảnh, biên bản, số đo hoặc tham chiếu nhật ký liên quan | Làm căn cứ xác minh và quyết định |

Mỗi doanh nghiệp có thể tổ chức bàn giao theo cá nhân hoặc theo ca/đội. Nếu nhận theo đội, vẫn cần dấu vết người thao tác và thời điểm nhận, không chỉ một nhãn chung “kho đang giữ”.

### 4.3. Khi không có chỗ nhận

Không nên tạo dữ liệu “đã nhận XR-02” khi XR-02 đầy hoặc chưa có người nhận. Cần có luồng chờ được chỉ định: vị trí tạm hợp lệ, bên chịu trách nhiệm, giới hạn chờ và người xử lý khi quá hạn. Kiện vẫn bị chặn khỏi luồng không phù hợp nhưng chưa được báo đã bàn giao hoàn tất.

Nếu không tìm thấy kiện trong lúc thực hiện yêu cầu tách, mở chênh lệch vị trí và giao người xác minh. Không được xác nhận tiếp nhận để làm sạch danh sách việc tồn.

## 5. Trạng thái, cờ chặn và quy tắc chuyển

### 5.1. Không ép mọi ý nghĩa vào một trạng thái vận đơn

Một mô hình dễ kiểm soát gồm các lớp thông tin riêng:

- **Tiến trình kiện:** đang ở hub, đã xuất chặng sau hoặc đang giao chặng cuối.
- **Vị trí và bên giữ hiện hành:** nơi thực tế đã được xác nhận gần nhất.
- **Hồ sơ xử lý riêng:** nguyên nhân, việc cần làm, bằng chứng và kết quả.
- **Điều kiện chặn:** không vào máy chia, không đóng chuyến hoặc không xuất kho, tùy nguyên nhân.

Ví dụ K-210B vẫn thuộc tiến trình “đang xử lý tại hub”, nhưng có hồ sơ bao bì đang mở và cờ chặn xuất. Nhờ đó, hệ thống không phải gán sai thành “giao không thành công” chỉ để thể hiện kiện đang bị giữ.

### 5.2. Vòng đời hồ sơ mẫu

| Trạng thái hồ sơ | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Yêu cầu tách | Có căn cứ cần đưa khỏi luồng không phù hợp | Có nhận diện kiện, nguyên nhân, người hoặc đội nhận việc |
| Đã tiếp nhận | Kiện đã đến vị trí riêng và có bên nhận | Xác nhận bàn giao thực tế; cập nhật vị trí và đơn vị chứa |
| Đang xử lý | Đã bắt đầu kiểm tra hoặc khắc phục | Có người phụ trách và công việc cụ thể |
| Đủ điều kiện đi tiếp | Các nguyên nhân cản trở đã được giải quyết | Đủ bằng chứng, phê duyệt theo thẩm quyền, không còn chặn liên quan |
| Đã nhập lại luồng | Kiện đã được bàn giao về một điểm xử lý hợp lệ | Quét nhận tại điểm quay lại; kiểm tra tuyến, chuyến và trạng thái mới nhất |
| Kết thúc theo hướng khác | Kiện được chuyển sang quy trình được phép khác | Có quyết định và bàn giao sang hồ sơ nhận trách nhiệm tiếp theo |

“Kết thúc theo hướng khác” có thể là bàn giao sang quy trình hoàn đã được duyệt. Nó không có nghĩa tự động hủy đơn, tự động tiêu hủy hoặc làm mất nghĩa vụ giải trình. Quyết định hoàn cần căn cứ và thẩm quyền riêng.

### 5.3. Các bất biến cần bảo vệ

1. Một kiện chỉ có một vị trí thực tế và một bên giữ hiện hành đã xác nhận tại một thời điểm. Lịch sử di chuyển được giữ lại, không xóa để tạo cảm giác nhất quán.
2. Hồ sơ cần chặn xuất còn mở thì không được xác nhận xuất chỉ vì tuyến đã tính ra đích đến.
3. Xác nhận đã tách cần bằng chứng nhận tại vị trí riêng; yêu cầu tách không đủ thay thế.
4. Một nguyên nhân đã đóng không tự đóng các nguyên nhân khác.
5. Đủ điều kiện đi tiếp không tự sinh xác nhận nhập lại luồng hoặc xác nhận lên chuyến.
6. Đóng hồ sơ xử lý riêng không tự đánh dấu giao hàng thành công và không tự tăng số lần giao.
7. Mọi thay đổi COD phải theo nguồn chỉ dẫn có thẩm quyền; nhân viên xử lý bao bì không được sửa tiền thu hộ để qua chặn.

Nếu cùng lúc có yêu cầu giữ và yêu cầu xuất, quy tắc ưu tiên phải được xác định trước. Một lựa chọn thiết kế thận trọng là chưa xác nhận xuất khi sự kiện giữ hợp lệ đã được tiếp nhận mà chưa có quyết định giải tỏa. Nếu kiện đã thực sự rời hub, không viết lại lịch sử thành “chưa xuất”; mở tình huống điều phối và chuyển thông tin cho điểm đang giữ kiện theo quy trình được phép.

## 6. Nhật ký quét mã và các tình huống dữ liệu khó

### 6.1. Dữ liệu sự kiện tối thiểu

Ví dụ minh họa một sự kiện, không phải đặc tả tích hợp bắt buộc:

```json
{
  "event_id": "EV-301-02",
  "parcel_id": "K-210B",
  "exception_id": "XL-301",
  "event_type": "SPECIAL_FLOW_RECEIVED",
  "from_location": "CHO-TACH-01",
  "to_location": "XR-02",
  "reason_code": "PACKAGING_TORN",
  "occurred_at": "2026-03-12T09:13:00+07:00",
  "recorded_at": "2026-03-12T09:16:00+07:00",
  "operator_id": "NV-17",
  "device_id": "MAY-04",
  "evidence_refs": ["ANH-301-01"],
  "expected_parcel_version": 28
}
```

Trong ví dụ này, `occurred_at` là lúc nhận thực tế 09:13; `recorded_at` là lúc hệ thống trung tâm ghi nhận 09:16 sau khi thiết bị có mạng trở lại, khớp diễn biến ở mục 9. Cần mô tả ý nghĩa của từng thời điểm và phiên bản. Phiên bản kỳ vọng giúp phát hiện người thao tác đang dựa trên dữ liệu cũ; nó không thay được việc xác minh thực tế khi có xung đột. Ảnh hoặc tài liệu tham chiếu phải gắn đúng kiện và sự kiện, có quyền truy cập phù hợp, không phát tán thông tin người nhận lên màn hình chung của khu chia chọn.

### 6.2. Quét trùng

Có hai trường hợp khác nhau:

- Thiết bị gửi lại cùng một sự kiện do chưa nhận được phản hồi. Cùng `event_id` và cùng nội dung chỉ được tạo một tác động nghiệp vụ, trả lại kết quả đã có.
- Nhân viên quét kiện lần nữa trong một thao tác mới. Đây có thể là kiểm kê, chuyển vị trí hoặc quay lại xử lý, không được xóa chỉ vì trùng mã kiện trong ngày.

Nếu hai sự kiện khác mã cùng cố xác nhận tiếp nhận K-210B vào XR-02 cho cùng một lần bàn giao, hệ thống cần nhận ra nghiệp vụ đã hoàn tất, không tăng tồn hai lần hoặc mở hai hồ sơ song song cùng mục đích. Nếu cùng `event_id` nhưng nội dung khác, phải báo xung đột thay vì chấp nhận bản đến sau như một lần gửi lại bình thường.

### 6.3. Cập nhật sai thứ tự

Giả sử xác nhận tiếp nhận lúc 09:13 được đồng bộ trước yêu cầu tách lúc 09:10. Không nên coi thứ tự đến máy chủ là thứ tự diễn ra ngoài kho.

Quy tắc cần nêu rõ:

- Giữ cả thời gian thao tác và thời gian ghi nhận.
- Kiểm tra quan hệ hồ sơ, lần bàn giao và vị trí trước/sau; không chỉ sắp xếp theo đồng hồ thiết bị.
- Đưa sự kiện thiếu tiền đề vào hàng chờ đối soát hoặc chấp nhận có điều kiện theo quy tắc đã duyệt; không tự dựng một bàn giao chưa có bằng chứng.
- Khi nhận đủ dữ kiện, tái xác lập diễn biến hợp lệ mà không nhân đôi tác động.

Một sự kiện “đã nhận XR-02” đến trễ sau khi kiện đã nhập lại luồng không được kéo vị trí hiện hành lùi về XR-02 nếu lịch sử chứng minh đó là sự kiện cũ. Trường hợp không đủ căn cứ xác định thứ tự phải hiện là xung đột cần xử lý, không âm thầm lấy bản ghi mới đến nhất.

### 6.4. Mất kết nối

Nếu cho phép làm việc ngoại tuyến, cần quy định những hành động nào được ghi tạm và hành động nào phải chờ hệ thống trung tâm. Một phương án trong ví dụ:

- Cho ghi tạm việc đưa kiện vào vị trí giữ đã được chỉ định, kèm mã kiện, người nhận, thời gian và bằng chứng.
- Thiết bị hiển thị “chờ đồng bộ”, không hiển thị như đã xác nhận tập trung.
- Sử dụng dấu hiệu nhận biết tại kho để kiện không bị đưa trở lại luồng thường trong lúc thông tin chưa lan truyền.
- Việc giải tỏa và xuất kiện phải chờ đối soát trực tuyến theo chính sách này.

Sau khi có mạng, xử lý xung đột với vị trí và trạng thái trung tâm. Nếu hai đội cùng báo đang giữ một kiện, không cộng thành hai kiện tồn. Cần tìm lại đơn vị hàng thực tế và kiểm tra khả năng quét nhầm, nhãn trùng hoặc bàn giao thiếu xác nhận.

### 6.5. Quét nhầm và sửa sai

Nhật ký gốc không nên bị thay âm thầm. Thao tác điều chỉnh cần tham chiếu sự kiện sai, lý do, người thực hiện và người duyệt nếu cần. Điều chỉnh trạng thái phải đi cùng việc kiểm tra kiện đang ở đâu.

Ví dụ, nhân viên quét nhầm K-210A nhưng di chuyển K-210B. Sửa hồ sơ của K-210A chưa đủ: còn phải tạo đúng bằng chứng tiếp nhận K-210B và đối chiếu tồn của cả hai vị trí. Không dùng một chỉnh sửa mã để che mất hai dấu vết sai lệch.

## 7. Kiểm tra, khắc phục và cho quay lại luồng

### 7.1. Xác minh định danh khi nhãn khó đọc

Cần có nguồn đối chiếu đáng tin cậy: mã thay thế đã đăng ký, quan hệ bao/chuyến, đặc điểm kiện và chứng từ bàn giao phù hợp. Chỉ giống tên người nhận hoặc cùng địa chỉ chưa đủ để quyết định hai kiện là một.

Nếu được phép in lại nhãn, lưu mã gốc, mã nhãn mới, hồ sơ xác minh và người thực hiện. Vô hiệu hóa khả năng nhãn cũ gây nhận diện mâu thuẫn theo quy trình của doanh nghiệp. Không tạo một kiện mới để làm cho kiện chưa rõ danh tính biến mất khỏi báo cáo.

### 7.2. Xử lý bao bì

Hồ sơ cần phân biệt tình trạng bao bì với kết luận về hàng bên trong. Ảnh một góc thùng rách không tự chứng minh hàng bên trong hỏng hoặc còn nguyên. Phạm vi được kiểm tra, gia cố hoặc đóng lại phụ thuộc quyền hạn và quy trình đã được duyệt.

Lưu ít nhất tình trạng trước xử lý, công việc thực hiện, tình trạng sau xử lý và kết luận đủ/không đủ điều kiện đi tiếp. Nếu phải thay đổi số đơn vị kiện hoặc cấu trúc đóng gói, đây là thay đổi cần quy tắc riêng về nhận diện và chứng từ, không phải một thao tác “đổi bao bì” vô hình.

### 7.3. Cổng kiểm soát nhập lại

Trước khi bàn giao lại luồng thường, kiểm tra:

- Đúng kiện và không còn nguyên nhân chặn có hiệu lực.
- Bằng chứng và phê duyệt cần thiết đã đủ.
- Vị trí hiện hành khớp với người đang giao.
- Điểm quay lại phù hợp với đặc tính kiện; kiện quá khổ không quay lại thiết bị vẫn không nhận được kích thước đó.
- Tuyến, điểm đến, chuyến dự kiến và giờ chốt còn hợp lệ tại thời điểm quay lại.
- Đơn vị chứa và bảng kê được cập nhật; không còn đồng thời trong hai bao/lồng.
- Quan hệ bộ kiện và chỉ dẫn thu hộ không cản trở bước xuất tiếp theo.

Nếu lỡ giờ chốt chuyến, kiện được đưa vào kế hoạch phù hợp tiếp theo, không ghi như đã lên chuyến cũ để giữ chỉ số đúng giờ. Việc đổi dự kiến giao cần phản ánh tác động thực tế và chính sách thông báo của doanh nghiệp.

## 8. Giao một phần, COD và chứng từ cuối hành trình

### 8.1. Không giữ hoặc thả cả đơn theo thói quen

Với đơn có nhiều kiện, cần tách ít nhất ba quyết định:

1. Kiện nào cần xử lý riêng về mặt vật lý?
2. Những kiện còn lại có được tiếp tục chia chọn không?
3. Những kiện còn lại có được xuất và giao độc lập không?

Có thể câu trả lời lần lượt là “một kiện”, “có” và “chưa”. Ví dụ dịch vụ yêu cầu giao đủ bộ hoặc COD chưa có quy tắc phân bổ khi giao một phần. Khi đó, kiện tốt không cần nằm trong khu kiểm tra bao bì, nhưng có thể chờ cùng bộ ở vị trí phù hợp và có lý do chờ riêng.

### 8.2. Không tự phân bổ tiền thu hộ

Giả sử VD-210 có tổng COD 900.000 đồng cho hai kiện nhưng chưa có chỉ dẫn thu theo kiện. Không được tự chia 450.000 đồng mỗi kiện hoặc thu đủ trên kiện đầu chỉ vì thuận tiện vận hành.

Nếu doanh nghiệp cho phép giao một phần, cần có chỉ dẫn hợp lệ xác định số tiền phải thu cho từng phần và cách xử lý phần còn lại. Đối soát cần bảo đảm không thu trùng tổng nghĩa vụ. Hồ sơ tại hub ghi nhận vướng mắc và tham chiếu phiên bản chỉ dẫn, không ghi tiền đã thu khi chưa phát sinh giao nhận tiền.

### 8.3. Liên hệ bằng chứng giao hàng và bảng kê COD

Bằng chứng xử lý tại hub chứng minh kiểm tra, gia cố hoặc bàn giao nội bộ. Nó không thay cho bằng chứng giao hàng cho người nhận.

Khi hàng đến chặng cuối, bằng chứng giao hàng cần cho biết kiện nào thực sự được giao, kết quả lần giao và số tiền thực thu theo quy trình. Bảng kê COD cần gắn với khoản thu thực tế và người bàn giao tiền. Từ đó mới phân biệt được:

- Kiện đang bị giữ ở hub, chưa có lần giao.
- Đã giao một phần hợp lệ, phần còn lại chưa giao.
- Đã giao nhưng số tiền thực thu khác chỉ dẫn, cần xử lý chênh lệch.

Một lỗi đối soát COD phát hiện sau giao không thể được “sửa” bằng cách đưa kiện đã giao quay về trạng thái đang giữ tại hub. Phải xử lý đúng hồ sơ tiền và kết quả giao thực tế.

## 9. Sản phẩm mẫu: hồ sơ tách và nhập lại luồng hoàn chỉnh

### 9.1. Dữ kiện và chính sách của ví dụ

Hub H-01 nhận chuyến C-08 lúc 09:00. Bảng kê có ba kiện vật lý khác nhau:

| Kiện | Quan hệ nghiệp vụ | Tình trạng lúc nhận |
|---|---|---|
| K-210A | DH-210, VD-210, tổng COD của vận đơn 900.000 đồng | Bao bì bình thường |
| K-210B | DH-210, VD-210 | Rách bao bì ngoài, mã vẫn đọc được |
| K-211A | DH-211, VD-211, không COD | Kích thước vượt giới hạn thiết bị chia chọn hiện hành |

Chính sách giả định cho bài tập:

- DH-210 chưa có chỉ dẫn giao một phần; hai kiện được chia chọn nhưng chỉ xuất cùng bộ sau khi đủ điều kiện.
- Chỉ tổ kiểm tra được phép kết luận K-210B đủ điều kiện sau gia cố bao bì.
- K-211A đi luồng thủ công, không được đưa qua thiết bị không phù hợp.
- Xác nhận tiếp nhận có thể ghi ngoại tuyến, nhưng giải tỏa phải được đối soát trực tuyến.
- Hồ sơ chờ tiếp nhận quá 10 phút phải được trưởng ca kiểm tra. Đây là ngưỡng minh họa, không phải mức áp dụng chung.

### 9.2. Diễn biến

| Thời điểm thao tác | Sự kiện thực tế | Ghi nhận và tác động đúng |
|---|---|---|
| 09:10 | Phát hiện K-210B rách, tạo XL-301 | Chặn luồng không phù hợp cho K-210B, yêu cầu chuyển xử lý riêng |
| 09:11 | K-211A được phân sang luồng thủ công | Ghi nhận luồng theo kích thước, không tính thành lỗi bao bì |
| 09:13 | K-210B được nhận tại XR-02 khi mất mạng | Lưu sự kiện tạm, thể hiện chờ đồng bộ và người thực tế đang giữ |
| 09:16 | Cùng sự kiện tiếp nhận được gửi lại hai lần | Sau đồng bộ chỉ có một lần nhận và một kiện tồn tại XR-02 |
| 09:22 | K-210B được kiểm tra, gia cố xong | Lưu kết quả và bằng chứng; chưa tự cho xuất |
| 09:25 | Người có thẩm quyền xác nhận đủ điều kiện | Giải tỏa nguyên nhân bao bì sau kiểm tra các chặn khác |
| 09:28 | Điểm chia chọn nhận lại K-210B | Cập nhật vị trí, kết thúc bàn giao khỏi XR-02; kiểm tra kế hoạch chuyến |

K-210A có thể tiếp tục chia chọn nhưng chờ cùng bộ ở vị trí chờ xuất, không nằm trong tồn XR-02. Hệ thống không ghi một lần giao thất bại nào cho VD-210. Số COD vẫn là 900.000 đồng theo chỉ dẫn gốc vì chưa có thay đổi được phê duyệt và chưa có khoản thu thực tế.

Nếu lúc 09:30 mới đến một bản tin tiếp nhận XR-02 đã diễn ra lúc 09:13, bản tin đó là dữ liệu lịch sử hoặc gửi lại. Nó không làm K-210B quay ngược về XR-02 sau khi đã được nhận lại lúc 09:28.

### 9.3. Sản phẩm đầu ra: phiếu quyết định và trạng thái chốt

Đầu ra dưới đây chốt tại 09:28, kết thúc phạm vi **nhận tại hub → tách → xử lý → bàn giao lại luồng** của K-210B. Đây chưa phải xác nhận xuất chuyến hay giao cho khách.

| Hạng mục của phiếu XL-301 | Kết quả hoàn chỉnh phải lưu/hiển thị |
|---|---|
| Đối tượng và căn cứ | K-210B thuộc DH-210/VD-210; nguyên nhân bao bì rách; liên kết bằng chứng trước xử lý và nhật ký phát hiện 09:10 |
| Bàn giao vào | Tiếp nhận thực tế 09:13 tại XR-02; người nhận truy từ sự kiện EV-301-02/NV-17; trạng thái đồng bộ được đối soát trước giải tỏa |
| Kết quả khắc phục | Kiểm tra và gia cố 09:22; có bằng chứng trước/sau, phạm vi công việc được phép và kết luận của tổ kiểm tra |
| Quyết định | Người có thẩm quyền xác nhận đủ điều kiện 09:25; tại nhánh chính giả định không còn nguyên nhân chặn khác |
| Bàn giao ra | Điểm chia chọn nhận thực tế 09:28; vị trí hiện hành là điểm nhận lại, không còn tính K-210B trong tồn XR-02 |
| Kết thúc hồ sơ | XL-301 ở trạng thái “Đã nhập lại luồng”; dấu vết cũ còn nguyên; chặn do nguyên nhân bao bì được giải tỏa đúng thẩm quyền |
| Điều kiện xuất còn phải kiểm tra | Đủ hai kiện của VD-210, kế hoạch chuyến còn hiệu lực, đơn vị chứa/bảng kê khớp; chưa có xác nhận xuất chỉ từ phiếu này |
| COD và lần giao | Chỉ dẫn vẫn 900.000 đồng cho VD-210; chưa ghi khoản thu; không tăng số lần giao và không tạo bằng chứng giao hàng |
| Đối tượng liên quan | K-210A chờ cùng bộ ở vị trí chờ xuất, không ở XR-02. K-211A có chỉ định luồng thủ công; chỉ định đó không thay xác nhận nhận thực tế tại điểm thủ công |

Hồ sơ bằng chứng phải chứa tham chiếu truy xuất được đến nhật ký quét và biên bản/ảnh thực có. Không điền một mã ảnh giả vào phiếu để vượt điều kiện giải tỏa; khi thiếu bằng chứng bắt buộc thì quyết định còn chờ.

### 9.4. Vì sao chọn thiết kế này?

1. **Đơn vị kiểm soát là kiện:** chỉ K-210B vào XR-02 nên tồn khu riêng không chứa nhầm K-210A; chính sách chờ cùng bộ vẫn được áp dụng ở cổng xuất thay vì biến cả đơn thành hàng lỗi.
2. **Tách quyết định khỏi sự thật bàn giao:** các mốc 09:10, 09:13, 09:25 và 09:28 trả lời bốn việc khác nhau. Nhờ đó không báo “đang ở XR-02” quá sớm hoặc giảm tồn ngay khi vừa phê duyệt xong mà kiện chưa được lấy ra.
3. **Giải tỏa theo từng căn cứ và thẩm quyền:** kết quả bao bì không thay chỉ dẫn COD hay quyết định giao một phần. Một hồ sơ đóng đúng không đủ cho mọi bước xuất sau đó.
4. **Một tác động cho một bàn giao:** EV-301-02 gửi lại không tạo thêm tồn; sự kiện khác mã nhưng mô tả cùng lần nhận vẫn phải được đối chiếu theo hồ sơ và lần bàn giao. Như vậy chênh lệch do mạng không biến thành chênh lệch hàng thực.

### 9.5. Nhánh ngoại lệ và điều kiện nghiệm thu

Nhánh thay thế độc lập: nếu đến 09:25 còn một nguyên nhân nhãn chưa được xác minh và có chặn xuất, không thực hiện quyết định giải tỏa toàn bộ như nhánh chính. Giữ hồ sơ/việc nhãn đang mở, xác định người phụ trách và chỉ cho chuyển bước tương ứng khi đủ điều kiện; không tự suy ra nhãn đã tốt vì bao bì đã gia cố. Nhánh này không cộng dồn vào kết quả chốt của nhánh chính ở mục 9.3.

- **Given** XL-301 đã được nhận tại XR-02, **When** cùng EV-301-02 được gửi lại, **Then** trả kết quả đã ghi, chỉ còn một tác động tiếp nhận và không tăng tồn lần nữa.
- **Given** các nguyên nhân chặn liên quan đã đóng và phê duyệt hợp lệ lúc 09:25, **When** chưa có quét nhận lại, **Then** kiện vẫn do bên đang giữ tại XR-02 chịu trách nhiệm, chưa tự đổi vị trí.
- **Given** có xác nhận nhận lại hợp lệ lúc 09:28, **When** nhận bản tin lịch sử 09:13 vào 09:30, **Then** giữ vị trí hiện hành ở điểm chia chọn, liên kết bản tin vào lịch sử hoặc đối soát trùng, không tái tăng tồn XR-02.

## 10. Tiêu chí nghiệm thu theo kết quả vận hành

| Mã | Điều kiện và thao tác thử | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Tạo yêu cầu tách K-210B nhưng chưa có nhận bàn giao | Hiện chờ tiếp nhận; vị trí không tự thành XR-02; có bên chịu trách nhiệm chờ |
| AC-02 | Xác nhận K-210B vào XR-02 hợp lệ | Chỉ một kiện được ghi vào tồn XR-02; lịch sử có nguồn, đích và người nhận |
| AC-03 | Gửi lại cùng sự kiện nhận hai lần | Kết quả nghiệp vụ không nhân đôi; không tăng số kiện hoặc số hồ sơ |
| AC-04 | Dùng cùng mã sự kiện nhưng thay đích nhận | Báo xung đột nội dung; không tự ghi đè lần nhận đã xác nhận |
| AC-05 | Tiếp nhận sự kiện cũ sau sự kiện nhập lại luồng | Không làm lùi vị trí hiện hành; vẫn giữ dấu vết phục vụ đối soát |
| AC-06 | Nhận ngoại tuyến rồi đồng bộ khi trung tâm có trạng thái khác | Hiển thị chờ đối soát/xung đột theo quy tắc, không tự coi là giải tỏa thành công |
| AC-07 | Đóng nguyên nhân nhãn trong khi nguyên nhân bao bì vẫn mở | Cờ chặn tương ứng bao bì vẫn còn; chưa cho nhập lại/xuất sai quy tắc |
| AC-08 | Thử đóng chuyến với K-210B còn bị chặn xuất | Không xác nhận K-210B đã xuất; nêu lý do và hồ sơ cần giải quyết |
| AC-09 | K-210B được tách, K-210A không có lỗi | Trạng thái theo kiện chính xác; chỉ áp dụng chờ cùng bộ ở bước cần thiết, không tạo lần giao thất bại |
| AC-10 | Xin giao riêng K-210A khi chưa có chỉ dẫn COD/giao một phần | Không tự phân bổ hoặc thay tổng COD; yêu cầu đủ chỉ dẫn hợp lệ trước khi cho xuất riêng |
| AC-11 | K-211A được xử lý thủ công đúng thiết kế | Không bị hướng trở lại thiết bị không phù hợp; báo cáo tách luồng theo kế hoạch riêng với ngoại lệ |
| AC-12 | Khu XR-02 không thể nhận thêm | Không xác nhận bàn giao giả; có vị trí chờ được phép và người xử lý quá hạn |
| AC-13 | Quét nhầm kiện được phát hiện | Có điều chỉnh tham chiếu sự kiện gốc; đối chiếu vị trí thực tế của cả kiện quét nhầm và kiện đã di chuyển |
| AC-14 | Nhập lại luồng sau giờ chốt chuyến cũ | Không ghi lên chuyến đã chốt nếu chưa thực sự bàn giao; dùng kế hoạch hợp lệ hiện hành |

Khi nghiệm thu, không chỉ xem thông báo “thành công”. Cần đối chiếu đồng thời màn hình vị trí kiện, hồ sơ xử lý, nhật ký quét mã, thành phần bao/lồng, bảng kê chuyến và cờ chặn. Một thao tác có thể hiển thị đúng nhưng làm sai tồn hoặc làm mất liên kết chứng từ ở phía sau.

## 11. Hàng đợi, thời gian chờ và chỉ số kiểm soát

### 11.1. Hàng đợi cần giúp người vận hành quyết định

Danh sách xử lý nên thể hiện mã kiện, nguyên nhân còn mở, vị trí xác nhận, người đang giữ, bước đang chờ, tuổi chờ và hạn chuyến liên quan. Kiện chưa được tiếp nhận phải phân biệt với kiện đã nằm trong khu xử lý. Sắp xếp ưu tiên có thể xét hạn chuyến, cam kết dịch vụ và mức độ cần bảo vệ hàng, theo chính sách đã duyệt.

Một hồ sơ không có người phụ trách hoặc không có bước tiếp theo là một rủi ro tồn đọng, dù chưa vượt ngưỡng thời gian. Cảnh báo phải dẫn tới người có khả năng xử lý, không chỉ phát thêm thông báo cho toàn bộ hub.

### 11.2. Chọn đúng mốc tính và mẫu số

| Chỉ số | Cách hiểu cần thống nhất | Sai lệch cần tránh |
|---|---|---|
| Thời gian chờ tách | Từ yêu cầu tách hợp lệ đến xác nhận nhận vào luồng riêng | Dùng thời điểm đồng bộ làm thời điểm di chuyển thực tế |
| Thời gian xử lý | Từ nhận vào khu riêng đến quyết định xử lý xong | Gộp cả thời gian chờ người đến lấy ra mà không phân biệt |
| Thời gian chờ nhập lại | Từ đủ điều kiện đến nhận lại luồng | Đóng hồ sơ sớm để che thời gian kiện còn nằm tại khu riêng |
| Tỷ lệ ngoại lệ | Số kiện duy nhất có ngoại lệ trong tập kiện được xác định rõ | Đếm số lần quét hoặc trộn hàng thủ công theo kế hoạch vào lỗi |
| Tỷ lệ tái mở | Hồ sơ hoặc kiện phải xử lý lại theo định nghĩa đã chọn | Không phân biệt lỗi khắc phục chưa đạt với nguyên nhân mới độc lập |
| Chênh lệch tồn khu riêng | Đối chiếu tồn hệ thống với kiểm đếm vật lý cùng mốc chốt | So dữ liệu trước đồng bộ với kiểm kê sau di chuyển mà không đối soát |

Ví dụ, một kiện được gửi lại ba sự kiện quét vẫn là một kiện, không phải ba kiện ngoại lệ. Nếu đo số hồ sơ để đánh giá khối lượng xử lý thì phải nói rõ mẫu số đó khác với tỷ lệ kiện bị ảnh hưởng.

Thời gian ở luồng riêng có làm dừng đồng hồ cam kết dịch vụ hay không phải được quy định theo dịch vụ/hợp đồng. Không tự loại thời gian giữ khỏi chỉ số đúng hạn chỉ vì đã có mã nguyên nhân.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Tạo yêu cầu tách rồi báo ngay “đã nhận XR-02” | Nhầm lệnh với xác nhận; người tìm kiện đến sai nơi, không rõ ai giữ lúc di chuyển | Sai: tạo XL-301 là tăng tồn XR-02. Đúng: chờ xác nhận bàn giao, trong lúc chờ vẫn ghi vị trí và bên giữ thực tế |
| Gắn “giao thất bại” cho cả VD-210 vì K-210B rách | Trộn sự cố tại hub với kết quả lần giao; làm sai chỉ số và ảnh hưởng kiện tốt | Giữ tiến trình hub, mở hồ sơ theo K-210B; quyết định chờ cùng bộ riêng, không tăng số lần giao |
| Mỗi lần nhận lại thông điệp đều tăng tồn | Nhầm lượt truyền tin với lượt nhận vật lý; sinh tồn ảo và hồ sơ đôi | Nhận diện cùng mã/cùng nội dung để trả kết quả cũ; khác mã thì đối chiếu lần bàn giao trước khi tạo tác động mới |
| Lấy sự kiện đến máy chủ cuối cùng làm vị trí hiện tại | Không kiểm tra tiền đề và lịch sử; bản tin nhận đến trễ kéo lùi kiện đã ra khỏi khu riêng | Lưu cả hai thời điểm, phiên bản và quan hệ bàn giao; sự kiện lịch sử chỉ bổ sung lịch sử, xung đột chưa rõ thì đưa đối soát |
| Đóng lý do chính rồi xóa toàn bộ chặn | Hồ sơ nhiều nguyên nhân bị rút thành một nhãn; kiện còn lỗi nhãn vẫn được xuất | Đóng từng nguyên nhân theo bằng chứng/thẩm quyền; tính lại chặn từ tất cả nguyên nhân còn hiệu lực |
| Tự chia COD 900.000 đồng thành hai phần bằng nhau | Suy diễn nghĩa vụ thu tiền từ số kiện; có thể thu thiếu hoặc trùng | Chặn xuất riêng nếu thiếu chính sách giao một phần/chỉ dẫn thu; giữ nguyên tổng và chuyển yêu cầu xác minh cho đầu mối được phép |
| Giải tỏa bằng bản ghi ngoại tuyến chưa đối soát hoặc nhận giả khi khu đầy | Ưu tiên làm sạch hàng đợi hơn sự thật; mất trách nhiệm và nguy cơ tái nhập sai | Ghi “chờ đồng bộ” hoặc “chờ tiếp nhận”, dùng vị trí tạm hợp lệ có người giữ; theo chính sách ví dụ phải trực tuyến trước khi giải tỏa |

## Bài thực hành

Các bài 1–4 là bốn tình huống độc lập. Dữ kiện và thời hạn chỉ phục vụ thiết kế trong bài, không phải định mức chung.

1. **Bài 1 — Phân biệt yêu cầu, nhận và gửi lại.** K-41 đang ở điểm nhận IN-01, do đội nhận hàng giữ. Lúc 10:00 tạo yêu cầu tách XL-41; lúc 10:03 NV-41 nhận thực tế tại XR-05 và ghi EV-41. Thiết bị có mạng lúc 10:06, gửi EV-41 một lần cùng hai bản gửi lại giống hệt. Không có lần di chuyển nào khác. **Đầu ra:** bảng tại 10:00 và sau đồng bộ ghi trạng thái hồ sơ, vị trí, bên giữ; số tác động nhận, tồn XR-05 do K-41 đóng góp; giải thích hai mốc thời gian cần lưu.

2. **Bài 2 — Chờ cùng bộ và COD.** DH-210/VD-210 có K-210A bình thường và K-210B đang được giữ tại XR-02 để kiểm tra bao bì. Tổng COD là 900.000 đồng, chưa có chỉ dẫn thu theo kiện; dịch vụ chỉ xuất khi đủ bộ và chưa cho giao một phần. Lúc 09:24, nhân viên đề nghị xuất riêng K-210A, tự nhập COD 450.000 đồng. Chưa kiện nào đến chặng giao cuối. **Đầu ra:** quyết định cho bốn việc: vị trí giữ K-210A, tiếp tục chia chọn, xuất riêng, sửa chỉ dẫn COD; nêu căn cứ còn thiếu và tác động đến số lần giao.

3. **Bài 3 — Quét khác mã và bản tin đến trễ.** K-210B đã được xác nhận nhận vào XR-02 lúc 09:13 bằng EV-A. Lúc 09:26 đến EV-B khác mã nhưng cũng khai nhận lúc 09:13 cho cùng XL-301 và cùng nơi nhận; chưa có bằng chứng lần bàn giao mới. Sau đó có bàn giao nhận lại luồng hợp lệ lúc 09:28. Lúc 09:30 lại nhận bản tin lịch sử của lần nhận 09:13. **Đầu ra:** quy tắc đối soát EV-B, số tác động nhận được phép tính cho lần bàn giao đã biết, tồn XR-02 do kiện này đóng góp trước/sau 09:28 và quy tắc vị trí sau 09:30. Nêu dữ liệu cần tra nếu không xác định được EV-B là trùng hay giao dịch mới.

4. **Bài 4 — Thiết kế khắc phục quyết định thiếu điều kiện.** K-210B thuộc VD-210 đã thực tế được nhận lại ở điểm chia chọn lúc 09:28 nhưng chưa xuất hub. Sau đó phát hiện hồ sơ nhãn XL-302 có cờ chặn xuất hợp lệ vẫn mở; hồ sơ bao bì XL-301 đã đóng. K-210A đang chờ cùng bộ; chỉ dẫn COD chung là 900.000 đồng, không cho giao một phần. Một thiết bị thử giải tỏa XL-302 khi ngoại tuyến. **Đầu ra:** thiết kế 4 tiêu chí Given–When–Then cho: chặn đóng chuyến, yêu cầu giải tỏa ngoại tuyến, sửa quyết định thiếu điều kiện và xuất lại sau khắc phục. Kèm danh sách bằng chứng cần đối chiếu trước khi kết luận VD-210 được xuất; không sửa lùi lịch sử đã xảy ra.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Đáp án Bài 1:** Lúc 10:00 hồ sơ ở “Yêu cầu tách”, vị trí vẫn IN-01 và đội nhận hàng giữ vì chưa có bàn giao khác được xác nhận. Sau đồng bộ hồ sơ “Đã tiếp nhận”, vị trí XR-05, NV-41 nhận giữ theo mô hình trách nhiệm đã định. EV-41 cùng nội dung có một tác động nhận; tồn do K-41 đóng góp là một kiện, không phải ba. Lưu thời điểm thao tác 10:03 và thời điểm máy chủ nhận 10:06 để không tính chậm mạng thành thời gian chờ di chuyển; giữ dấu vết các lần gửi lại, không tạo giao dịch hàng mới.

2. **Đáp án Bài 2:** K-210A ở vị trí chờ cùng bộ phù hợp, không đưa vào tồn XR-02 chỉ vì cùng vận đơn. Cho chia chọn nếu kiện và luồng đều đủ điều kiện; chưa cho xuất riêng vì chính sách đủ bộ chưa được thay đổi hợp lệ. Không chấp nhận sửa COD thành 450.000 đồng: số kiện không xác lập nghĩa vụ tiền. Còn thiếu quyết định cho giao một phần và chỉ dẫn phân bổ COD từ đầu mối có thẩm quyền nếu muốn thay phương án. Hiện giữ tổng 900.000 đồng, chưa ghi tiền đã thu và không tăng số lần giao vì đây là xử lý tại hub.

3. **Đáp án Bài 3:** Khác mã sự kiện không chứng minh lần nhận mới. So EV-B với EV-A về kiện, hồ sơ, lần bàn giao, vị trí nguồn/đích, người thao tác, thiết bị, thời điểm và phiên bản. Khi xác định cùng một lần nhận thì liên kết dấu vết trùng, chỉ tính một tác động; chưa rõ thì chờ đối soát, không tăng thêm tồn. Trước bàn giao 09:28, tồn XR-02 do K-210B đóng góp là một; sau bàn giao đó là không. Bản tin lịch sử đến 09:30 không làm lùi vị trí hiện hành từ điểm chia chọn về XR-02. Nếu mâu thuẫn, kiểm tra chứng từ, người đang giữ và kiện thực tế thay vì dựa riêng vào đồng hồ thiết bị.

4. **Đáp án Bài 4:** Một bộ tiêu chí phù hợp gồm:
   - **Given** XL-302 còn chặn xuất, **When** đóng chuyến chứa VD-210, **Then** từ chối xác nhận xuất K-210B và không hoàn tất xuất bộ VD-210; chỉ rõ hồ sơ cần giải quyết, không biến K-210A thành hàng lỗi.
   - **Given** thiết bị đang ngoại tuyến, **When** gửi yêu cầu giải tỏa XL-302, **Then** không ghi giải tỏa tập trung thành công và không cho xuất dựa vào bản tạm; theo chính sách ví dụ phải chờ đối soát trực tuyến.
   - **Given** lần nhận lại lúc 09:28 có thật nhưng quyết định trước đó thiếu điều kiện, **When** phát hiện lỗi, **Then** giữ nguyên lịch sử, ghi việc khắc phục và trách nhiệm được phép; xác minh vị trí hiện tại, điều phối bàn giao thật nếu cần đưa về khu xác minh, không sửa dữ liệu giả rằng kiện chưa rời XR-02.
   - **Given** XL-302 đã được xử lý, phê duyệt trực tuyến đúng quyền và không còn chặn khác, **When** yêu cầu xuất bộ, **Then** chỉ xác nhận sau khi vị trí, hai kiện, đơn vị chứa, bảng kê, tuyến/chuyến hiện hành và COD hợp lệ đều khớp với bàn giao thực tế.
   Bằng chứng cần kiểm là định danh K-210A/K-210B; nhật ký quét và các điều chỉnh tham chiếu bản gốc; bằng chứng đóng từng nguyên nhân; thẩm quyền phê duyệt; chứng từ nhận lại/di chuyển tiếp; vị trí và người đang giữ; thành phần bao/lồng; bảng kê và kế hoạch chuyến; chỉ dẫn COD 900.000 đồng có hiệu lực. Chưa có giao cuối thì không đòi hoặc tự tạo bằng chứng giao hàng để thay chứng từ hub. Chặn đúng bước và giữ lịch sử thật giúp khắc phục sai quyết định mà không che sai lệch vận hành.

</details>

## Câu hỏi tự kiểm tra

1. **Câu 1:** Vì sao “phát hiện tín hiệu”, “yêu cầu tách” và “đã tiếp nhận khu riêng” không nên dùng chung một trạng thái?
2. **Câu 2:** Nếu hàng quá khổ đã được chỉ định thủ công từ trước bị tính chung vào tỷ lệ hàng lỗi, chỉ số sẽ gây hiểu sai điều gì?
3. **Câu 3:** Hai bản ghi cùng mã kiện nhưng khác mã sự kiện có luôn là quét trùng không? Ngược lại, khác mã sự kiện có luôn chứng minh có hai lần nhận không?
4. **Câu 4:** Vì sao lưu cả thời điểm thao tác và thời điểm hệ thống nhận vẫn chưa đủ để luôn xác định thứ tự nghiệp vụ?
5. **Câu 5:** Đóng nguyên nhân chính có đồng nghĩa kiện được quay lại mọi thiết bị và được xuất ngay không?
6. **Câu 6:** Ảnh gia cố bao bì tại hub có thay được bằng chứng giao hàng không? Nếu sau giao phát hiện lệch COD thì phải điều chỉnh loại hồ sơ nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Đáp án Câu 1:** Tín hiệu còn cần xác minh; yêu cầu là quyết định giao việc/chặn bước phù hợp; tiếp nhận là sự thật bàn giao vật lý đã xác nhận. Gộp chúng khiến vị trí và trách nhiệm bị cập nhật trước thực tế, che cả khoảng chờ di chuyển.
2. **Đáp án Câu 2:** Chỉ số đánh đồng khối lượng dịch vụ thủ công đã dự kiến với ngoại lệ phát sinh do chất lượng kém. Cần phân loại riêng và định nghĩa tập kiện/mẫu số, nếu không tăng khách dùng dịch vụ quá khổ cũng bị hiểu nhầm là hub vận hành tệ hơn.
3. **Đáp án Câu 3:** Không cho cả hai vế: cùng kiện có thể có nhiều lần di chuyển/kiểm kê hợp lệ; khác mã có thể vẫn ghi cùng lần bàn giao. Cần đối chiếu mục đích và định danh lần bàn giao, không dùng riêng mã kiện hoặc mã sự kiện làm kết luận về hàng thực.
4. **Đáp án Câu 4:** Đồng hồ thiết bị có thể lệch và sự kiện có tiền đề chưa đến. Phải kiểm tra chuỗi bàn giao, vị trí trước/sau, phiên bản và bằng chứng thực tế; chưa đủ căn cứ thì hiện xung đột thay vì sắp xếp máy móc theo một trong hai mốc.
5. **Đáp án Câu 5:** Không. Nguyên nhân khác có thể vẫn chặn; thiết bị nhận, tuyến, giờ chốt, bộ kiện và COD còn cần kiểm tra. Phê duyệt đủ điều kiện cũng chưa thay cho quét bàn giao nhận lại hoặc xác nhận xuất thực tế.
6. **Đáp án Câu 6:** Không, ảnh hub chỉ chứng minh công việc nội bộ trong phạm vi đã ghi. Bằng chứng giao hàng xác định kiện đã giao và kết quả lần giao; bảng kê COD liên kết khoản thu và bàn giao tiền. Lệch tiền sau giao phải đối soát hồ sơ thu/tiền và chỉ dẫn hợp lệ, giữ đúng kết quả giao thực tế, không đẩy kiện đã giao về trạng thái đang giữ ở hub.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu tách xác định đúng mã kiện và liên kết đơn/vận đơn; không tự tạo lần giao thất bại.
- [ ] Quy tắc phân biệt luồng riêng theo kế hoạch, ngoại lệ cần tách vật lý và trường hợp chỉ chặn xuất đã có dữ kiện kiểm thử.
- [ ] Yêu cầu tách không tự tăng tồn khu riêng; có vị trí và bên giữ trong thời gian chờ bàn giao.
- [ ] Xác nhận tiếp nhận ghi đủ nguồn/đích, người nhận, hai mốc thời gian và bằng chứng truy xuất được.
- [ ] Kiểm thử gửi lại cùng sự kiện không tăng tồn; cùng mã khác nội dung bị báo xung đột; khác mã cùng bàn giao được đối soát.
- [ ] Bản tin cũ không kéo lùi vị trí sau nhập lại; sự kiện thiếu tiền đề có hàng chờ và người giải quyết.
- [ ] Khi mất mạng hoặc khu nhận đầy, có vị trí chờ hợp lệ và người giữ; không giải tỏa hay nhận giả trái chính sách.
- [ ] Đóng một nguyên nhân không xóa chặn của nguyên nhân khác; bằng chứng và thẩm quyền giải tỏa được kiểm tra.
- [ ] Nhập lại luồng yêu cầu bàn giao thật, thiết bị/điểm nhận phù hợp và tuyến/chuyến còn hiệu lực; thành phần bao/lồng và bảng kê cùng khớp.
- [ ] Giao một phần/chờ cùng bộ có quy tắc riêng; không tự phân bổ COD, không ghi khoản thu hay bằng chứng giao khi chưa phát sinh.
- [ ] Điều chỉnh quét sai tham chiếu bản gốc và đối chiếu vị trí thực tế; cảnh báo quá hạn có người nhận trách nhiệm.
- [ ] Kiểm đếm vật lý, tồn hệ thống và chỉ số dùng cùng mốc chốt sau đối soát; tách số kiện duy nhất khỏi số lượt truyền tin.

## Kết luận

Tách hàng cần xử lý riêng là một chuỗi quyết định và bàn giao có bằng chứng, không phải một nhãn trạng thái duy nhất. Điểm cốt lõi là xác định đúng kiện, giữ luồng không phù hợp, biết nơi và người đang giữ, xử lý từng nguyên nhân còn mở rồi kiểm tra lại trước khi nhập luồng. Nhật ký quét mã, chứng từ bàn giao và chỉ dẫn thu hộ giúp bảo vệ sự thật vận hành ngay cả khi có quét trùng, dữ liệu đến muộn, mất kết nối hoặc giao một phần.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy vết, thời điểm xảy ra/ghi nhận, địa điểm đọc và bối cảnh nghiệp vụ để đặc tả bằng chứng di chuyển kiện; không coi sự kiện dữ liệu là phê duyệt giải tỏa.
2. [GS1 — Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/cbv/): Tra ngữ nghĩa bước nghiệp vụ và tình trạng đối tượng khi thống nhất các mã sự kiện giữa hub và các bên; mã nội bộ phải được ánh xạ rõ, không mặc định tương đương.
3. [GS1 — GS1 Logistic Label Guideline và GS1 General Specifications](https://www.gs1.org/): Tra theo tên tài liệu trên trang chính thức để đối chiếu nhận diện đơn vị logistics, SSCC và nhãn trong kiểm soát bàn giao. Không mặc định SSCC của đơn vị chứa chính là mã kiện hoặc mã vận đơn.
4. [ISO — ISO 9001:2015, mục 8.7 về kiểm soát đầu ra không phù hợp](https://www.iso.org/): Tra theo số hiệu tiêu chuẩn để đối chiếu nguyên tắc nhận diện, kiểm soát, ghi nhận quyết định xử lý và thẩm quyền đối với đầu ra không phù hợp. Đây là nền tảng quản lý chất lượng, không quy định thay doanh nghiệp các mã trạng thái hay thời hạn 10 phút trong ví dụ.
