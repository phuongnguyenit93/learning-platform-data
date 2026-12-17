# Đối chiếu định kỳ dữ liệu hệ thống với bảng kê và hàng thực tế

> **Trọng tâm bài học:** Đối chiếu theo từng mã kiện, từng lần bàn giao và từng nghĩa vụ COD trong cùng phạm vi, cùng mốc chốt, thay vì chỉ so tổng số. **Nguyên tắc cốt lõi:** Mỗi sai khác phải được giải thích bằng nhật ký quét, chứng từ và kiểm đếm hợp lệ; không sửa trạng thái hoặc bù tiền chỉ để báo cáo hết chênh lệch.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để chọn đúng khóa đối chiếu hàng và tiền.
- Thiết lập phạm vi, mốc chốt và cửa sổ nhận muộn để tái lập cùng một kỳ đối chiếu.
- Tính tập thiếu, thừa, khớp mã và chênh lệch ròng sau khi loại trùng sự kiện hợp lệ.
- Phân tích sai khác do mất kết nối, cập nhật sai thứ tự, giao một phần và lệch COD mà không quy kết trách nhiệm thiếu bằng chứng.
- Viết tiêu chí nghiệm thu cho báo cáo phiên bản, hồ sơ ngoại lệ và điều kiện đóng kỳ có thể kiểm chứng.

Trong logistics, cùng một kiện hàng có thể xuất hiện trong hệ thống kho, bảng kê trung chuyển, ứng dụng giao nhận và biên bản bàn giao với những trạng thái khác nhau. Chênh lệch không tự chứng minh hàng đã mất hoặc nhân viên đã thu thiếu tiền. Nó có thể đến từ quét trùng, gửi dữ liệu muộn, bàn giao chưa được xác nhận hoặc đếm sai đơn vị.

Đối chiếu định kỳ là quy trình tái lập **cùng một phạm vi, cùng một thời điểm và cùng một đơn vị nghiệp vụ** để so sánh dữ liệu hệ thống, chứng từ và thực tế. Mục tiêu là tìm ra từng sai khác cần giải thích, xác định ai đang chịu trách nhiệm và khép lại sai khác bằng bằng chứng có thể kiểm tra lại. Không phải làm cho ba con số trông giống nhau bằng cách sửa dữ liệu cho khớp.

Phạm vi thực hành là hàng hóa thông thường, không nguy hiểm; mọi bước tra cứu, kiểm đếm và điều chỉnh chỉ do vai trò được phân quyền thực hiện.

Bài học tập trung vào phân tích nghiệp vụ logistics: kiểm đếm tại kho và điểm trung chuyển, bàn giao cho tuyến giao nhận, xác nhận giao hàng, đối chiếu thu hộ COD và hàng hoàn. Các mã, số tiền và ngưỡng thời gian trong ví dụ đều là dữ liệu giả lập để học, không phải quy định áp dụng chung cho doanh nghiệp.

## 1. Xác định đúng đối tượng trước khi đối chiếu

### 1.1. Bốn đối tượng không được dùng thay thế nhau

| Đối tượng | Ý nghĩa trong bài | Câu hỏi đối chiếu tiêu biểu |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người gửi hoặc khách mua | Đơn đã giao đủ số kiện hoặc mặt hàng theo cam kết chưa? |
| Kiện hàng | Đơn vị hàng vật lý được nhận diện để lưu kho, quét và bàn giao | Kiện này đang ở đâu, ai nhận trách nhiệm gần nhất? |
| Vận đơn | Hồ sơ vận chuyển và mã theo dõi gắn với phạm vi dịch vụ đã thỏa thuận | Trạng thái vận chuyển có phù hợp các sự kiện và bằng chứng không? |
| Lần giao | Một lần thực hiện giao nhận cụ thể, có thời điểm và kết quả riêng | Lần giao này thành công, thất bại hay giao một phần; có phát sinh thu tiền không? |

Không mặc định quan hệ một-một giữa các đối tượng. Một đơn có thể tách thành hai kiện; một vận đơn có thể quản lý nhiều kiện nếu mô hình của doanh nghiệp cho phép; một vận đơn có thể có nhiều lần giao. Khi thiết kế yêu cầu, BA phải làm rõ quan hệ thực tế và cách lưu lịch sử thay đổi.

Ví dụ: đơn `DH-201` có hai kiện `K-201`, `K-202`, cùng nằm trên vận đơn `VD-201`. Trong lần giao `LG-201-01`, chỉ `K-201` được giao theo chính sách cho phép giao từng kiện. Không được tính là hai đơn, không được ghi toàn bộ vận đơn đã giao xong, và không được đóng lần giao tiếp theo của `K-202` theo kết quả của `K-201`.

Nếu doanh nghiệp chỉ cho giao nguyên vận đơn, kết quả nhận một trong hai kiện là ngoại lệ cần xử lý theo chính sách đó, không tự hợp thức hóa thành giao một phần. Giao một phần theo kiện cũng không mặc nhiên cho phép mở kiện để giao một phần nội dung bên trong.

### 1.2. Bảng kê không phải hàng thực tế

Một bảng kê có thể biểu diễn:

- Danh sách **dự kiến** xuất kho hoặc đưa lên xe.
- Danh sách đã quét khi chất hàng.
- Danh sách bên giao đã xác nhận.
- Danh sách hai bên đã xác nhận bàn giao.
- Bản sửa đổi thay thế một phiên bản trước.

Các loại trên có giá trị nghiệp vụ khác nhau. Kiện có trên bảng kê dự kiến không có nghĩa kiện đã rời kho. Bảng kê hai bên ký có thể là bằng chứng chuyển trách nhiệm, nhưng vẫn cần kiểm tra đúng mã kiện, đúng phiên bản, số lượng, tình trạng và ngoại lệ ghi kèm. Chữ ký trên tổng số không đủ để tự kết luận chính xác kiện nào đã được giao nếu danh sách chi tiết thiếu.

BA cần định nghĩa rõ với vận hành: sự kiện nào làm tăng hoặc giảm tồn tại điểm, sự kiện nào chuyển trách nhiệm, và chứng từ nào xác nhận mỗi việc. Không dùng một trạng thái chung như “đã xử lý” để thay cho cả ba.

## 2. Thiết lập hợp đồng đối chiếu

Trước khi viết báo cáo, thống nhất một “hợp đồng đối chiếu” giữa kho, trung chuyển, giao nhận, tài chính và nhóm quản trị dữ liệu. Đây là các quy tắc để mọi bên đọc cùng một kết quả.

| Thành phần | Nội dung phải chốt | Hậu quả nếu bỏ qua |
|---|---|---|
| Phạm vi địa điểm | Kho, khu vực, vị trí cách ly, xe đang thuộc phạm vi nào | Kiện trên xe bị tính vừa ở kho vừa trên tuyến |
| Đơn vị đếm | Kiện riêng lẻ, bao chứa hay pallet; cách liên kết cha-con | Một bao và các kiện bên trong bị cộng hai lần |
| Mốc cắt dữ liệu | Giờ, ngày, múi giờ và quy tắc sự kiện đúng tại mốc cắt | Hai báo cáo cùng tên nhưng khác tập giao dịch |
| Mốc nhận bổ sung | Chờ sự kiện gửi muộn đến lúc nào, phát hành lại ra sao | Chênh lệch tạm thời bị kết luận thành mất hàng |
| Nguồn đối chiếu | Hệ thống nào, chứng từ phiên bản nào, số kiểm đếm nào | Không tái lập được kết quả |
| Quy tắc trạng thái | Trạng thái nào biểu thị hiện diện, đang đi, đã giao, hàng hoàn | Hàng “yêu cầu hoàn” bị tính là đã về kho |
| Tiêu chuẩn bằng chứng | Nhật ký quét, xác nhận bàn giao, POD, chứng từ tiền | Đóng ngoại lệ chỉ bằng lời giải thích |
| Chủ xử lý và hạn | Ai tiếp nhận, ai xác minh, ai phê duyệt, khi nào báo quá hạn | Sai khác tồn tại qua nhiều ca không có người chịu trách nhiệm |

### 2.1. Phân biệt thời điểm xảy ra và thời điểm hệ thống nhận

Tối thiểu cần phân biệt:

- `event_time`: thời điểm nghiệp vụ được ghi nhận là xảy ra tại nguồn.
- `received_time`: thời điểm hệ thống trung tâm nhận sự kiện.
- Thời điểm xác nhận bàn giao và thời điểm kiểm đếm, nếu khác thời điểm quét.
- Mốc chốt kỳ và thời điểm phát hành báo cáo.

Một sự kiện rời kho xảy ra lúc 17:52 nhưng thiết bị mất kết nối, đến 18:12 mới gửi lên. Báo cáo chốt kỳ 18:00 lập lúc 18:01 khác báo cáo cùng kỳ lập lúc 18:20. Không nên gọi một trong hai là “sai” mà không nói báo cáo có nhận dữ liệu gửi muộn hay không.

Có thể quy định trong tình huống học tập:

1. Chốt hiện trạng nghiệp vụ tại 18:00, tính cả sự kiện hợp lệ xảy ra đúng 18:00.
2. Phát hành bản sơ bộ ngay sau mốc chốt.
3. Nhận bổ sung dữ liệu gửi muộn đến 18:20 để lập bản xác nhận.
4. Sự kiện đến sau 18:20 vẫn được điều tra. Nếu ảnh hưởng kỳ đã chốt thì phát hành bản điều chỉnh có liên kết bản cũ, không âm thầm thay báo cáo đã dùng để bàn giao.

Không tin tuyệt đối đồng hồ thiết bị. Thời điểm bất thường phải được đối chiếu với biên bản, nhật ký cổng, chuyến xe hoặc xác nhận hợp lệ khác. Chờ hết cửa sổ nhận muộn cũng không phải bằng chứng rằng tất cả thiết bị đã đồng bộ; cần biết còn thiết bị hay lô dữ liệu nào chưa gửi xong.

### 2.2. Giữ chuyển động vật lý và số đếm cùng một mốc

Nếu kiểm đếm từ 17:55 đến 18:05, có hai cách tổ chức:

- Tạm dừng xuất nhập trong khu vực kiểm đếm, ghi nhận thời gian bắt đầu và kết thúc.
- Nếu không thể dừng, ghi riêng các chuyển động trong lúc đếm rồi quy đổi số đếm về mốc chốt. Không trừ hoặc cộng tùy ý theo cảm nhận.

Mọi bao chứa cần được quy đổi theo cấu trúc đã xác nhận. Không mở bao chỉ để lấy số lượng nếu quy trình bảo quản hoặc bàn giao không cho phép; chuyển sang bước kiểm tra được ủy quyền và ghi rõ giới hạn kiểm đếm.

## 3. Mô hình dữ liệu phục vụ truy vết sai khác

Không nhất thiết mọi hệ thống phải dùng cùng một tên cột, nhưng kết quả đối chiếu cần đủ thông tin sau:

| Nhóm | Trường nghiệp vụ cần có |
|---|---|
| Nhận diện | Mã kiện; mã vận đơn; mã đơn liên quan; mã lần giao khi có; mã bao hoặc pallet nếu áp dụng |
| Vị trí và trách nhiệm | Điểm đi, điểm đến, vị trí hiện tại, bên giao, bên nhận, đơn vị chịu trách nhiệm theo sự kiện hợp lệ gần nhất |
| Sự kiện | Mã sự kiện nguồn, loại quét, thời điểm xảy ra, thời điểm nhận, thiết bị hoặc nguồn, tham chiếu sự kiện bị sửa |
| Bảng kê | Mã bảng kê, chuyến, phiên bản, trạng thái dự kiến/đã xác nhận, dòng chi tiết và ngoại lệ |
| Kiểm đếm | Mã đợt đếm, phạm vi, mốc thời gian, người đếm, người xác minh, tình trạng kiện |
| Giao hàng | Mã lần giao, kết quả từng kiện, bằng chứng giao hàng (POD), quy tắc giao một phần được áp dụng |
| COD | Số phải thu, số đã xác nhận thu, số kê khai, số đã nộp được xác nhận, loại tiền, hạn nộp, tham chiếu chứng từ |

Khóa đối chiếu phụ thuộc nghiệp vụ:

- Hiện diện tại kho: mã kiện cùng phạm vi địa điểm và mốc chốt.
- Bàn giao: mã kiện cùng lần bàn giao hoặc chuyến và bảng kê xác nhận.
- Kết quả giao: mã kiện cùng mã lần giao, không chỉ mã vận đơn.
- Thu tiền: nghĩa vụ thu và giao dịch tiền liên quan, không chỉ số tiền bằng nhau.

Trước khi kết luận “không tìm thấy”, cần kiểm tra chất lượng mã: ký tự thừa, mã bị nhập nhầm, mã cũ sau đổi nhãn, mã dùng lại không hợp lệ. Việc chuẩn hóa phải có quy tắc. Không bỏ tùy tiện số 0 đầu mã hoặc ghép hai kiện chỉ vì mã gần giống nhau. Khi có đổi nhãn hợp lệ, lưu liên kết mã cũ-mã mới và bằng chứng, không đếm thành hai kiện.

### Không suy tồn kho bằng trạng thái cuối cùng nhận được

Một bản tin cũ gửi muộn có thể đến sau bản tin mới. Sắp theo `received_time` rồi lấy dòng cuối dễ làm kiện “quay lại kho” trên màn hình dù đã bàn giao ra ngoài. Cần tái dựng chuỗi sự kiện theo quy tắc chuyển trạng thái, thời điểm nghiệp vụ, liên kết bàn giao và bằng chứng xác nhận.

Tương tự, trạng thái “đang hoàn” chỉ nói về luồng xử lý. Kiện chỉ được tính đã nhận về kho hoàn khi có nghiệp vụ nhận thực tế hợp lệ. Trạng thái dịch vụ, vị trí vật lý và bên chịu trách nhiệm nên là các khía cạnh liên quan nhưng không đồng nhất.

## 4. Đối chiếu ba chiều và kiểm tra chuyển động

### 4.1. Bắt đầu từ danh sách chi tiết, không chỉ tổng số

Với một điểm kho tại mốc chốt, ký hiệu:

- `S`: tập mã kiện hệ thống xác định phải đang có tại điểm.
- `P`: tập mã kiện thực tế đã kiểm đếm tại điểm, quy về cùng mốc.
- `M`: tập mã kiện từ chứng từ liên quan, tách theo loại nghiệp vụ nhận, xuất hoặc bàn giao; không gộp mọi bảng kê thành một tập không có ngữ nghĩa.

Các nhóm cơ bản:

```text
Có trên hệ thống nhưng không thấy thực tế: S \ P
Có thực tế nhưng hệ thống chưa ghi nhận tại điểm: P \ S
Có trên cả hai: S ∩ P
```

Sau đó dùng bảng kê và bằng chứng để giải thích từng nhóm. Một kiện thuộc `S ∩ P` vẫn có thể sai tình trạng, sai người chịu trách nhiệm hoặc sai vị trí lưu. Vì vậy “khớp mã kiện” là một tầng kiểm tra, không phải kết luận khớp toàn bộ.

Ví dụ: hệ thống có 100 kiện, thực tế cũng 100 kiện, nhưng có hai kiện thiếu và hai kiện thừa khác mã. Chênh lệch tổng bằng 0, còn sai khác nhận diện là bốn kiện. Báo cáo chỉ có cột “thực tế trừ hệ thống” sẽ che khuất vấn đề.

### 4.2. Kiểm tra phương trình tồn theo nghiệp vụ đã xác nhận

```text
Tồn cuối kỳ kỳ vọng
= Tồn đầu kỳ đã xác nhận
+ Nhận vào hợp lệ trong kỳ
- Bàn giao ra hợp lệ trong kỳ
+/- Điều chỉnh nghiệp vụ đã được phê duyệt, nếu có
```

Các tập chuyển động phải loại trùng và phân biệt chuyển giữa vị trí nội bộ với ra khỏi điểm. Chuyển kiện từ khu nhận sang khu chia trong cùng kho không phải xuất khỏi kho. Phát hiện kiểm đếm thiếu chưa phải là một nghiệp vụ xuất. Không thêm dòng điều chỉnh chỉ để phương trình cân.

Đối với hàng hoàn, quy tắc vẫn dựa vào nhận và bàn giao thực tế. Không cộng một kiện vừa vào tồn giao thông thường vừa vào tồn hoàn chỉ vì có hai trạng thái trên hai hệ thống.

### 4.3. Các tầng khớp cần thể hiện riêng

| Tầng | Ví dụ điều kiện khớp |
|---|---|
| Nhận diện | Đúng tập mã kiện, không đếm trùng bao và kiện con |
| Số lượng và tình trạng | Đúng số đơn vị, ghi nhận rách vỡ hoặc thiếu niêm phong nếu có |
| Vị trí | Có ở đúng điểm, khu vực hoặc phương tiện theo phạm vi |
| Trách nhiệm | Có bằng chứng chuyển trách nhiệm giữa bên giao và bên nhận |
| Trạng thái dịch vụ | Kết quả giao/hoàn phù hợp từng kiện và từng lần giao |
| Tiền | Nghĩa vụ COD, xác nhận thu, kê khai và nộp tiền liên kết được |

Một hồ sơ có thể khớp số lượng nhưng chưa khớp trách nhiệm. Kết quả đối chiếu phải giữ được sự khác biệt này thay vì chỉ có cờ “khớp/không khớp”.

## 5. Quy trình vận hành một kỳ đối chiếu

Sơ đồ sau thể hiện các cổng kiểm soát trước khi một kỳ được coi là đã khớp hoặc chốt có ngoại lệ:

```mermaid
flowchart TD
    A["Chốt phạm vi, mốc và phiên bản nguồn"] --> B["Kiểm tra nguồn đã đồng bộ và chất lượng mã"]
    B --> C["Loại trùng sự kiện và dựng tồn kỳ vọng"]
    C --> D["Đối chiếu từng kiện với đếm thực tế và bảng kê"]
    D --> E{"Có sai khác hoặc thiếu bằng chứng?"}
    E -->|Có| F["Mở hồ sơ, giao người xử lý và hạn cập nhật"]
    F --> G["Xác minh hoặc điều chỉnh có phê duyệt"]
    G --> H["Chạy lại phạm vi bị ảnh hưởng"]
    H --> I{"Đủ điều kiện khép mọi ngoại lệ?"}
    I -->|Có| J["Chốt bản đã khớp, lưu bằng chứng"]
    E -->|Không| J
    I -->|Không| K{"Cho phép chốt có ngoại lệ?"}
    K -->|Có| L["Chốt có ngoại lệ, giữ hồ sơ mở và hạn xử lý"]
    K -->|Không| F
```

Chạy lại có thể làm giảm sai khác nhưng không tự chứng minh đã tìm thấy hàng. Nếu nguồn còn thiếu hoặc có hồ sơ mở, phải nêu rõ trên báo cáo; chỉ dùng nhánh chốt có ngoại lệ khi quy trình đã cho phép.

### Bước 1: Mở kỳ và ghi nhận nguồn

Xác định điểm kho, ca, mốc chốt, đơn vị đếm và người phụ trách. Lưu tham chiếu phiên bản dữ liệu hệ thống, bảng kê và biên bản kiểm đếm. Kiểm tra các điểm giao nhận hoặc thiết bị còn chưa đồng bộ. Nguồn thiếu phải được đánh dấu “chưa đủ dữ liệu”, không chuyển thành “không phát sinh”.

### Bước 2: Chuẩn hóa và loại trùng có kiểm soát

Đưa dữ liệu về cùng cách biểu diễn mã, múi giờ và loại tiền. Gửi lại cùng một mã sự kiện từ cùng nguồn không được tính là chuyển động mới. Nếu hai sự kiện có mã khác nhưng cùng mô tả một việc, đánh dấu nghi trùng và xác minh quy tắc; không xóa chỉ vì chúng gần nhau về thời gian.

Một kiện có thể được quét hợp lệ nhiều lần tại các công đoạn khác nhau. Quét nhận, quét chia, quét chất xe không phải ba kiện và cũng không phải ba sự kiện trùng.

### Bước 3: Lập số kỳ vọng và kiểm đếm

Tái dựng hiện diện theo các chuyển động hợp lệ, rồi đối chiếu mã kiện với thực tế. Tổ chức đếm lại độc lập đối với chênh lệch quan trọng. Nếu kiện không được tiếp cận để đếm, nêu rõ phần chưa kiểm, không ghi “đã kiểm đủ”.

### Bước 4: Phân loại sai khác và khoanh phạm vi

Tách thiếu, thừa, sai vị trí, sai trạng thái, thiếu xác nhận bàn giao, thiếu POD và lệch tiền. Một kiện có thể có nhiều dấu hiệu, nhưng cần liên kết về cùng hồ sơ gốc để tránh nhiều nhóm cùng sửa một việc.

Kiểm tra điểm bàn giao gần nhất, điểm liên quan và chứng từ trong phạm vi được phép. Bên giữ hồ sơ điều tra không mặc nhiên là bên chịu trách nhiệm mất hàng. Trách nhiệm phải được xác nhận từ chuỗi bàn giao và quy định nghiệp vụ.

### Bước 5: Xử lý và xác minh lại

Người vận hành bổ sung bằng chứng hoặc sửa nghiệp vụ theo thẩm quyền. Các điều chỉnh phải lưu giá trị trước-sau, lý do, nguồn chứng minh, người thực hiện và người duyệt khi cần. Không tạo POD thay cho bằng chứng chưa có, không sửa thời điểm nguồn để biến dữ liệu gửi muộn thành dữ liệu đúng giờ.

Chạy lại đúng phạm vi đối chiếu bị ảnh hưởng. Kiểm tra cả hệ thống nhận và hệ thống phát, vì sửa tại kho chưa chắc đã cập nhật sang giao nhận hoặc tài chính.

### Bước 6: Chốt kỳ hoặc chốt có ngoại lệ

Kết quả cần nêu số đã khớp, các hồ sơ chưa khép lại, giá trị ảnh hưởng, người xử lý và hạn tiếp theo. Nếu nghiệp vụ cho phép chốt có ngoại lệ, việc chốt kỳ không đồng nghĩa các ngoại lệ đã hết. Ngoại lệ được chuyển tiếp phải giữ mã và lịch sử, không tạo hồ sơ mới mỗi ngày để mất dấu tuổi tồn đọng.

## 6. Phân loại sai khác và nguyên tắc xử lý

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hướng xử lý phù hợp |
|---|---|---|
| Có trên hệ thống, không thấy hàng | Đếm sót, sai vị trí, đã bàn giao nhưng chưa đồng bộ, thiếu thực sự | Đếm lại, tra lịch sử và chứng từ, lập hồ sơ thiếu nếu chưa giải thích được |
| Có hàng, chưa có trên hệ thống | Nhận chưa quét, dữ liệu gửi muộn, sai điểm, sai mã | Xác nhận nguồn nhận và mã, xử lý nghiệp vụ nhận hợp lệ; không tự nhận sở hữu từ một lần nhìn thấy |
| Trên bảng kê dự kiến nhưng không được chất xe | Bị giữ xử lý, đổi chuyến, lỗi nhãn | Ghi nhận ngoại lệ và phiên bản bảng kê phù hợp; không ghi đã rời kho |
| Bên giao xác nhận, bên nhận chưa xác nhận | Dữ liệu chưa gửi, tranh chấp số lượng, bàn giao chưa hoàn thành | Kiểm tra từng dòng, thời điểm và bên ký; giữ trạng thái chưa xác nhận nếu thiếu bằng chứng |
| Nhiều dòng quét một kiện | Gửi lại bản tin hoặc nhiều công đoạn hợp lệ | Tách trùng kỹ thuật khỏi nhiều nghiệp vụ thật; không tăng tồn theo số dòng |
| Trạng thái đi lùi | Sự kiện cũ đến muộn, sửa nghiệp vụ, sai liên kết | Đánh giá chuỗi sự kiện; chỉ đổi trạng thái theo quy tắc và bằng chứng hợp lệ |
| Đã báo giao, thiếu POD cần thiết | Thiếu đồng bộ hoặc chưa đủ chứng minh giao | Theo dõi thiếu bằng chứng riêng; không tự coi là đã giao được xác minh |
| Đã yêu cầu hoàn, chưa nhận hàng hoàn | Kiện còn trên tuyến hoặc điểm trung gian | Theo dõi hàng đang hoàn, không cộng vào tồn kho hoàn |
| COD kê khai khác nghĩa vụ | Giao một phần, thu sai, hoàn tiền, liên kết nhầm lần giao | Đối chiếu từng nghĩa vụ và giao dịch, tách khoản chờ xác minh |
| COD đã thu nhưng chưa nộp đủ | Chưa đến hạn, chờ xác nhận thanh toán hoặc thiếu nộp | Phân biệt chưa đến hạn, đang chờ xác nhận và đã quá hạn; không quy kết khi chưa xác minh |

Không dùng ngưỡng dung sai để bỏ qua một kiện không rõ trách nhiệm. Ngưỡng phục vụ ưu tiên xử lý hoặc phê duyệt chênh lệch đã giải thích, không thay cho truy vết. Với tiền, mọi quy tắc làm tròn và dung sai phải theo loại tiền và chính sách được duyệt; không bù một khoản thừa của người này cho khoản thiếu của người khác.

## 7. Sản phẩm mẫu: chốt tồn tại điểm trung chuyển

### 7.1. Dữ kiện tại mốc chốt

Điểm `H-01` đối chiếu ca tại 18:00. Các mốc trong ví dụ H-01 cùng một ngày mô phỏng, theo giờ Việt Nam (UTC+07:00). Trong mẫu này, quy trình được duyệt cho phép chốt có ngoại lệ; hồ sơ thiếu chưa rõ nguyên nhân do trưởng ca phụ trách, cập nhật tiếp lúc 19:00. Kiểm đếm trong khu vực được tạm dừng xuất nhập từ 17:55 đến 18:05, nên tập đã đếm đại diện hiện diện tại 18:00. Không phát sinh chuyển động vật lý trong khoảng dừng. Báo cáo sơ bộ dùng dữ liệu đã nhận đến 18:00; cửa sổ nhận muộn cho bản xác nhận kết thúc 18:20.

| Nguồn | Tập mã kiện |
|---|---|
| Hệ thống tại bản sơ bộ | `K-101`, `K-102`, `K-103`, `K-104`, `K-105`, `K-106`, `K-107`, `K-108` |
| Kiểm đếm vật lý | `K-101`, `K-102`, `K-103`, `K-104`, `K-105`, `K-106`, `K-109` |

Bản sơ bộ có tám kiện kỳ vọng, bảy kiện thực tế. Nhưng không được kết luận “thiếu một kiện” rồi kết thúc:

- Sáu mã cùng có ở hai tập: `K-101` đến `K-106`.
- Hai mã có trên hệ thống nhưng không thấy: `K-107`, `K-108`.
- Một mã thấy thực tế nhưng chưa có trên hệ thống tại điểm: `K-109`.
- Tổng số mã sai khác là ba; chênh lệch ròng thực tế trừ hệ thống là âm một.

Nhật ký của `K-106` có một sự kiện nhận với cùng mã nguồn được gửi lại hai lần. Đây vẫn chỉ là một nghiệp vụ nhận và một kiện, không phải ba kiện.

### 7.2. Dữ liệu gửi muộn và bằng chứng bàn giao

Đến 18:20, có thêm hai hồ sơ đã xác minh:

| Kiện | Sự kiện thực tế | Bằng chứng và thời điểm nhận dữ liệu | Tác động đến tập kỳ vọng tại 18:00 |
|---|---|---|---|
| `K-108` | Đã bàn giao ra khỏi `H-01` lúc 17:52 | Bảng kê `BK-X17` đúng phiên bản, có chi tiết kiện và xác nhận hai bên; sự kiện nhận lên trung tâm lúc 18:12 | Loại khỏi tồn kỳ vọng của `H-01` |
| `K-109` | Được nhận vào `H-01` lúc 17:43 | Biên bản nhận `BB-N03` có chi tiết và xác nhận; sự kiện nhận lên trung tâm lúc 18:10 | Bổ sung vào tồn kỳ vọng của `H-01` |

Hai sự kiện xảy ra trước lúc tạm dừng kiểm đếm. Chúng thay đổi thông tin mà hệ thống biết về mốc 18:00, không làm thay đổi hàng vật lý trong lúc đếm.

Tập kỳ vọng ở bản xác nhận là `K-101` đến `K-107` và `K-109`: vẫn tám kiện. Tập thực tế vẫn bảy kiện. Sau đối chiếu chứng từ, còn một sai khác chưa giải thích là `K-107`.

Kết quả đúng cần nói được cả hai ý:

1. `K-108` và `K-109` là hai sai khác sơ bộ được giải thích bằng dữ liệu gửi muộn hợp lệ, không phải tự động ghi mất hoặc ghi thừa hàng.
2. `K-107` vẫn chưa thấy sau đếm lại và chưa có bằng chứng bàn giao ra. Mở hồ sơ thiếu hàng để tìm kiếm và xác minh trách nhiệm; chưa kết luận nguyên nhân hay người có lỗi.

### 7.3. Một hồ sơ sai khác cần ghi gì?

```text
Mã hồ sơ: CL-H01-001
Kỳ: ca chốt 18:00 tại H-01, bản xác nhận 18:20
Đối tượng: kiện K-107
Dấu hiệu: có trong tập kỳ vọng, không có trong tập đã đếm lại
Bằng chứng hiện có: phiên bản tồn, lịch sử nhận, biên bản đếm lại
Bằng chứng còn thiếu: vị trí hiện tại hoặc bàn giao ra hợp lệ
Người xử lý: trưởng ca H-01
Bước tiếp theo: kiểm tra khu ngoại lệ và bàn giao liên quan trong phạm vi được phép
Trạng thái: đang xác minh
Hạn cập nhật: 19:00 cùng ngày, theo giả định quy định ca của mẫu
Điều kiện đóng: xác định được hàng và cập nhật nghiệp vụ hợp lệ,
hoặc hoàn tất quy trình xử lý thiếu được phê duyệt, có liên kết kết quả cuối
```

Một kết quả xử lý thiếu được phê duyệt vẫn có thể để lại thiệt hại hoặc nghĩa vụ bồi hoàn. Không đổi nhãn kết quả thành “khớp thực tế” nếu hàng không được tìm thấy.

### 7.4. Báo cáo đầu ra và điều kiện nghiệm thu

Báo cáo xác nhận lúc 18:20 phải liên kết được bản sơ bộ, nguồn bổ sung và hồ sơ còn mở. Hai bản dưới đây là đầu ra minh họa cho chính tình huống này, không phải chứng từ thật.

| Nội dung báo cáo | Bản sơ bộ 18:00 | Bản xác nhận 18:20 |
|---|---|---|
| Phạm vi | H-01, mốc chốt 18:00, đơn vị kiện | Không đổi phạm vi và mốc chốt |
| Tập kỳ vọng | K-101 đến K-108: 8 kiện | K-101 đến K-107 và K-109: 8 kiện |
| Kiểm đếm đã quy mốc | K-101 đến K-106 và K-109: 7 kiện | Giữ nguyên biên bản đếm; không tạo lần đếm giả |
| Khớp mã | 6 kiện | 7 kiện |
| Thiếu theo tập kỳ vọng | K-107, K-108 | K-107 |
| Hiện diện ngoài tập kỳ vọng | K-109 | Không còn |
| Chênh lệch ròng thực tế trừ kỳ vọng | -1 kiện | -1 kiện |
| Giải thích thay đổi | Chờ kiểm tra nguồn gửi muộn | BK-X17 xác nhận ra của K-108; BB-N03 xác nhận vào của K-109 |
| Hồ sơ và kết quả kỳ | 3 mã cần đối chiếu | Chốt có ngoại lệ CL-H01-001; trưởng ca cập nhật lúc 19:00 |

Bộ tiêu chí nghiệm thu của sản phẩm mẫu:

1. **Cùng phạm vi:** Cho trước hai bản báo cáo H-01, khi mở phần nguồn, phải xem được cùng mốc chốt 18:00 và cùng biên bản kiểm đếm; nguồn bổ sung chỉ thay tập kỳ vọng của bản xác nhận.
2. **Gửi muộn và gửi lại:** Cho trước hai bằng chứng hợp lệ của K-108, K-109, khi xử lý đến 18:20, hệ thống loại K-108 và thêm K-109 đúng một lần. Gửi lại sự kiện nhận của K-106 không tăng số kiện hoặc chuyển động.
3. **Không đóng sai khác bằng số ròng:** Cho trước K-107 chưa tìm thấy sau đếm lại, khi chốt ca theo chính sách mẫu, kết quả phải là “chốt có ngoại lệ”, giữ hồ sơ CL-H01-001 mở cùng bằng chứng, người xử lý và hạn; không hiển thị “đã khớp toàn bộ”.
4. **Ngoại lệ sau cửa sổ:** Nếu sau 18:20 mới có bằng chứng ảnh hưởng tồn tại 18:00, người được phân quyền xác minh rồi phát hành bản điều chỉnh có liên kết bản trước. Bản 18:20 vẫn truy xuất được; việc nhận một bản tin không tự xóa hồ sơ thiếu.

### 7.5. Vì sao thiết kế như vậy?

- **Giữ cùng mốc kiểm đếm và ghi phiên bản:** Hai bản khác nhau về dữ liệu đã nhận, không khác nhau về hàng đã đếm. Cách này giúp trưởng ca giải thích được thay đổi mà không tổ chức lại một cuộc kiểm đếm chỉ để sửa báo cáo.
- **Tách tập mã khỏi chênh lệch ròng:** Cả hai bản đều chênh -1 nhưng bản đầu có ba mã sai khác, bản sau còn một. Lưu từng tập mã giúp thấy công việc đã giải quyết và hồ sơ nào thật sự còn cần tìm hàng.
- **Tách người xử lý khỏi kết luận trách nhiệm:** Trưởng ca nhận nhiệm vụ xác minh K-107 không có nghĩa trưởng ca gây thiếu. Bằng chứng bàn giao gần nhất và kết quả điều tra mới là căn cứ xử lý trách nhiệm.
- **Giữ ngoại lệ khi chốt ca:** Vận hành ca sau có thể tiếp tục nhưng vẫn biết phải theo dõi K-107. Sự kiện đến muộn sau cửa sổ được xử lý bằng bản điều chỉnh, không làm mất dấu bản đã dùng bàn giao.

## 8. Đối chiếu giao một phần và tiền COD

Đối chiếu hàng và đối chiếu tiền liên quan nhau, nhưng không thể dùng một bên thay cho bên còn lại. Có POD không chứng minh đã nộp tiền; có giao dịch nộp tiền không chứng minh tất cả kiện đã giao.

### 8.1. Chuỗi cần nối được

```text
Kết quả từng kiện trong từng lần giao
→ Nghĩa vụ COD phát sinh theo chính sách
→ Xác nhận số đã thu và phương thức thu
→ Bảng kê nộp tiền của người/tuyến tương ứng
→ Chứng từ nhận tiền hoặc thanh toán đã được xác nhận
→ Khoản còn phải xử lý
```

Phải tách ít nhất ba chênh lệch:

- **Chênh thu:** số đã xác nhận thu so với số phải thu hợp lệ.
- **Chênh kê khai:** bảng kê so với số đã xác nhận thu.
- **Chênh nộp:** số đến hạn phải nộp so với số nộp đã được xác nhận.

Các số trên là các tầng kiểm soát khác nhau. Không cộng cả ba thành “tổng tiền thiếu” vì có thể đếm nhiều lần cùng một vấn đề.

Khi so sánh phải cùng loại tiền và cùng phạm vi kỳ. Khoản chưa đến hạn, khoản đang chờ ngân hàng xác nhận và khoản đã quá hạn là các nhóm riêng. Ảnh chuyển khoản hoặc trạng thái do người nộp tự khai không tự thay thế xác nhận tiền nhận. Phí, hoàn tiền và điều chỉnh hợp lệ phải thể hiện riêng theo quy tắc; không khấu trừ ngầm để cân COD.

### 8.2. Ví dụ độc lập với lô hàng tại `H-01`

Các số dưới đây là VND, không có phí khấu trừ, hoàn tiền hay dư đầu kỳ. Mọi khoản đã thu trong bảng đều đến hạn nộp trước hoặc tại 18:00.

Đơn `DH-201` có COD toàn đơn 300.000 đồng, gồm hai kiện. Chính sách được duyệt cho phép giao từng kiện, với nghĩa vụ đã xác định trước: `K-201` là 180.000 đồng, `K-202` là 120.000 đồng. Đây là phân bổ được xác nhận theo nghiệp vụ, không phải phép chia đều do hệ thống tự thực hiện.

Trong `LG-201-01`, người nhận nhận `K-201`, có POD hợp lệ; `K-202` chưa giao và còn thuộc người giao theo bàn giao đã xác nhận. Vận đơn `VD-201` ở trạng thái giao một phần. Nghĩa vụ của lần giao này là 180.000 đồng, không phải 300.000 đồng. Không ghi `K-202` thất lạc chỉ vì không còn ở kho; cần kiểm tra nó trong danh sách hàng do người giao giữ.

| Lần giao | Kết quả hợp lệ | Phải thu | Đã xác nhận thu | Bảng kê | Nộp đã được xác nhận |
|---|---|---:|---:|---:|---:|
| `LG-201-01` | Giao `K-201`, chưa giao `K-202` | 180.000 | 180.000 | 180.000 | 170.000 |
| `LG-202-01` | Giao đủ một kiện thuộc đơn khác | 220.000 | 220.000 | 220.000 | 220.000 |
| `LG-203-01` | Không giao được, không thu tiền | 0 | 0 | 0 | 0 |
| **Tổng của riêng bảng này** | | **400.000** | **400.000** | **400.000** | **390.000** |

Kết luận:

- Chênh thu và chênh kê khai đều bằng 0 theo dữ kiện đã xác minh.
- Khoản đến hạn chưa nộp được xác nhận là 10.000 đồng, gắn với `LG-201-01` và hồ sơ nộp tiền tương ứng.
- 120.000 đồng của `K-202` chưa phát sinh nghĩa vụ thu trong lần giao này, không được gộp vào thiếu thu hoặc thiếu nộp.
- Chưa thể kết luận nguyên nhân 10.000 đồng. Cần xác minh chứng từ và quy tắc ghi nhận tiền trước khi xử lý trách nhiệm.

Nếu `K-202` được giao trong lần sau, nghĩa vụ 120.000 đồng phải gắn lần giao mới. Bản tin xác nhận lại `LG-201-01` không được tạo thêm khoản thu 180.000 đồng. Nếu hủy hoặc sửa kết quả giao, phải có nghiệp vụ điều chỉnh liên kết nghĩa vụ và giao dịch tiền, không xóa lịch sử lần trước.

## 9. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Những quy tắc sau minh họa cách biến kết quả phân tích thành yêu cầu có thể kiểm chứng. Doanh nghiệp cần chốt cụ thể vai trò phê duyệt, thời hạn và nguồn bằng chứng trước khi triển khai.

| Tình huống | Quy tắc | Tiêu chí nghiệm thu quan sát được |
|---|---|---|
| Gửi lại cùng sự kiện | Không phát sinh thêm chuyển động hoặc nghĩa vụ tiền | Khi nhận lại cùng mã sự kiện nguồn, số kiện và số phải thu không tăng; vẫn truy được các lần nhận dữ liệu |
| Hai mã sự kiện nghi trùng | Không tự xóa một sự kiện nghiệp vụ hợp lệ | Hệ thống giữ bằng chứng, đánh dấu nghi trùng theo quy tắc; người có thẩm quyền xác minh được kết quả xử lý |
| Mất kết nối | Thể hiện độ đầy đủ dữ liệu, không suy “không có giao dịch” | Báo cáo sơ bộ chỉ rõ nguồn chưa đồng bộ; sự kiện gửi lại hợp lệ được tính một lần vào kỳ phù hợp |
| Sự kiện đến sai thứ tự | Không ghi đè hiện diện hoặc trạng thái chỉ theo giờ nhận | Sự kiện nhận kho cũ đến sau bàn giao ra không tự đưa kiện trở lại tồn nếu chuỗi bằng chứng xác nhận đã ra |
| Giao một phần được phép | Ghi theo kiện và lần giao, giữ nghĩa vụ còn lại | Với hai kiện, giao một kiện không đóng cả vận đơn; COD của lần giao chỉ theo phần được phép thu |
| Thiếu POD bắt buộc | Tách kết quả khai báo khỏi mức đủ bằng chứng | Báo cáo nêu rõ đã báo giao nhưng chưa đủ bằng chứng; chỉ nâng mức xác nhận khi POD hợp lệ được liên kết |
| Chênh nộp COD | Không bù trừ tùy ý hoặc coi tiền chờ là đã nhận | Trường hợp 400.000 đến hạn và 390.000 xác nhận nhận cho ra 10.000 chờ xử lý; không tạo giao dịch bù giả |
| Gửi muộn sau chốt | Có bản điều chỉnh truy vết được | Người dùng xem được bản gốc, bản mới, lý do, thời điểm và các đối tượng bị ảnh hưởng |
| Đóng hồ sơ | Phải có kết quả và bằng chứng phù hợp | Không đóng chỉ bằng ghi chú “đã xử lý”; lưu người xác nhận, thời điểm và kết quả chạy lại hoặc quyết định xử lý thiếu |

Không nên để hệ thống tự đổi trạng thái hàng loạt chỉ để triệt tiêu báo cáo chênh lệch. Tự động hóa phù hợp với chuẩn hóa định dạng, đối sánh, phát hiện nghi trùng và xếp hồ sơ cho người xử lý; thay đổi trách nhiệm, hàng thiếu hoặc tiền vẫn tuân theo quy trình phê duyệt.

## 10. Nhịp đối chiếu, phân công và báo cáo

### 10.1. Chọn nhịp theo điểm chuyển trách nhiệm

- **Theo lần bàn giao:** xác nhận danh sách và ngoại lệ ngay giữa hai bên, trước khi tách trách nhiệm nếu quy trình yêu cầu.
- **Cuối ca:** kiểm tra kiện còn tại điểm, kiện trên tuyến, hàng chờ xử lý và bảng kê chưa khép lại.
- **Hằng ngày theo hạn nộp:** đối chiếu COD đến hạn, số nộp đã xác nhận và hồ sơ chờ thanh toán.
- **Kiểm đếm luân phiên hoặc định kỳ:** kiểm tra sâu vị trí, hàng tồn lâu và độ đúng của dữ liệu; không thay thế kiểm soát bàn giao từng lần.

Nhịp định kỳ không có nghĩa phải chờ đến cuối ngày mới xử lý sai khác đang cản bàn giao hoặc làm thất lạc trách nhiệm. Ngược lại, không cần báo động mỗi lần có bản tin chậm vài giây trong cửa sổ đồng bộ đã thống nhất.

### 10.2. Phân công theo quyền và bằng chứng

| Vai trò | Trách nhiệm chính |
|---|---|
| Nhân viên kho hoặc kiểm đếm | Đếm, ghi tình trạng, ghi ngoại lệ và bằng chứng tại điểm |
| Trưởng ca hoặc điều phối | Tổ chức đếm lại, liên hệ nội bộ đúng phạm vi, chỉ định người xử lý và bảo vệ hoạt động bàn giao |
| Giao nhận hoặc trung chuyển | Xác minh lần giao, POD, bàn giao và hàng đang giữ |
| Tài chính hoặc người nhận tiền | Xác nhận nghĩa vụ đến hạn, tiền thực nhận và chứng từ liên quan |
| Nhóm dữ liệu/tích hợp | Xác minh lô gửi, sự kiện trùng, lỗi ánh xạ, độ trễ; không thay người vận hành xác nhận hàng thực tế |
| Người có thẩm quyền phê duyệt | Duyệt điều chỉnh hoặc kết quả xử lý theo giới hạn trách nhiệm |

Người đếm và người xác minh độc lập giúp giảm rủi ro sai sót ở hồ sơ quan trọng. Quyền xem và quyền sửa nên tách theo nhiệm vụ. Báo cáo dùng mã tham chiếu và chỉ chia sẻ thông tin người nhận, POD hoặc chứng từ tiền trong phạm vi cần thiết; không sao chép dữ liệu cá nhân không phục vụ đối chiếu.

### 10.3. Báo cáo vừa đủ để hành động

Một báo cáo ca nên có:

1. Phạm vi, mốc chốt, phiên bản, thời điểm phát hành, nguồn còn thiếu.
2. Số kiện kỳ vọng, thực tế, khớp mã; thiếu và thừa tách riêng; phần chưa kiểm đếm.
3. Bảng kê chưa xác nhận, trạng thái chưa đủ bằng chứng và hàng đang trên tuyến/đang hoàn.
4. COD phải thu, đã thu, kê khai, đến hạn phải nộp, nộp đã xác nhận và các nhóm chênh lệch riêng.
5. Danh sách ngoại lệ có mã đối tượng, bằng chứng, người xử lý, tuổi hồ sơ, hạn và bước tiếp theo.
6. Các thay đổi so với bản trước, không chỉ tổng mới.

Chỉ số có thể theo dõi gồm tỷ lệ kiện có sai khác theo đúng tập kiểm, số hồ sơ quá hạn, tuổi hồ sơ, tỷ lệ bản tin gửi muộn và số bản điều chỉnh sau chốt. Nêu rõ mẫu số. Chẳng hạn “2% sai khác” không có ý nghĩa nếu không biết tính theo kiện, dòng quét, bảng kê hay đơn hàng. Tỷ lệ thấp cũng không thay thế xử lý một hồ sơ đang thiếu trách nhiệm bàn giao.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ so tổng: 6 kiện hệ thống và 6 kiện thực tế thì đóng khớp | Bỏ qua danh tính; có thể còn hai kiện thiếu và hai kiện thừa | So tập mã trước, ghi thiếu/thừa riêng. Sai: “6 = 6, đạt”; đúng: liệt kê từng mã sai khác rồi xét điều kiện chốt |
| Dùng bảng kê dự kiến để giảm tồn và chuyển trách nhiệm | Nhầm kế hoạch với bàn giao đã xảy ra; hàng còn kho nhưng bị gán cho tuyến | Chỉ dùng sự kiện bàn giao đáp ứng bằng chứng được duyệt; dòng chưa được hai bên xác nhận phải theo dõi ngoại lệ theo quy trình |
| Lấy trạng thái cuối theo giờ nhận hoặc cộng mỗi dòng quét thành một kiện | Bỏ qua gửi lại, gửi muộn và công đoạn khác nhau; tồn tăng giả hoặc trạng thái đi lùi | Đối chiếu mã sự kiện cùng nguồn để loại gửi lại; tái dựng theo chuỗi nghiệp vụ và bằng chứng, không xóa các lần quét hợp lệ ở công đoạn khác |
| Có POD một kiện thì đóng cả vận đơn và tính COD toàn đơn | Không liên kết kiện với lần giao và phân bổ đã duyệt; giao thiếu bị che, tiền phải thu bị thổi phồng | Kiểm tra kết quả từng kiện, POD và chính sách giao phần; ví dụ DH-201 chỉ phát sinh 180.000, còn 120.000 chưa thu ở lần này |
| Cộng chênh kê khai và chênh nộp thành tổng thất thoát | Hai tầng có thể cùng phản ánh một khoản; báo cáo phóng đại tiền chưa giải thích | Giữ riêng phải thu, đã thu, kê khai và nộp xác nhận; truy giao dịch gốc, không cộng hoặc bù giữa người/tuyến |
| Sửa tồn hoặc tạo ghi chú “đã xử lý” để hết ô đỏ | Thiếu điều kiện đóng và dấu vết điều chỉnh; ca sau mất căn cứ truy trách nhiệm | Yêu cầu lý do, bằng chứng, trước-sau, người duyệt và kết quả chạy lại; thiếu thực sự được xử lý theo quy trình riêng, không đổi thành “khớp” |

## Bài thực hành

Bốn bài độc lập, dữ kiện giả lập. Không cộng hàng hoặc tiền giữa các bài; mọi mã dưới đây đều là mã học tập, mọi thao tác kiểm tra giả định đã được phân quyền.

### Bài 1 — Đối chiếu tập mã cơ bản

Tại điểm H-A, mốc 17:00, hệ thống kỳ vọng các kiện A1, A2, A3, A4; kiểm đếm cùng mốc thấy A1, A2, A5, A6. Không có chuyển động trong lúc đếm và chưa có chứng từ giải thích chênh lệch.

**Đầu ra:** Liệt kê tập khớp, thiếu và thừa theo nghĩa đối chiếu; tính số mã sai khác và chênh lệch ròng thực tế trừ kỳ vọng. Viết một câu kết luận về điều kiện đóng kỳ không có ngoại lệ.

### Bài 2 — Mất kết nối, gửi lại và sai thứ tự

Điểm H-B có đúng một kiện B1. Bản sơ bộ chốt 16:00 có B1 trong tập kỳ vọng; kiểm đếm đã quy mốc không thấy B1. Các thời điểm nghiệp vụ trong bảng đã kiểm chứng; thiết bị mất kết nối từ 15:40 đến 16:07. Cửa sổ nhận muộn kết thúc 16:15, không có chuyển động khác.

| Nguồn và mã sự kiện | Nghiệp vụ thực tế | Thời điểm xảy ra | Các lần trung tâm nhận |
|---|---|---|---|
| H-B / N01 | Nhận B1 hợp lệ vào điểm | 15:10 | 15:11 và gửi lại 16:09 |
| H-B / X01 | Bàn giao B1 ra, có danh sách chi tiết và hai bên xác nhận | 15:50 | 16:08 và gửi lại 16:12 |

**Đầu ra:** Xác định tồn kỳ vọng tại mốc 16:00 của bản xác nhận 16:15, số nghiệp vụ nhận/ra thật sự và trạng thái sai khác sau xử lý. Viết hai tiêu chí nghiệm thu cho sự kiện cũ đến sau sự kiện mới và gửi lại cùng mã; nêu vì sao không kết luận mất hàng ở bản sơ bộ.

### Bài 3 — Giao một phần và COD nhiều tầng

Đơn DH-301 có hai kiện K-301, K-302 trên vận đơn VD-301. Chính sách được duyệt cho phép giao theo kiện, phân bổ COD lần lượt 160.000 và 90.000 VND. Trong LG-301-01, chỉ K-301 được giao với POD hợp lệ, K-302 vẫn do người giao giữ theo bàn giao đã xác nhận. Đã xác nhận thu 160.000, bảng kê khai 155.000 và tài chính xác nhận nhận 150.000. Toàn bộ 160.000 đã thu đến hạn nộp; không có phí, hoàn tiền, dư đầu kỳ hoặc giao dịch khác.

**Đầu ra:** Xác định trạng thái vận đơn, khoản COD chưa phát sinh trong lần này và tính ba tầng chênh lệch. Dùng quy ước chênh thu = đã thu trừ phải thu; chênh kê khai = kê khai trừ đã thu; chênh nộp còn phải xác minh = đến hạn phải nộp trừ nộp đã xác nhận. Nêu hồ sơ tiền cần mở và giải thích có được cộng các chênh lệch thành một khoản mất tiền không.

### Bài 4 — Tổng hợp kỳ đối chiếu có ngoại lệ

Điểm `H-02` chốt lúc 20:00, kiểm đếm đã được quy về đúng mốc. Không có bao hoặc pallet, mỗi mã là một kiện. Không cộng số liệu này với các ví dụ trước.

- Bản hệ thống sơ bộ kỳ vọng: `A`, `B`, `C`, `D`, `E`, `F`.
- Kiểm đếm thực tế: `A`, `B`, `C`, `E`, `G`, `H`.
- `D` đã bàn giao ra lúc 19:50, có xác nhận đủ hai bên và mã kiện; dữ liệu gửi muộn đến 20:08.
- `G` đã nhận vào lúc 19:45, có chứng từ và xác nhận nhận; dữ liệu đến 20:10.
- `H` chỉ có tên trên bảng kê dự kiến nhận, chưa xác minh được nguồn thực tế hoặc bằng chứng nhận. Nhân viên đã đếm lại và vẫn thấy kiện mang mã `H`.
- `F` chưa tìm thấy sau đếm lại, chưa có bằng chứng ra khỏi điểm.
- Nhật ký của `B` có cùng một sự kiện nhận gửi ba lần. Tập kỳ vọng ở trên đã đếm theo mã kiện duy nhất.
- Cửa sổ nhận muộn kết thúc 20:15. Các thời điểm trong dữ kiện đã được kiểm chứng, không có chuyển động khác ảnh hưởng kỳ.

Yêu cầu:

1. Tính số thiếu, thừa và chênh lệch ròng ở bản sơ bộ theo tập mã.
2. Xác định tập kỳ vọng ở bản xác nhận sau khi áp dụng dữ liệu hợp lệ gửi muộn.
3. Nêu những hồ sơ còn mở và bằng chứng cần bổ sung. Có được kết luận `H` là kiện nhận hợp lệ chỉ vì đếm thấy không?
4. Nêu tác động của ba lần gửi sự kiện `B` đến số kiện.
5. Viết một tiêu chí nghiệm thu ngăn hệ thống dùng “chênh lệch tổng bằng 0” để tự đóng kỳ không có ngoại lệ.

**Đầu ra nộp:** Một bảng kết quả sơ bộ/xác nhận, danh sách hồ sơ mở kèm bằng chứng cần bổ sung và tiêu chí nghiệm thu theo năm yêu cầu trên.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tập khớp là A1, A2; thiếu là A3, A4; thừa theo tập đối chiếu là A5, A6. Có 4 mã sai khác, chênh lệch ròng là 4 - 4 = 0. Chưa được đóng kỳ không có ngoại lệ vì tổng bằng nhau không giải thích được danh tính và trách nhiệm của bốn kiện; “thừa” ở đây chưa phải kết luận nguồn gốc hay quyền sở hữu hàng.

**Bài 2.** Bản xác nhận có tồn kỳ vọng 0 tại 16:00: B1 đã ra hợp lệ lúc 15:50. Chỉ có 1 nghiệp vụ nhận và 1 nghiệp vụ ra, mỗi nghiệp vụ được gửi hai lần; sau xác minh, sai khác sơ bộ của B1 được giải thích bằng dữ liệu gửi muộn và tập kỳ vọng khớp kiểm đếm rỗng. Không kết luận mất hàng ở bản sơ bộ vì nguồn đang mất kết nối và bằng chứng chưa đủ. Hai tiêu chí:

- Cho trước X01 đã được xác nhận, khi bản gửi lại N01 đến lúc 16:09, tồn tại 16:00 vẫn bằng 0, chuỗi bàn giao ra vẫn còn hiệu lực; hệ thống không áp trạng thái cuối theo giờ nhận.
- Cho trước X01 đã xử lý, khi nhận lại X01 lúc 16:12, số nghiệp vụ ra vẫn bằng 1, không trừ thêm tồn; vẫn tra được hai lần nhận dữ liệu để kiểm toán.

**Bài 3.** VD-301 giao một phần; 90.000 VND của K-302 chưa phát sinh thu trong LG-301-01. Phải thu của lần này là 160.000, nên chênh thu = 0; chênh kê khai = 155.000 - 160.000 = -5.000; chênh nộp còn phải xác minh = 160.000 - 150.000 = 10.000 VND. Mở hoặc liên kết hồ sơ lệch kê khai 5.000 và lệch nộp 10.000 vào cùng lần giao/giao dịch, kiểm tra chứng từ bảng kê và nhận tiền; chưa kết luận nguyên nhân. Không cộng thành 15.000 thất thoát vì 5.000 sai kê khai có thể nằm trong cùng 10.000 chưa nộp xác nhận, không phải hai tổn thất độc lập. Cũng không cộng 90.000 của kiện chưa giao vào thiếu thu.

**Bài 4.**

| Chỉ tiêu | Sơ bộ | Xác nhận sau nhận muộn |
|---|---|---|
| Kỳ vọng | A, B, C, D, E, F: 6 | A, B, C, E, F, G: 6 |
| Thực tế | A, B, C, E, G, H: 6 | Không đổi: 6 |
| Khớp mã | A, B, C, E: 4 | A, B, C, E, G: 5 |
| Thiếu | D, F: 2 | F: 1 |
| Thừa theo tập | G, H: 2 | H: 1 |
| Chênh lệch ròng | 0 | 0 |

1. Bản sơ bộ có sáu kiện kỳ vọng và sáu kiện thực tế. Thiếu theo tập hệ thống là `D`, `F`; thừa theo tập thực tế là `G`, `H`. Có bốn mã sai khác dù chênh lệch ròng bằng 0.
2. Loại `D`, thêm `G`: tập kỳ vọng xác nhận là `A`, `B`, `C`, `E`, `F`, `G`, vẫn sáu kiện. Các mã khớp là `A`, `B`, `C`, `E`, `G`.
3. Còn `F` không thấy và `H` chưa có nghiệp vụ nhận đã xác minh. Giữ hồ sơ thiếu `F` và hồ sơ hàng hiện diện chưa xác định đủ nguồn `H`, liên kết nếu sau này có bằng chứng chúng cùng một lỗi nhận diện. Bảng kê dự kiến không chứng minh nhận. Cần kiểm tra nguồn, nhãn và bàn giao; không tự thêm `H` thành nghiệp vụ nhận hợp lệ.
4. `B` vẫn là một kiện và một nghiệp vụ nhận. Các lần gửi lại không tăng tồn, nhưng lịch sử nhận dữ liệu vẫn phải truy vết được.
5. Ví dụ: “Khi tập kỳ vọng và thực tế có cùng số lượng nhưng khác mã kiện, báo cáo phải liệt kê cả thiếu và thừa; chức năng đóng không có ngoại lệ phải bị chặn cho đến khi các sai khác được giải thích và xử lý theo thẩm quyền. Nếu cho phép chốt có ngoại lệ thì phải giữ hồ sơ mở, người xử lý và hạn.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa “mã vận đơn” chưa đủ để đối chiếu kết quả giao một phần và COD?
2. Sự khác nhau giữa bảng kê dự kiến và bảng kê bàn giao đã xác nhận ảnh hưởng tồn và trách nhiệm thế nào?
3. Vì sao hết cửa sổ nhận muộn vẫn chưa bảo đảm tất cả nguồn đã đồng bộ?
4. Một kiện có đủ số lượng và đúng vị trí nhưng thiếu xác nhận bên nhận thì đã khớp toàn bộ chưa? Vì sao?
5. Có ảnh chuyển khoản thì có thể coi tiền đã nộp được xác nhận và đóng ngoại lệ COD ngay không?
6. “Chốt có ngoại lệ” khác gì “đã khép hồ sơ sai khác”, và ca sau cần nhận thông tin nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một vận đơn có thể gồm nhiều kiện và nhiều lần giao. Cần liên kết kiện, lần giao, POD và nghĩa vụ COD tương ứng để không đóng toàn bộ khi mới giao một phần hoặc tạo thu trùng khi giao lại.
2. Bảng kê dự kiến là kế hoạch, không chứng minh hàng đã rời hoặc vào điểm. Bàn giao đã xác nhận đúng chi tiết và điều kiện nghiệp vụ mới là căn cứ xét chuyển hiện diện/trách nhiệm theo quy trình; bỏ qua khác biệt này làm mất dấu bên giữ hàng.
3. Cửa sổ chỉ là giới hạn phát hành một phiên bản báo cáo. Thiết bị hoặc lô dữ liệu còn lỗi có thể chưa gửi xong; phải kiểm tra độ đầy đủ nguồn, nêu phần thiếu và xử lý bản điều chỉnh nếu có ảnh hưởng.
4. Chưa khớp toàn bộ: tầng hiện diện/số lượng có thể khớp nhưng tầng trách nhiệm chưa đủ bằng chứng. Giữ riêng ngoại lệ bàn giao thay vì tự suy bên nhận đã chịu trách nhiệm.
5. Không. Ảnh là thông tin hỗ trợ xác minh, không thay chứng từ hoặc xác nhận tiền thực nhận theo quy trình tài chính; cần đúng người nộp, loại tiền, nghĩa vụ, số tiền và trạng thái thanh toán được chấp nhận.
6. Chốt có ngoại lệ kết thúc phiên đối chiếu theo chính sách nhưng không đóng hồ sơ tồn đọng. Ca sau phải thấy mã hồ sơ, đối tượng, bằng chứng và phần chưa rõ, người xử lý, hạn và bước tiếp theo để không bỏ quên sai khác qua bàn giao ca.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi điểm, mốc chốt, múi giờ, đơn vị đếm và thời điểm phát hành được ghi rõ trên từng phiên bản báo cáo.
- [ ] Tập kiểm đếm được quy về mốc chốt bằng dừng chuyển động hoặc bằng nhật ký chuyển động đủ để tái lập phép quy đổi.
- [ ] Mã kiện liên kết được đơn, vận đơn, lần giao và bao/pallet khi có; không cộng bao với các kiện con hai lần.
- [ ] Báo cáo liệt kê tập thiếu, thừa và khớp theo mã riêng biệt; ca có cùng tổng nhưng khác mã không được tự đóng khớp.
- [ ] Cùng sự kiện nguồn gửi lại không tăng tồn, giảm tồn hoặc tạo nghĩa vụ COD lần nữa; lịch sử nhận vẫn tra cứu được.
- [ ] Sự kiện cũ đến muộn không ghi đè trạng thái chỉ theo giờ nhận; bộ kiểm thử có ca mất kết nối và cập nhật sai thứ tự.
- [ ] Bảng kê được phân loại dự kiến/xác nhận, có phiên bản và chi tiết bàn giao; thiếu bằng chứng trách nhiệm được giữ thành ngoại lệ.
- [ ] Giao một phần đối chiếu từng kiện/lần giao với POD và phân bổ COD đã duyệt; kiện chưa giao không bị đóng cùng vận đơn hoặc tính thiếu thu sai.
- [ ] COD tách phải thu, đã thu, kê khai, đến hạn nộp và nộp xác nhận cùng loại tiền; không cộng chồng chênh lệch hoặc bù tùy ý giữa người/tuyến.
- [ ] Mỗi ngoại lệ còn mở có người xử lý, hạn và bằng chứng cần bổ sung; chốt có ngoại lệ không làm mất lịch sử hoặc tuổi hồ sơ.
- [ ] Điều chỉnh và đóng hồ sơ có lý do, bằng chứng, quyền phê duyệt và kết quả kiểm tra lại; bản báo cáo cũ vẫn truy xuất được.
- [ ] Chỉ vai trò được phân quyền được xem/sửa POD và chứng từ tiền; bản báo cáo chia sẻ không chứa dữ liệu cá nhân ngoài nhu cầu đối chiếu.

## Những điểm cần nhớ

- Đối chiếu theo mã đối tượng và từng lần bàn giao, không lấy tổng đơn, kiện, vận đơn hoặc dòng quét dùng thay cho nhau.
- Chốt cùng phạm vi và cùng mốc, thể hiện dữ liệu gửi muộn và phần chưa kiểm được.
- Dùng chứng từ để xác minh sự kiện, nhưng phân biệt bảng kê dự kiến với bàn giao đã xác nhận.
- Giao một phần phải có quy tắc rõ về kiện, lần giao, trạng thái vận đơn và nghĩa vụ COD còn lại.
- Tách tiền phải thu, đã thu, kê khai và đã nộp xác nhận; không cộng chồng hoặc bù trừ để che sai khác.
- Mỗi ngoại lệ cần bằng chứng, người xử lý và điều kiện đóng. Đích đến là khôi phục một chuỗi hàng hóa, chứng từ và trách nhiệm có thể kiểm tra lại, không chỉ một báo cáo hết ô đỏ.

## Tài liệu tham khảo

Các chuẩn dưới đây hỗ trợ thiết kế nhận diện, dữ liệu sự kiện và truy vết; không thay thế chính sách doanh nghiệp về COD, thời hạn hoặc thẩm quyền xử lý thiếu. Liên kết dẫn tới trang tiêu chuẩn chính thức để tra cứu đúng tên tài liệu và phiên bản được doanh nghiệp áp dụng.

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards)  
   Tra cứu mô hình sự kiện truy vết và từ vựng nghiệp vụ để phân biệt thời điểm sự kiện, thời điểm ghi nhận, bước xử lý và địa điểm; áp dụng khi dựng chuỗi quét/bàn giao thay vì lấy trạng thái cuối nhận được.
2. [GS1 — General Specifications](https://www.gs1.org/standards)  
   Tra cứu quy tắc nhận diện đơn vị logistics, gồm SSCC và mã hóa nhãn; dùng để chốt quy tắc mã, quan hệ đơn vị chứa và đơn vị được đếm, tránh gộp hoặc đếm trùng sai đối tượng.
3. [GS1 — Global Traceability Standard](https://www.gs1.org/standards)  
   Tra cứu khung truy vết theo các sự kiện quan trọng và dữ liệu cần lưu; dùng rà soát bằng chứng tại nhận, xuất, bàn giao và khả năng nối lại chuỗi trách nhiệm khi phát hiện sai khác.
