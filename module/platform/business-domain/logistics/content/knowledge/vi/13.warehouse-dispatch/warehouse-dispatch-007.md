# Hủy hoặc đổi đối tác khi kiện còn trong khu chờ xuất

> **Trọng tâm:** Phân tích hủy hoặc đổi đối tác theo từng kiện đang chờ xuất, từ yêu cầu có thẩm quyền đến bằng chứng kho giữ hàng, rút chỉ dẫn cũ và cấp quyền xuất mới. **Nguyên tắc cốt lõi:** Không lấy vị trí trên màn hình hoặc nhãn mới làm bằng chứng chuyển trách nhiệm; mỗi quyết định phải khớp hàng thực tế, quyền nhận còn hiệu lực và nghĩa vụ COD, đồng thời giữ lịch sử để đối soát.

## Mục tiêu học tập

- Phân biệt phạm vi tác động lên đơn hàng, kiện hàng, vận đơn và lần giao khi hủy hoặc đổi đối tác trước xuất.
- Phân loại từng kiện vào nhánh đủ điều kiện trước xuất, đã bàn giao, chưa tìm thấy hoặc mâu thuẫn bằng chứng.
- Thiết kế cổng kiểm soát quyền nhận A/B, phiên bản nhãn và bảng kê trước khi giải phóng giữ xuất.
- Xử lý yêu cầu gửi lại, quét trùng, sự kiện đến muộn và thiết bị ngoại tuyến mà không xóa bằng chứng hay nhân đôi quyền xuất.
- Đối chiếu kế hoạch COD, tiền đã thu và tiền đã nộp; viết tiêu chí nghiệm thu cho kết quả từng phần và lệch tiền.

## 1. Bài toán không chỉ là đổi tên hãng vận chuyển

Một kiện đã đóng gói, in nhãn và đưa vào khu chờ xuất vẫn có thể nhận yêu cầu hủy giao hoặc chuyển sang đối tác vận chuyển khác. Nguyên nhân thường gặp là người mua hủy một phần đơn, đối tác cũ không nhận thêm hàng trong ca, dịch vụ mới phù hợp hơn với địa bàn, hoặc chủ hàng điều chỉnh kế hoạch giao. Tuy nhiên, vị trí “khu chờ xuất” trên màn hình không chứng minh rằng kho vẫn đang giữ kiện. Kiện có thể đã được đưa lên xe trong khi thiết bị nhận hàng chưa gửi dữ liệu.

Phân tích nghiệp vụ phải trả lời đồng thời bốn câu hỏi:

1. **Ai đang thực sự giữ kiện và chịu trách nhiệm tại thời điểm quyết định?**
2. **Lệnh nào được phép tiếp tục thực hiện đối với chính kiện đó?**
3. **Nhãn, bảng kê, chuyến lấy hàng và khoản thu hộ nào phải thay đổi?**
4. **Bằng chứng nào cho phép đóng yêu cầu mà không bỏ sót hàng hoặc tạo hai bên cùng đi lấy?**

Mục tiêu không phải làm cho trạng thái hiển thị chuyển sang “đã hủy” thật nhanh. Mục tiêu là khiến chỉ dẫn, hàng thực tế, trách nhiệm bàn giao và tiền khớp nhau, đồng thời giữ lại toàn bộ lịch sử để đối soát. Bài này chỉ xét hủy hoặc đổi đối tác có thẩm quyền, đối với hàng hóa thông thường. Không coi việc xóa nhãn hoặc sửa dữ liệu là cách che đi một lần bàn giao đã xảy ra.

Các trạng thái, thời hạn và mã ví dụ trong bài là **mô hình nghiệp vụ đề xuất cho một kho giả định**, không phải chính sách chung của mọi hãng. Khi áp dụng, cần chốt lại theo hợp đồng dịch vụ, khả năng vận hành và cơ chế xác nhận của từng đối tác.

## 2. Xác định đúng đối tượng bị hủy hoặc thay đổi

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài | Hủy hoặc đổi đối tác tác động thế nào? |
|---|---|---|
| Đơn hàng | Cam kết mua bán với khách; có thể có nhiều dòng hàng, nhiều kiện | Hủy một kiện không mặc nhiên hủy toàn bộ đơn hoặc hoàn toàn bộ tiền |
| Kiện hàng | Đơn vị vật lý đang được theo dõi, ví dụ `K-702` | Là đơn vị kiểm soát vị trí, niêm phong, quyền xuất và trách nhiệm giữ hàng |
| Vận đơn | Hồ sơ/chứng từ vận chuyển theo cách quản lý của đối tác; có thể liên quan một hoặc nhiều kiện | Có thể phải hủy chỉ dẫn cũ, tạo hồ sơ mới hoặc sửa phạm vi kiện theo chính sách đối tác |
| Chuyến lấy hàng | Lượt đối tác đến kho nhận một tập kiện trên bảng kê | Phải cập nhật danh sách được phép nhận; không xóa chuyến chỉ vì một kiện bị rút |
| Lần giao | Một nỗ lực giao đến người nhận trong chặng giao cuối | Chưa phát sinh chỉ vì in nhãn hoặc thay đối tác tại kho; số lần giao không được tăng giả |
| Yêu cầu thay đổi | Hồ sơ quyết định hủy hoặc chuyển đối tác cho một tập kiện xác định | Có mã, phiên bản, người phê duyệt, tiến độ và kết quả riêng cho từng kiện |

Ví dụ, đơn `DH-70` có ba kiện. Hai kiện chưa bàn giao có thể đổi sang đối tác B, trong khi kiện còn lại đã được đối tác A nhận. Trạng thái đơn phải phản ánh kết quả từng phần; không thể gắn một nhãn “đã đổi hãng” rồi coi cả ba kiện đều đang thuộc B.

Mã kiện nội bộ nên ổn định khi chỉ thay chỉ dẫn vận chuyển và kiện vật lý không đổi. Mã vận đơn A và B là các tham chiếu khác nhau gắn với kiện đó. Nếu doanh nghiệp dùng SSCC, cần phân biệt SSCC nhận diện đơn vị logistics với mã vận đơn của hãng: GS1 mô tả SSCC là định danh duy nhất giữ nguyên trong vòng đời đơn vị logistics. Thay hãng không tự nó tạo ra một đơn vị vật lý mới. Nếu tháo kiện và đóng lại thành các đơn vị mới, phải ghi quan hệ trước–sau, không giả vờ đó chỉ là in lại nhãn. [GS1 Vietnam: SSCC](https://gs1.gov.vn/en/standards/identify/sscc)

### 2.2. Ba kiểu yêu cầu không được nhập nhằng

- **Dừng xuất kho:** tạm ngăn bàn giao để kiểm tra. Chưa kết luận hủy đơn hay hủy dịch vụ.
- **Hủy chỉ dẫn vận chuyển trước bàn giao:** dừng việc giao kiện theo chỉ dẫn đang có; kiện được chuyển đến vị trí xử lý tiếp đã xác định. Việc nhập lại hàng bán được, tháo kiện, hoàn tiền hoặc giữ hàng chờ khách là các bước riêng.
- **Đổi đối tác trước bàn giao:** kết thúc quyền thực hiện chỉ dẫn cũ và chuẩn bị chỉ dẫn mới, trong khi kho tiếp tục giữ kiện cho đến lần bàn giao hợp lệ tiếp theo.

Nếu đối tác đã nhận kiện, yêu cầu không còn là “đổi hãng trong khu chờ xuất” thông thường. Phải chuyển sang quy trình điều chỉnh khi hàng đang vận chuyển, thu hồi hoặc bàn giao lại theo thỏa thuận. Không cho kho tự đặt lại trạng thái “chưa xuất” để tiếp tục luồng dễ hơn.

## 3. Điều kiện quyết định: quyền giữ hàng quan trọng hơn vị trí trên màn hình

### 3.1. Ba lớp bằng chứng

**Lớp 1: dữ liệu tác nghiệp trong kho.** Quét vào khu chờ, vị trí ô chờ, lần kiểm đếm, quan hệ kiện–lồng/túi/pallet, thông tin chất xếp. Lớp này trả lời kiện được ghi nhận ở đâu, nhưng có thể bị chậm hoặc thiếu.

**Lớp 2: bằng chứng bàn giao.** Bảng kê được hai bên xác nhận, danh sách nhận thực tế theo kiện, chữ ký/định danh người giao nhận, nhật ký quét nhận, tình trạng niêm phong và ghi nhận ngoại lệ. Đây là căn cứ xác định ranh giới trách nhiệm theo quy ước đã thống nhất, không chỉ là một nút “xuất” của kho.

**Lớp 3: bằng chứng hạ nguồn.** Quét nhận tại bưu cục, bằng chứng giao hàng (POD), phiếu thu hoặc bảng kê COD. Nếu xuất hiện dữ liệu này cho một kiện vừa bị đánh dấu “hủy trước xuất”, phải mở kiểm tra mâu thuẫn. POD là bằng chứng của giao cuối, không phải bằng chứng thay thế cho bàn giao tại cửa kho; nhưng nó cho thấy không thể đơn giản coi kiện vẫn nằm yên trong kho.

Không nên xếp hạng cứng rằng “API luôn đúng hơn con người” hoặc “quét mới nhất luôn thắng”. Phải đánh giá đúng đối tượng, thời điểm xảy ra, nguồn, quyền người ghi và tài liệu liên quan. Một ảnh khu chờ không đọc được mã kiện yếu hơn biên bản kiểm đếm nhận diện rõ chính kiện đang tranh chấp.

### 3.2. Cổng kiểm soát trước khi hủy hoặc đổi

| Dữ kiện xác minh | Kết luận trong luồng này | Hành động tiếp theo |
|---|---|---|
| Kiện đã kiểm đếm ở ô giữ riêng, chưa có nhận bàn giao, bên cũ xác nhận dừng chỉ dẫn nếu đã phát hành | Có thể xử lý trước xuất | Thực hiện hủy hoặc chuẩn bị đối tác mới theo yêu cầu đã duyệt |
| Chỉ có vị trí chờ xuất cũ, chưa tìm thấy kiện khi kiểm tra | Chưa đủ điều kiện | Khóa xuất, truy tìm và đối chiếu, không in nhãn mới để coi như hoàn tất |
| Có xác nhận nhận bàn giao hợp lệ của A cho chính kiện | Không thuộc nhánh trước xuất | Giữ hồ sơ yêu cầu, chuyển điều phối xử lý hàng đã bàn giao |
| Có hai bản ghi mâu thuẫn về cùng kiện | Tranh chấp dữ liệu/trách nhiệm | Tạm dừng cấp quyền xuất mới, người có thẩm quyền kết luận bằng chứng |
| Nhãn đã in nhưng chỉ dẫn chưa phát hành ra ngoài, kiểm kê xác nhận kho giữ kiện | Có thể rút chỉ dẫn nội bộ | Thu hồi nhãn và cập nhật danh sách trong kho theo quy tắc đã chốt |
| Đối tác cũ im lặng hoặc trả lời chưa rõ | Chưa xác nhận dừng | Duy trì giữ hàng, theo dõi quá hạn; không suy diễn im lặng là đồng ý |

“Không thấy sự kiện nhận” là một tín hiệu, không phải bằng chứng chắc chắn “chưa nhận”. Thiết kế phải tính đến bảng kê giấy, thiết bị ngoại tuyến và kiện đã lên xe nhưng chưa đóng chuyến. Ngay cả khi còn trong khu vực sân kho, quyền giữ kiện có thể đã chuyển theo điểm bàn giao hai bên thỏa thuận.

## 4. Phân quyền và trách nhiệm giải quyết

| Vai trò | Có thể quyết định/thực hiện | Không được tự suy diễn |
|---|---|---|
| Chủ hàng hoặc người được ủy quyền | Yêu cầu hủy/chuyển; quyết định thương mại trong phạm vi được giao | Không thay thế xác minh kiện thực tế hoặc xóa trách nhiệm đã phát sinh |
| Điều phối vận chuyển | Kiểm tra dịch vụ B, phát hành/rút chỉ dẫn, xử lý phản hồi đối tác | Không coi gửi yêu cầu thành công là A đã dừng nhận |
| Nhân viên kho | Quét giữ hàng, kiểm đếm, chuyển ô, thay nhãn theo lệnh hợp lệ | Không tự đổi COD, tự hủy đơn hoặc bàn giao bằng nhãn đã bị rút |
| Giám sát ca | Giải quyết xung đột ở cửa xuất, duyệt ngoại lệ theo phân quyền | Không duyệt bỏ qua bằng chứng bên nhận đã có kiện |
| Đối tác A | Xác nhận phạm vi dừng nhận và tình trạng nhận thực tế của A | Không quyết định hủy giao dịch mua bán giữa chủ hàng với người mua |
| Đối tác B | Xác nhận tiếp nhận chỉ dẫn mới và điều kiện dịch vụ | Không mặc nhiên chịu trách nhiệm từ lúc nhãn B được in |
| Tài chính/đối soát | Xác định tác động phí, COD, công nợ và điều chỉnh được duyệt | Không xóa khoản tiền đã thu chỉ vì vận đơn bị thay |

Cần ghi rõ ai là **chủ hồ sơ ngoại lệ**. Ví dụ: điều phối chịu trách nhiệm theo dõi xác nhận của A; giám sát kho chịu trách nhiệm tìm và giữ kiện; tài chính chịu trách nhiệm lệch COD. Các phần việc có thể giao riêng, nhưng phải có một người chịu trách nhiệm tập hợp kết quả và thông báo tình trạng cho chủ hàng. Không để hồ sơ nằm giữa hai hàng đợi với lý do “bên kia đang xử lý”.

Yêu cầu thay đổi phải có lý do và căn cứ ủy quyền. Nếu một bên ngoài tự gửi tin “đổi sang B”, hệ thống không được tự thực hiện chỉ vì tin nhắn có mã vận đơn. Phải đối chiếu nguồn yêu cầu và thẩm quyền của người yêu cầu theo hợp đồng/quy trình đã thiết lập.

## 5. Luồng nghiệp vụ có kiểm soát

### 5.1. Từ tiếp nhận đến giải phóng quyền xuất

1. **Tiếp nhận yêu cầu.** Xác định mục tiêu là hủy hay đổi; liệt kê mã kiện; ghi phiên bản chỉ dẫn hiện tại và căn cứ phê duyệt. Yêu cầu “hủy đơn” chưa đủ để kho biết được tháo kiện hay chỉ giữ lại.
2. **Đặt giữ xuất cho các kiện thuộc phạm vi.** Chặn đưa thêm vào bảng kê nhận và chặn xác nhận bàn giao mới trong phạm vi kiểm soát của kho. Nếu có thao tác bàn giao đang dở, hiển thị xung đột để kiểm tra, không âm thầm ghi đè kết quả.
3. **Xác minh vật lý và trách nhiệm.** Tìm kiện, quét mã ổn định, đối chiếu container chứa kiện và bảng kê. Nếu đang nằm trong lồng của chuyến A, cần lấy kiện ra có kiểm đếm; sửa quan hệ chứa trước khi lồng được bàn giao.
4. **Phân loại từng kiện.** Đủ điều kiện trước xuất, đã bàn giao, chưa tìm thấy hoặc mâu thuẫn bằng chứng. Kết quả của một kiện không tự lan sang kiện khác.
5. **Rút chỉ dẫn cũ.** Gửi yêu cầu dừng đến các bên đã nhận chỉ dẫn, thu hồi quyền nhận hàng theo phiên bản cũ tại cửa kho. Ghi riêng trạng thái phản hồi của A và trạng thái thực thi trong kho.
6. **Nếu hủy:** xác nhận kiện không còn nằm trên danh sách được phép nhận; chuyển đến vị trí giữ/hủy xử lý đã quy định. Tạo công việc tiếp theo nếu cần nhập lại hàng hoặc hoàn tiền, không gộp các kết quả đó vào “đã hủy vận chuyển”.
7. **Nếu đổi:** kiểm tra B có nhận đúng khu vực, kích thước, loại dịch vụ và COD; phát hành chỉ dẫn mới; thay nhãn, chuyển khu chờ và đối chiếu bảng kê B. Tất cả bước này vẫn diễn ra khi kho giữ kiện.
8. **Giải phóng giữ xuất có điều kiện.** Chỉ cấp quyền cho chỉ dẫn B đã có hiệu lực khi đủ xác nhận, nhãn và vị trí đúng; quyền của A đối với kiện đã rút phải bị chặn. Việc B nhận hàng thực tế sau đó vẫn cần bằng chứng bàn giao riêng.
9. **Đóng yêu cầu theo kết quả.** Hồ sơ có thể hoàn tất toàn bộ, hoàn tất một phần hoặc chờ ngoại lệ. Nêu rõ kiện nào thuộc kết quả nào, người đang giữ hàng và phần việc tài chính còn mở.

Đặt giữ xuất không có nghĩa là lệnh có thể đảo ngược một lần nhận hàng đã xảy ra ngoài thực tế. Nếu trong lúc đặt giữ phát hiện A đã nhận, phải bảo toàn bằng chứng và chuyển nhánh. Quy trình cần được kiểm soát bằng cả thao tác cửa kho lẫn dữ liệu; một cờ trên hệ thống trung tâm không đủ để dừng người đang làm việc ngoại tuyến.

### 5.2. Sơ đồ trạng thái của yêu cầu đổi đối tác theo từng kiện

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu đổi đối tác"] --> B["Đặt giữ xuất và kiểm tra phiên bản"]
    B --> C{"Xác minh trách nhiệm giữ kiện"}
    C -->|Đã có bàn giao hợp lệ| D["Chuyển quy trình hàng đã bàn giao"]
    C -->|Thiếu hoặc mâu thuẫn bằng chứng| E["Giữ ngoại lệ và xác minh"]
    E --> C
    C -->|Kho giữ kiện, đủ căn cứ| F["Rút chỉ dẫn A và xác nhận phạm vi dừng"]
    F --> G{"Đủ điều kiện mở chỉ dẫn B?"}
    G -->|Chưa| H["Tiếp tục giữ, giao người xử lý"]
    H --> G
    G -->|Đủ| I["Chuẩn bị B, thay nhãn và đối chiếu bảng kê"]
    I --> J{"Kiện, nhãn và danh sách khớp?"}
    J -->|Không| H
    J -->|Có| K["Cho phép xuất theo chỉ dẫn B"]
    K --> L["B nhận thực tế và xác nhận bàn giao"]
```

Đây là trạng thái yêu cầu nghiệp vụ, không phải tất cả trạng thái hành trình kiện. Chẳng hạn “B đã chấp nhận chỉ dẫn” và “B đã nhận kiện” cần hiển thị khác nhau. Nếu A chưa từng nhận chỉ dẫn ra bên ngoài, bước F có thể chỉ là rút trong kho; nếu A đã lập chuyến hoặc gửi danh sách xuống thiết bị, bước này phải bao gồm xác nhận dừng tương ứng.

### 5.3. Điều kiện hoàn tất phải gọi đúng tên

| Kết quả được công bố | Điều kiện tối thiểu trong mô hình này |
|---|---|
| Đã giữ xuất | Có kiểm soát chặn xuất và người chịu trách nhiệm; chỉ rõ xác minh vật lý đã xong hay còn chờ |
| Đã hủy chỉ dẫn A trước bàn giao | Xác minh kho giữ kiện; chỉ dẫn A bị rút theo phạm vi; các danh sách liên quan đã được xử lý; không còn quyền nhận A hợp lệ |
| Đã chuẩn bị đổi sang B | Điều kiện hủy A đạt; B chấp nhận dịch vụ/chỉ dẫn; nhãn và khu chờ B đã đối chiếu |
| Đã đổi và cho phép xuất B | Chuẩn bị B đạt, giữ xuất được giải phóng riêng cho phiên bản B; chưa đồng nghĩa B đã nhận |
| B đã nhận kiện | Có bằng chứng bàn giao thực tế cho B theo quy ước trách nhiệm |
| Đã hủy đơn/hoàn tiền | Là kết quả của quy trình thương mại/tài chính liên quan, cần căn cứ riêng; không suy ra từ hủy vận chuyển |

Để tránh hứa quá mức, thông báo cho người dùng nên viết “đã giữ kiện, đang chờ A xác nhận dừng” thay vì “đã hủy” khi mới gửi yêu cầu. Nếu quá thời hạn theo cam kết nội bộ, cần chuyển cấp xử lý chứ không tự chuyển thành thành công.

## 6. Kiểm soát nhãn, bảng kê và dịch vụ mới

### 6.1. Nhãn cũ là vật thể còn có thể gây nhầm lẫn

Một nhãn bị vô hiệu hóa trong dữ liệu nhưng vẫn đọc được trên kiện có thể khiến nhân viên đưa kiện sang sai lồng. Quy trình cần xác nhận đã loại bỏ hoặc che rõ nhãn vận chuyển cũ theo quy định vận hành, đồng thời không che mã nhận diện ổn định cần truy vết. Chụp/ghi bằng chứng thay nhãn khi chính sách yêu cầu, và quét kiểm tra nhãn mới thực sự liên kết đúng kiện trước khi rời ô giữ.

Lưu lịch sử nhãn A, nhãn B, phiên bản, người thay và lý do. “Nhãn A không còn được dùng để bàn giao mới” khác với “mã A chưa từng tồn tại”. Tra cứu mã A sau này vẫn phải tìm ra kiện và lịch sử rút chỉ dẫn, thay vì trả về không tồn tại hoặc dẫn nhầm một kiện khác.

Nếu nhãn đã in nhưng bị thất lạc, không chỉ bấm in lại rồi đóng hồ sơ. Cần kiểm soát khả năng nhãn cũ bị dán nhầm, đặc biệt khi nhiều kiện cùng đơn hoặc cùng người nhận. Chỉ nhận diện bằng địa chỉ và tên người nhận không đủ để phân biệt các kiện.

### 6.2. Bảng kê là danh sách có phiên bản và phạm vi

Trước thay đổi, bảng kê `BK-A-v1` có 10 kiện. Rút hai kiện không biến biên bản đã xác nhận nhận 10 kiện thành biên bản nhận 8 kiện. Cần phân biệt:

- **Danh sách dự kiến chưa bàn giao:** có thể tạo phiên bản thay thế 8 kiện, lưu chênh lệch và thu hồi bản cũ.
- **Danh sách đã xác nhận thực nhận:** giữ nguyên bằng chứng lịch sử; nếu sai phải có hồ sơ sửa sai được duyệt, không sửa lùi cho khớp ý định mới.
- **Bảng kê nhận một phần:** lưu rõ từng kiện thực nhận, không chỉ số tổng. Hai danh sách cùng số lượng vẫn có thể chứa các kiện khác nhau.

Thiết bị, bản in và giao diện đối tác phải biết phiên bản nào còn hiệu lực. Một bảng kê mới trên màn hình trung tâm không đủ nếu tài xế vẫn cầm bản cũ mà kho không có điểm kiểm tra cuối tại cửa xuất.

### 6.3. Đối tác B phải phù hợp với kiện và cam kết giao

Kiểm tra tối thiểu: vùng phục vụ, loại hàng được nhận, khối lượng/kích thước, lịch lấy còn khả thi, yêu cầu bảo quản, dịch vụ giao đã hứa, khả năng thu hộ và trả tiền, địa chỉ lấy/địa chỉ giao, dữ liệu người nhận được phép chia sẻ. Nếu B không đáp ứng COD hoặc thời hạn giao, cần quyết định nghiệp vụ mới được duyệt; không tự đặt COD bằng 0 hoặc đổi sang giao thường để hoàn tất thao tác.

Chi phí hủy A, chênh lệch cước B, phí in lại hoặc xử lý phát sinh cần có người chịu và căn cứ. Chấp thuận đổi đối tác không mặc nhiên chấp thuận mọi khoản phí. Với hồ sơ đang chờ quyết định phí, có thể chuẩn bị thông tin B nhưng vẫn giữ quyền xuất chưa được giải phóng nếu chính sách yêu cầu phê duyệt trước.

## 7. Dữ liệu cần lưu để tái dựng quyết định

GS1 EPCIS mô tả dữ liệu sự kiện theo vật được tác động, thời điểm, địa điểm và bối cảnh nghiệp vụ. Đây là cách tham khảo hữu ích khi thiết kế nhật ký quét: biết kiện nào, đã xảy ra điều gì, ở đâu và lúc nào, thay vì chỉ giữ trạng thái cuối. Bộ trường dưới đây là **thiết kế nghiệp vụ minh họa**, không phải một bản ghi EPCIS chuẩn. [GS1: What is EPCIS?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-)

| Nhóm dữ liệu | Trường hoặc nội dung gợi ý | Mục đích đối soát |
|---|---|---|
| Định danh | Mã yêu cầu; mã kiện ổn định; đơn hàng; vận đơn A/B; chuyến A/B | Không hủy nhầm cả đơn hoặc nhầm kiện cùng người nhận |
| Phạm vi | Danh sách kiện yêu cầu; kết quả từng kiện; số lượng dự kiến/thực tế | Theo dõi thành công một phần và phần bị chặn |
| Phiên bản | Phiên bản chỉ dẫn trước/sau; phiên bản bảng kê; yêu cầu đang có hiệu lực | Chặn lệnh cũ ghi đè lên lệnh mới |
| Thẩm quyền | Người đề nghị, người duyệt, nguồn, lý do, phạm vi ủy quyền | Chứng minh thay đổi có căn cứ |
| Hiện trường | Vị trí kiểm đếm, mã lồng/túi, tình trạng kiện, người kiểm tra | Xác định khả năng giữ và tách kiện khỏi chuyến cũ |
| Sự kiện | Mã sự kiện nguồn, loại sự kiện, thời điểm xảy ra, thời điểm nhận, nguồn/thiết bị | Nhận biết gửi lại và cập nhật đến muộn |
| Phản hồi đối tác | Mã yêu cầu của A/B, phạm vi chấp nhận/từ chối, người/hệ thống xác nhận | Không gộp phản hồi một kiện thành toàn bộ lô |
| Bằng chứng | Tham chiếu bảng kê, bản nhận hàng, tài liệu sửa sai, POD nếu có | Tái dựng trách nhiệm thay vì sửa mất lịch sử |
| Tài chính | COD theo chỉ dẫn; đã thu; đã nộp; phí và điều chỉnh được duyệt | Tách kế hoạch thu khỏi tiền thực tế |
| Theo dõi | Chủ xử lý, hạn xử lý theo chính sách, lý do giữ, bước kế tiếp | Không để kiện bị giữ vô thời hạn mà không có người chịu trách nhiệm |

Ví dụ một dòng quyết định sau kiểm tra, không phải kết quả trả về từ hãng thật:

```text
YeuCau: YC-70-02
Kien: K-702
MucTieu: DOI_DOI_TAC
ChiDanCu: A-701 / phienBan 3
QuyenGiuHienTai: KHO-HN / da kiem dem tai HOLD-02
RutChiDanA: DA_XAC_NHAN / chi ap dung K-702
ChiDanMoi: B-902 / phienBan 1
COD_TheoLenhMoi: 400000 VND
TrangThai: CHO_DOI_CHIEU_NHAN_VA_BANG_KE_B
DuocBanGiaoChoB: CHUA
```

Không nên ghi chung `status=success` cho cả yêu cầu. Có thể thành công ở bước rút A nhưng B chưa chấp nhận COD, hoặc B đã tạo mã nhưng kho chưa thay nhãn. Kết quả nghiệp vụ phải đủ chi tiết để nhân viên biết **được làm gì tiếp theo**, không chỉ biết một lời gọi hệ thống đã phản hồi.

## 8. Xử lý các tình huống khó

### 8.1. Yêu cầu gửi trùng hoặc nhân viên quét trùng

Cùng một yêu cầu đổi được gửi lại do người dùng không thấy phản hồi phải dẫn về hồ sơ cũ nếu định danh và nội dung tương đương. Không tạo thêm vận đơn B, thêm phí hoặc thêm nghĩa vụ COD chỉ vì nhận hai lần. Nếu dùng lại cùng mã yêu cầu nhưng đổi tập kiện hoặc số tiền, phải báo xung đột nội dung thay vì âm thầm coi là cùng thao tác.

Hai sự kiện quét cùng một kiện không đương nhiên là bản sao. Có thể là quét kiểm tra nhãn và quét xác nhận nhận hàng, hoặc hai lần quan sát thực sự khác nhau. Dùng mã sự kiện của nguồn và loại hành động để nhận biết gửi lại; giữ các quan sát khác nhau và đánh giá tính hợp lệ riêng. Sau mọi lần xử lý lại, số quyền xuất đang hiệu lực và nghĩa vụ tiền không được tăng ngoài quyết định đã duyệt.

### 8.2. Sự kiện nhận hàng đến sau thông báo hủy

Ví dụ A gửi dữ liệu lúc 15:20, ghi nhận thực nhận lúc 15:05; yêu cầu hủy được duyệt lúc 15:10. Không dùng thời điểm nhận dữ liệu 15:20 để kết luận A nhận sai sau hủy. Cần kiểm tra sự kiện đã xảy ra trước hay sau ranh giới trách nhiệm, nguồn thời gian và bằng chứng nhận liên quan.

Ngược lại, thời gian trên thiết bị không phải lúc nào cũng đáng tin tuyệt đối. Nếu đồng hồ lệch hoặc thiếu mã kiện trong bản ký nhận, đưa vào ngoại lệ xác minh. Kết quả có thể là xác nhận đã bàn giao trước yêu cầu, hoặc xác nhận bản quét nhầm cần sửa có kiểm soát. Không tự xóa sự kiện bất lợi cho trạng thái hiện tại.

Trong thời gian chưa rõ, chặn bàn giao mới cho B. Nếu B đã nhận trước khi phát hiện mâu thuẫn, phải mở sự cố trách nhiệm cho cả hai bản ghi, truy tìm vật lý và phối hợp điều phối; không cho phép hai hãng đều được hệ thống coi là đang giữ cùng một kiện.

### 8.3. Thiết bị mất kết nối

Phải quy định cụ thể năng lực cho phép khi ngoại tuyến. Trong mô hình thận trọng của bài, thiết bị đang cầm danh sách cũ không được tự quyết định tiếp tục bàn giao kiện thuộc đợt thay đổi chưa đồng bộ. Giám sát dùng danh sách giữ xuất được kiểm soát tại cửa kho, hoặc dừng nhận phần bị ảnh hưởng cho đến khi xác minh được phiên bản hợp lệ.

Nếu A chưa nhận được lệnh dừng vì mất kết nối, trạng thái là “chờ xác nhận dừng”, không phải “đã hủy”. Khi mạng phục hồi, đối chiếu các sự kiện đã lưu ngoại tuyến theo thời điểm xảy ra và bằng chứng, phát hiện nhận nhầm nếu có. Không tự áp dụng lần lượt theo thứ tự gói tin đến để tái tạo hành trình.

Đây là đánh đổi giữa tốc độ xuất và nguy cơ giao nhầm. Doanh nghiệp có thể thiết kế cơ chế xác nhận tại chỗ được ủy quyền, nhưng cần nêu người được xác nhận, phạm vi kiện, tài liệu lưu và cách đồng bộ lại; không gọi một tin nhắn chưa được kiểm chứng là bằng chứng thay thế đầy đủ.

### 8.4. B từ chối sau khi A đã được rút

Không tự khôi phục quyền nhận của A bằng dữ liệu cũ. Kiện ở trạng thái giữ, A đã dừng chỉ dẫn, B chưa chấp nhận. Điều phối phải chọn lại dịch vụ hoặc đề nghị khôi phục A bằng một quyết định/phiên bản mới có xác nhận phù hợp. Nhãn A cũ không tự sống lại chỉ vì phương án B thất bại.

Không cần chờ B nhận hàng thực tế mới rút A; điều đó tạo nguy cơ hai chỉ dẫn cạnh tranh. Nhưng có thể kiểm tra trước khả năng phục vụ và báo giá B, chưa cấp quyền nhận, để giảm khoảng trống khi rút A xong mà B không phù hợp. Ranh giới giữa “thẩm định phương án” và “được phép đến nhận” phải rõ.

### 8.5. Một phần kiện đã bàn giao

Cho phép xử lý theo tập con đủ điều kiện khi chính sách thương mại và cấu trúc vận đơn hỗ trợ. Cần được duyệt phạm vi mới nếu yêu cầu ban đầu là tất cả hoặc không có gì. Nếu hãng chỉ cho hủy cả vận đơn nhiều kiện và một kiện đã nhận, không được giả định hủy riêng các kiện còn lại là được hỗ trợ; cần phương án tách/chỉnh được đối tác chấp thuận hoặc giữ ngoại lệ.

Báo cáo phải nêu “2/3 kiện đủ điều kiện đổi; 1 kiện đã bàn giao A” cùng danh sách mã. Tổng 2/3 chỉ là thông tin tóm tắt, không đủ để vận hành thay nhãn và đối soát.

### 8.6. Kiện không thấy tại khu chờ

Dừng việc in nhãn và phát hành quyền xuất mới. Kiểm tra lần quét cuối, quan hệ lồng/túi, danh sách đã chất xếp và biên bản nhận thực tế. Không ghi “hủy thành công” rồi chuyển kiện sang tồn kho bán được trên sổ sách khi chưa tìm thấy hàng. Nếu xác định thất lạc hoặc bàn giao nhầm, chuyển quy trình sự cố tương ứng, giữ liên kết với yêu cầu hủy ban đầu.

## 9. COD và phí: không làm mất nghĩa vụ khi đổi vận đơn

Phân biệt ba con số:

- **COD theo chỉ dẫn:** số tiền được phép yêu cầu thu ở lần giao theo phạm vi đã duyệt.
- **Tiền đã thu thực tế:** phát sinh từ chứng từ/biên nhận thu, gắn với kiện hoặc lần giao đủ chi tiết.
- **Tiền đã nộp/đối soát:** khoản bên thu đã chuyển và đã được xác nhận phân bổ.

Đổi A sang B không tạo ra nghĩa vụ thu thứ hai cho cùng phần hàng. Nếu chưa thu gì, rút kế hoạch thu của A và mở kế hoạch thu của B đúng số tiền được duyệt, liên kết thay thế; báo cáo tổng không cộng cả hai kế hoạch như hai khoản phải thu độc lập. Nếu đã có tiền thu hoặc POD, phải kiểm tra vì có thể kiện đã đi xa hơn giả định khu chờ xuất. Không đặt tiền đã thu bằng 0 để làm sạch vận đơn A.

Hủy vận chuyển cũng không tự chứng minh rằng khách cần được hoàn một số tiền cụ thể. Đơn trả trước, đơn COD chưa thu, đơn có cọc hoặc đơn đã giao một phần có cách xử lý khác nhau. Quyết định hoàn tiền và hoàn phí nằm trong hồ sơ thương mại/tài chính liên quan.

Phí vận chuyển A/B và COD cần tách sổ. Không tự trừ phí hủy A vào số tiền khách phải trả, cũng không để người giao B thu thêm chênh cước nếu không có phê duyệt và chỉ dẫn tương ứng. Với bảng kê COD chênh lệch, ghi riêng số dự kiến, số thực thu, số thực nộp, khoản được duyệt và phần còn chờ xử lý; không sửa ngược kế hoạch để khiến chênh lệch biến mất.

Ví dụ: B được chỉ dẫn thu 400.000 đồng cho `K-702`, bằng chứng thu ghi 400.000 đồng, bảng nộp phân bổ được 390.000 đồng. Chênh 10.000 đồng là khoản đối soát cần giải thích bằng tài liệu hợp lệ. Chỉ khi có phí/khấu trừ được phép và phân bổ đúng mới xử lý theo chính sách; không mặc định đó là phí đổi đối tác và không sửa COD gốc thành 390.000 đồng.

## 10. Ví dụ hoàn chỉnh: một đơn, bốn kiện, ba nhánh kết quả

### 10.1. Dữ kiện và chính sách giả định

Kho HN có đơn `DH-70`, đóng bốn kiện `K-701` đến `K-704`, mỗi kiện có một vận đơn riêng của A. Mỗi kiện tương ứng phần hàng COD 400.000 đồng; tổng kế hoạch ban đầu là 1.600.000 đồng. Không có tiền trả trước, chưa ghi nhận thu COD tại thời điểm tiếp nhận yêu cầu. Hàng không bị tháo hoặc đổi nội dung trong ca này.

Chủ hàng được ủy quyền yêu cầu:

- Hủy giao phần hàng trong `K-701`, chuyển sang ô giữ hủy để xử lý tiếp, chưa nhập lại tồn bán được.
- Đổi `K-702`, `K-703` sang B, giữ COD 400.000 đồng/kiện.
- Giữ nguyên `K-704` cho A.

Chính sách giả định: được xử lý từng kiện độc lập vì mỗi kiện có vận đơn riêng; đổi B chỉ hoàn tất chuẩn bị khi A xác nhận dừng đúng kiện, kho giữ được kiện, B xác nhận dịch vụ/COD và nhãn–bảng kê được đối chiếu. Phí phát sinh chờ tài chính phê duyệt riêng, không thu thêm từ khách trong ví dụ.

### 10.2. Diễn biến và quyết định

| Thời điểm trong ca | Bằng chứng/sự kiện | Quyết định |
|---|---|---|
| 14:00 | Tiếp nhận yêu cầu hợp lệ, đặt giữ `K-701`, `K-702`, `K-703` | Không đặt giữ `K-704` ngoài phạm vi |
| 14:03 | Quét kiểm đếm thấy `K-701`, `K-702` tại ô chờ; chưa thấy `K-703` | Giữ hai kiện đã tìm được; mở xác minh `K-703` |
| 14:05 | A gửi xác nhận dừng `K-701`, `K-702` | Tiếp tục xử lý hai kiện; không coi xác nhận này bao gồm `K-703` |
| 14:06 | Nhận dữ liệu A cho biết `K-703` đã thực nhận lúc 13:58, có bảng kê nhận theo kiện phù hợp | Xác nhận `K-703` đã bàn giao trước yêu cầu; chuyển nhánh hàng đã bàn giao, không mở quyền nhận B |
| 14:09 | `K-701` được loại khỏi danh sách nhận A và chuyển ô `HOLD-CANCEL` có quét xác nhận | Đóng phần hủy chỉ dẫn trước xuất của `K-701`; việc xử lý hàng và tiền tiếp theo chưa tự hoàn tất |
| 14:12 | B chấp nhận dịch vụ/COD cho `K-702`; kho thay nhãn và kiểm tra `BK-B-v1` | Giải phóng xuất riêng cho `K-702` theo B |
| 14:15 | A nhận `K-704` theo bảng kê còn hiệu lực | Lưu bàn giao A cho `K-704`, không bị ảnh hưởng bởi hủy `K-701` |
| 14:20 | B nhận `K-702`, có xác nhận giao–nhận theo kiện | Chuyển trách nhiệm giữ `K-702` sang B |

Nhật ký còn ghi hai bản gửi lại cùng sự kiện nhận `K-702` của B. Chúng được nhận biết là cùng sự kiện nguồn nên không tăng số kiện đã xuất từ một thành hai. Hồ sơ yêu cầu ghi: một kiện hủy trước xuất, một kiện đổi B thành công, một kiện không đủ điều kiện đổi trước xuất; không ghi “đổi thành công 2/2”.

### 10.3. Kiểm tra bảo toàn số lượng và tiền

**Số lượng tại cuối ca:** 4 kiện ban đầu = 1 kiện kho còn giữ (`K-701`) + 2 kiện A giữ (`K-703`, `K-704`) + 1 kiện B giữ (`K-702`). Không kiện nào đồng thời nằm trong hai nhóm trách nhiệm. Đây là kết quả đã xác minh của ví dụ, không suy ra chỉ từ trạng thái giao diện.

**Kế hoạch COD sau quyết định:**

| Nhánh | Kiện | Kế hoạch còn được thực hiện | Tiền đã thu tại cuối ca |
|---|---|---:|---:|
| Hủy trước xuất | `K-701` | 0 đồng cho chỉ dẫn đã rút; phần hàng hủy 400.000 đồng được theo dõi riêng | 0 đồng |
| Đổi B | `K-702` | B: 400.000 đồng; A cũ không còn quyền thu phần này | 0 đồng |
| Đã bàn giao A | `K-703` | A: 400.000 đồng, chờ quyết định xử lý sau bàn giao nếu chủ hàng vẫn muốn đổi | 0 đồng |
| Giữ A | `K-704` | A: 400.000 đồng | 0 đồng |
| Tổng đang được phép tiếp tục | 3 kiện | **1.200.000 đồng** | **0 đồng** |

Phép đối chiếu thương mại: 1.600.000 đồng ban đầu = 400.000 đồng phần hủy + 1.200.000 đồng phần còn tiếp tục. Không được cộng thêm vận đơn A cũ của `K-702` để báo thành 1.600.000 đồng còn phải thu, cũng không xóa 400.000 đồng của `K-703` vì yêu cầu đổi không thành công.

**Đối chiếu sau giao, là bước tiếp nối của riêng ví dụ:** giả sử POD và chứng từ thu hợp lệ cho thấy cả `K-702`, `K-703`, `K-704` đều giao đủ và mỗi kiện thu 400.000 đồng. A nộp đủ 800.000 đồng của hai kiện; B mới nộp 390.000 đồng. Khi đó đã thu 1.200.000 đồng, đã nộp 1.190.000 đồng, còn lệch 10.000 đồng của B. Khoản lệch không được khép bằng việc giảm COD đã duyệt của `K-702`. Không có POD cho `K-701`, và không được tự sinh một “lần giao thất bại” cho kiện chưa rời kho đó.

### 10.4. Sản phẩm đầu ra và lý do thiết kế

Hồ sơ kết quả `YC-70-02` tại cuối ca phải đủ để ca sau tiếp quản, không chỉ ghi tổng số thành công. Bảng dưới chốt kết quả của yêu cầu ban đầu; đối chiếu COD sau giao ở mục 10.3 là phần việc tài chính tiếp nối.

| Kiện | Kết quả yêu cầu và bên giữ đã xác minh | Quyền nhận mới tại cửa kho | Phần việc tiếp theo và chủ xử lý |
|---|---|---|---|
| `K-701` | Hủy chỉ dẫn trước xuất hoàn tất; kho giữ tại `HOLD-CANCEL` | Không A, không B | Kho giữ hàng chờ quyết định xử lý; chủ hàng/tài chính xử lý thương mại riêng |
| `K-702` | Đổi B và bàn giao B hoàn tất; B giữ | Quyền A đã rút; lần bàn giao B đã dùng được lưu, không cấp thêm lần xuất | Điều phối theo dõi hành trình B; tài chính theo dõi COD 400.000 đồng |
| `K-703` | Không đủ điều kiện đổi trước xuất; A đã giữ từ 13:58 | Không mở B từ yêu cầu này | Điều phối mở xử lý sau bàn giao và xin quyết định nếu vẫn cần đổi |
| `K-704` | Ngoài phạm vi thay đổi; A nhận hợp lệ lúc 14:15 | Không phát sinh quyền B | Theo dõi hành trình A hiện hành |

Ba lựa chọn thiết kế cần giữ khi áp dụng:

1. **Kết quả theo kiện thay vì một trạng thái cả đơn.** Vì `K-703` đã được nhận trước yêu cầu, kết quả đổi B của `K-702` không được lan sang nó. Yêu cầu ban đầu có hai nhánh hoàn tất và một nhánh chuyển xử lý, không phải tất cả đã đổi.
2. **Tách cấp quyền khỏi thực nhận.** Mốc 14:12 chỉ mở quyền xuất B; bằng chứng lúc 14:20 mới chuyển trách nhiệm. Nhờ vậy, nếu B không đến hoặc phát hiện dán nhầm nhãn trước 14:20, kho vẫn biết mình đang giữ kiện và có thể giữ xuất.
3. **Giữ liên kết thay thế giữa hai kế hoạch COD.** A cũ của `K-702` vẫn tra cứu được nhưng không còn quyền thu; B chỉ được thu 400.000 đồng một lần. Thiết kế này bảo toàn lịch sử mà không biến hai vận đơn thành hai khoản phải thu.

**Nhánh biên đã giải quyết:** thông điệp của A đến lúc 14:06 nhưng chứng minh bàn giao `K-703` lúc 13:58. Phải ghi nhận nhận muộn và chuyển luồng, không sửa lùi thành chưa xuất. Nếu bằng chứng chưa đủ kết luận thì kết quả phải là giữ ngoại lệ có chủ xử lý, không được dùng kết luận của ví dụ này thay cho xác minh thực tế.

## 11. Tiêu chí nghiệm thu theo bằng chứng

Các tiêu chí sau diễn đạt kết quả nghiệp vụ cần quan sát được, không bắt buộc một công nghệ triển khai cụ thể.

| Mã | Tình huống kiểm tra | Kết quả cần đạt |
|---|---|---|
| AC-01 | Hủy một kiện trong đơn nhiều kiện, đã xác minh kho giữ và A dừng chỉ dẫn đúng kiện | Chỉ kiện trong phạm vi bị chặn; các kiện khác giữ chỉ dẫn hiện hành; lịch sử đơn thể hiện kết quả từng phần |
| AC-02 | Đổi B đủ điều kiện, nhân viên quét lại nhãn A tại cửa xuất | Không cho bàn giao mới theo A; hiển thị lý do và chỉ dẫn B đang hiệu lực; mã A vẫn tra cứu được lịch sử |
| AC-03 | A mới xác nhận đã nhận yêu cầu hủy, chưa xác nhận dừng | Hồ sơ vẫn chờ; quyền xuất mới cho B chưa được mở; người xử lý và bước kế tiếp rõ ràng |
| AC-04 | Sự kiện nhận A đến muộn nhưng có bằng chứng bàn giao trước yêu cầu | Không tự áp dụng hủy trước xuất; bảo toàn thời điểm xảy ra/thời điểm nhận; chuyển ngoại lệ đúng trách nhiệm |
| AC-05 | Cùng yêu cầu hoặc cùng sự kiện nguồn được gửi lại | Không tạo thêm quyền xuất, vận đơn mới, kiện xuất, lần giao hoặc khoản COD; vẫn xem được lịch sử nhận dữ liệu |
| AC-06 | Mất kết nối, thiết bị còn bảng kê cũ | Không tự kết luận lệnh dừng đã đến; áp dụng cơ chế giữ và xác minh tại cửa kho đã quy định; đối chiếu khi kết nối lại |
| AC-07 | B từ chối dịch vụ sau khi A đã dừng | Kiện tiếp tục được giữ; nhãn A không tự có hiệu lực lại; phương án thay thế cần quyết định mới |
| AC-08 | Hai trong ba kiện đủ điều kiện đổi, một kiện đã bàn giao | Kết quả nêu đúng danh sách; chỉ xử lý tập con nếu được phê duyệt; không làm mất bằng chứng của kiện đã nhận |
| AC-09 | B giao một phần trong chặng sau, có POD chỉ cho một phần hàng theo chính sách cho phép | Kết quả giao và COD bám phần được chứng minh; không dùng trạng thái đổi đối tác để suy ra đã giao đủ toàn đơn |
| AC-10 | Chứng từ thu 400.000 đồng, bảng nộp 390.000 đồng | Mở lệch 10.000 đồng hoặc phân bổ khoản được duyệt có căn cứ; không sửa lùi COD để tự khớp |
| AC-11 | Nhãn B in đúng nhưng dán vào kiện khác cùng người nhận | Kiểm tra mã kiện–nhãn–bảng kê phát hiện không khớp, giữ xuất; không xác nhận chỉ bằng tên/địa chỉ |
| AC-12 | Nhận POD của kiện đang được ghi là “hủy trước xuất” | Đưa vào kiểm tra mâu thuẫn trách nhiệm; không bỏ POD, tự sinh hoàn tiền hoặc khẳng định kho vẫn giữ kiện |

Với giao một phần, mô hình dữ liệu phải chỉ ra POD chứng minh những kiện hoặc dòng hàng nào, giá trị được thu bao nhiêu theo chính sách đã duyệt, phần còn lại đi đâu. Bài này không thiết lập chính sách cho phép giao một phần; nó yêu cầu việc hủy/đổi trước xuất không phá mất khả năng đối chiếu ở chặng sau.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| 1. Lấy vị trí chờ xuất làm bằng chứng tuyệt đối: không tìm thấy kiện nhưng vẫn đóng “hủy thành công” | Vị trí chưa cập nhật có thể che một lần nhận ngoại tuyến; kho và đối tác cùng được coi là giữ hàng | Chặn quyền xuất mới, đối chiếu mã kiện vật lý, bảng kê nhận và quét nguồn; chỉ kết luận trước xuất khi đủ bằng chứng |
| 2. Hủy theo đơn: hủy một kiện làm đảo cả trạng thái các kiện đã giao | Phạm vi lệnh không gắn danh sách kiện, kéo theo thu hồi hoặc hoàn tiền sai phần hàng | Lưu tập kiện được duyệt và kết quả riêng từng kiện; ngoài phạm vi phải giữ nguyên chỉ dẫn hiện hành |
| 3. Mở quyền nhận B trước khi xử lý quyền A: hai bên cùng có kiện trên danh sách nhận | Nhầm tạo mã B với được phép bàn giao, dẫn đến hai chỉ dẫn cạnh tranh | Chỉ thẩm định B trước; giữ xuất đến khi rút quyền A đúng phạm vi, xác minh kho giữ và đối chiếu B đạt |
| 4. Chỉ sửa bảng kê trung tâm: tài xế còn bản in hoặc thiết bị ngoại tuyến cũ | Lệnh dừng không tới người thao tác, kiện vẫn có thể đi nhầm chuyến | Đối chiếu phiên bản tại cửa kho, kiểm soát danh sách giữ; chưa xác minh được bản hiệu lực thì dừng phần bị ảnh hưởng |
| 5. Xóa mã A sau thay nhãn: sự kiện A đến muộn không tra được kiện | Mất ánh xạ lịch sử nên không tái dựng được bàn giao hoặc tranh chấp trách nhiệm | Giữ liên kết mã A–kiện–mã B và thời điểm rút; vô hiệu quyền mới của nhãn A nhưng không xóa lịch sử |
| 6. Cứ hai quét là hai lần xuất: số lượng nhận lớn hơn kiện vật lý | Đếm số thông điệp thay vì sự kiện nghiệp vụ hoặc nhầm quét kiểm tra với quét nhận | Dùng mã sự kiện nguồn và loại hành động để xử lý gửi lại; giữ riêng quan sát khác nhau và kiểm tra bằng chứng bàn giao |
| 7. Giảm COD để khớp bảng nộp thiếu | Gộp kế hoạch, đã thu và đã nộp làm biến mất khoản phải đối soát | Giữ COD đã duyệt; tách số thu, số nộp, chênh lệch và tài liệu điều chỉnh. Thu 400.000, nộp 390.000 thì ghi lệch 10.000 đồng |
| 8. Đóng toàn yêu cầu khi một nhánh xong: kiện chưa tìm thấy không còn người theo dõi | Tổng hợp kết quả từ một cờ thành công thay vì toàn bộ tập kiện | Ghi hoàn tất một phần hoặc chuyển xử lý, liệt kê từng kiện chưa xong, chủ hồ sơ ngoại lệ và bước tiếp theo |
| 9. B thất bại thì tự cho nhãn A cũ có hiệu lực lại | Không có quyết định mới nhưng tái mở quyền nhận đã rút, dễ đụng danh sách A chưa đồng bộ | Tiếp tục giữ kiện; chỉ khôi phục A bằng quyết định, phiên bản và xác nhận mới theo phân quyền |
| 10. Đồng nhất hủy nhãn với hoàn tiền hoặc nhập tồn bán được | Bỏ qua trạng thái thương mại và hiện trạng kiện; có thể hoàn sai tiền hoặc bán lại hàng đang giữ | Tách kết quả vận chuyển, hàng hóa và tài chính; chỉ nhập lại/hoàn theo công việc, kiểm tra và phê duyệt tương ứng |

## Bài thực hành

Các bài độc lập, dùng mô hình kiểm soát của bài học; không cộng dồn số kiện hoặc số tiền giữa các bài.

1. **Cổng cho xuất cơ bản.** `K-811` đã được kho kiểm đếm tại ô giữ. A phản hồi yêu cầu hủy là “đã tiếp nhận”, chưa xác nhận dừng. Nhãn B đã in, B mới xác nhận có thể nhận dịch vụ, chưa có bàn giao nào. Nhân viên muốn chuyển kiện ra cửa B để kịp chuyến. **Đầu ra:** kết luận có/không cho xuất; bốn dòng trạng thái riêng cho giữ hàng, A, B và nhãn; liệt kê điều kiện cùng người xử lý tiếp theo.

2. **Sự kiện đến muộn và kết quả từng phần.** Đơn có `K-821`, `K-822`, `K-823`, mỗi kiện vận đơn riêng. Yêu cầu đổi cả ba sang B duyệt lúc 10:10. Hai kiện đầu đã tìm thấy và giữ tại kho. Lúc 10:15 nhận sự kiện A nhận `K-823` lúc 10:05, kèm bảng kê hợp lệ có mã kiện. Chủ hàng cho phép đổi tập con còn ở kho. **Đầu ra:** bảng phân loại ba kiện và quyền nhận B; quyết định có được đặt lại `K-823` thành chưa xuất không; nội dung báo cáo kết quả yêu cầu không hứa vượt tiến độ đã chứng minh.

3. **Quét gửi lại và đối soát COD.** Một kiện COD 650.000 đồng đổi A sang B hợp lệ, chưa thu khi đổi. Cùng mã yêu cầu đổi được gửi hai lần, cùng mã sự kiện B nhận hàng được gửi hai lần. Sau giao có POD hợp lệ, biên nhận thu 650.000 đồng, bảng nộp B 620.000 đồng; chưa có phê duyệt khấu trừ 30.000 đồng. **Đầu ra:** số kiện xuất và nghĩa vụ COD hợp lệ; bảng kế hoạch A/B, đã thu, đã nộp, chênh lệch; quyết định theo dõi khoản thiếu và giải thích vì sao giữ lịch sử không cần giữ hai quyền thu.

4. **Thiết kế sửa sai có thẩm quyền và kiểm soát ngoại tuyến.** Kiện `K-841` nguyên vẹn, COD 300.000 đồng, được kiểm đếm tại `HOLD-04`. A xác nhận dừng chỉ dẫn lúc 12:02; B xác nhận đúng dịch vụ/COD lúc 12:05, nhãn B phiên bản 1 đã in. Thiết bị cửa kho đang ngoại tuyến với bảng kê A cũ; lúc 12:10 trung tâm nhận sự kiện `E-841` ghi “A nhận” xảy ra lúc 12:01. Biên bản xác minh `XN-84`, do giám sát có thẩm quyền phê duyệt, kết luận quét nhầm: tài xế A xác nhận chưa nhận kiện, kiểm đếm và bằng chứng hiện trường phù hợp cho thấy kho vẫn giữ. Chính sách cho phép ghi hiệu chỉnh có liên kết, không xóa sự kiện gốc. Lúc 12:12 thiết bị kết nối lại, nhưng chưa đối chiếu phiên bản và chưa quét kiểm tra nhãn B trên kiện. Chưa thu COD, chưa có POD. **Đầu ra:** lập sáu quyết định xử lý đến thời điểm được mở quyền B, gồm cách lưu `E-841` và `XN-84`, trách nhiệm xác minh, điều kiện thiết bị/cửa xuất, nhãn–bảng kê và COD; viết ba tiêu chí Given–When–Then cho trước hiệu chỉnh, sau hiệu chỉnh nhưng chưa đủ cổng xuất, và khi mọi điều kiện đạt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Chưa cho xuất B.** Bốn dòng trạng thái: kho đã giữ và kiểm đếm; A chờ xác nhận dừng; B mới xác nhận khả năng dịch vụ; nhãn B đã in nhưng chưa được phép dùng xuất. Điều phối theo dõi phản hồi dừng A đúng kiện và chỉ dẫn B đầy đủ; kho giữ kiểm soát tại cửa xuất, kiểm tra nhãn–kiện–bảng kê trước mở quyền. “Đã tiếp nhận” chỉ chứng minh nhận yêu cầu, không chứng minh quyền A đã dừng. Việc kịp chuyến không tạo thẩm quyền bỏ qua cổng.

2. **Hai kiện có thể tiếp tục nhánh trước xuất, không phải hai kiện đã đổi xong.** Bảng phân loại:

   | Kiện | Bên giữ và nhánh xử lý | Quyền nhận B tại thời điểm đề bài |
   |---|---|---|
   | `K-821` | Kho giữ; có thể tiếp tục đổi trước xuất | Chưa mở, chờ đủ rút A và chuẩn bị B |
   | `K-822` | Kho giữ; có thể tiếp tục đổi trước xuất | Chưa mở, chờ đủ rút A và chuẩn bị B |
   | `K-823` | A đã nhận lúc 10:05; xử lý sau bàn giao | Không mở từ yêu cầu trước xuất này |

   Không sửa thành chưa xuất hoặc xóa bàn giao để làm đồng nhất kết quả. Báo “hai kiện đang xử lý đổi trước xuất, một kiện chuyển điều phối xử lý sau bàn giao”, kèm danh sách và chủ ngoại lệ. Được xử lý tập con vì đã có phê duyệt và vận đơn riêng, nhưng vẫn phải rút A cho từng kiện còn lại.

3. **Một kiện xuất, một nghĩa vụ COD 650.000 đồng cho phần hàng.** Bảng đối chiếu:

   | Khoản theo dõi | Kết quả |
   |---|---|
   | Kế hoạch A | 650.000 đồng lưu lịch sử, bị thay thế, không còn quyền thu |
   | Kế hoạch B | 650.000 đồng theo chỉ dẫn đã duyệt, không nhân đôi do gửi lại |
   | Tiền đã thu theo chứng từ | 650.000 đồng |
   | Tiền đã nộp | 620.000 đồng |
   | Chênh lệch chưa giải thích | 30.000 đồng |

   Gửi lại cùng yêu cầu/sự kiện không tạo thêm vận đơn, lần xuất hay khoản thu. Tài chính mở đối soát B, yêu cầu căn cứ xử lý theo quy trình; không tự ghi phí hoặc giảm COD. Giữ lịch sử là giữ bằng chứng A bị thay thế, không giữ hai kế hoạch cùng được thực hiện.

4. **Sáu quyết định:** (a) Giữ xuất khi nhận `E-841` vì đây là mâu thuẫn cần giải quyết, không tự coi sự kiện muộn là vô hiệu. (b) Giám sát gắn hiệu chỉnh được phê duyệt theo `XN-84` với `E-841`, giữ nguyên dữ liệu nguồn, thời điểm xảy ra/nhận, lý do, người duyệt và kết luận kho giữ kiện; phân biệt quét nhầm đã xác minh với bàn giao thật. (c) Kiểm tra xác nhận dừng của A đúng `K-841`; thiết bị cửa kho phải đồng bộ và xác nhận không còn nhận bằng bảng kê A cũ. Kết nối lại một mình chưa đạt. (d) Kho quét mã kiện ổn định, thay/che nhãn vận chuyển A đúng quy định, kiểm tra nhãn B phiên bản 1 và bảng kê B khớp chính kiện. (e) Giữ lịch sử kế hoạch A đã rút, chỉ B được thu 300.000 đồng khi giao theo chỉ dẫn; tiền đã thu/nộp vẫn 0, không tự sinh lần giao. (f) Chỉ mở quyền B sau tất cả kiểm tra đạt; kho còn chịu trách nhiệm đến khi B nhận thực tế và có bằng chứng bàn giao.

   Ba tiêu chí nghiệm thu:
   - **Given** `E-841` mâu thuẫn với kho giữ, chưa có kết luận được duyệt; **When** nhân viên yêu cầu xuất B; **Then** chặn, mở ngoại lệ và không xóa sự kiện A.
   - **Given** hiệu chỉnh hợp lệ theo `XN-84`, thiết bị vừa có mạng nhưng chưa đối chiếu bảng kê/nhãn; **When** yêu cầu mở B; **Then** vẫn giữ xuất, nêu đúng kiểm tra còn thiếu, không tự phục hồi quyền A.
   - **Given** sửa sai đã lưu có truy vết, A dừng đúng kiện, cửa kho đồng bộ, kiện–nhãn–bảng kê B và COD đạt; **When** giám sát giải phóng giữ theo quyền; **Then** chỉ phiên bản B được phép nhận, kho vẫn là bên giữ trước bàn giao thật, không tăng nghĩa vụ COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi hãng nhưng giữ nguyên kiện vật lý thường không cần đổi mã nhận diện ổn định của kiện?
2. “B chấp nhận chỉ dẫn” khác “B đã nhận kiện” ở trách nhiệm và bằng chứng nào?
3. Không có sự kiện nhận A trên hệ thống có đủ chứng minh kiện chưa bàn giao không? Nêu một nguồn cần đối chiếu.
4. Nếu một vận đơn chứa nhiều kiện và A chỉ hỗ trợ hủy cả vận đơn, vì sao không thể tự rút riêng một kiện còn ở kho?
5. Vì sao kế hoạch COD về 0 cho chỉ dẫn đã rút không chứng minh khách đã được hoàn tiền?
6. POD xuất hiện cho kiện đang mang trạng thái hủy trước xuất phải dẫn tới việc gì, thay vì tự sửa lịch sử cho khớp trạng thái?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã ổn định nhận diện đơn vị vật lý, không phải quyền nhận của hãng. Giữ mã giúp liên kết A/B và lịch sử quét; chỉ thay hãng không tạo kiện mới. Nếu tháo/đóng thành đơn vị mới thì phải xét quy tắc định danh và lưu quan hệ trước–sau.
2. Chấp nhận chỉ dẫn mới xác nhận phương án/dịch vụ; kho vẫn giữ kiện. Chuyển trách nhiệm cần lần nhận thực tế theo quy ước cùng bảng kê, mã kiện và xác nhận giao–nhận; in nhãn hoặc phản hồi tạo mã chưa thay thế được bằng chứng đó.
3. Không. Thiết bị có thể chưa đồng bộ hoặc đã có bảng kê giấy. Cần đối chiếu bảng kê nhận theo kiện, lần kiểm đếm vật lý, dữ liệu thiết bị và người giao nhận; không dùng sự vắng mặt của thông điệp làm kết luận tuyệt đối.
4. Phạm vi chỉ dẫn mà A hỗ trợ không khớp tập con muốn rút; thao tác tự ý có thể hủy cả kiện đã nhận hoặc để quyền A của kiện cần rút vẫn hoạt động. Cần phương án tách/chỉnh được A chấp thuận và phê duyệt nghiệp vụ, hoặc giữ ngoại lệ.
5. Đó chỉ là chấm dứt quyền yêu cầu thu của chỉ dẫn ấy. Khách có thể chưa trả gì, đã cọc hoặc trả trước; hoàn tiền cần hồ sơ thương mại, số tiền thực trả và quyết định riêng, không suy từ hủy vận chuyển.
6. Mở kiểm tra mâu thuẫn trách nhiệm, liên kết POD với đúng kiện, lần giao và chứng từ thu, đối chiếu chuỗi bàn giao. POD có thể làm lộ giả định kho giữ không đúng; phải kết luận/sửa sai có thẩm quyền và lưu dấu, không bỏ bằng chứng hoặc tự phát sinh hoàn tiền.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu có người đề nghị/duyệt hợp lệ, lý do, tập mã kiện và mục tiêu hủy hay đổi; kiện ngoài phạm vi không bị thay đổi.
- [ ] Mỗi kiện có kết luận bên giữ dựa trên kiểm đếm và bằng chứng bàn giao, không chỉ dựa vị trí trên màn hình.
- [ ] Kiện đã bàn giao, chưa tìm thấy hoặc mâu thuẫn có nhánh xử lý và chủ ngoại lệ riêng; không bị đặt lại chưa xuất để lách cổng.
- [ ] Phản hồi “tiếp nhận” và “đã dừng” của A được phân biệt; phạm vi dừng đúng từng kiện trước khi mở quyền B.
- [ ] Nhãn A không dùng cho bàn giao mới, mã A vẫn tra lịch sử được; kiện–nhãn B–bảng kê B đúng phiên bản được quét đối chiếu.
- [ ] B đã xác nhận phù hợp dịch vụ, vùng nhận và COD; thay phí hay phương án không được tự duyệt ngoài quyền.
- [ ] Bảng kê giấy, thiết bị và cửa kho có cơ chế kiểm soát bản cũ; mất mạng hoặc vừa kết nối lại chưa đủ xác minh thì không tự mở xuất.
- [ ] Thử gửi lại cùng yêu cầu/sự kiện không tăng vận đơn, số kiện xuất, lần giao hoặc nghĩa vụ COD; các quan sát khác nhau không bị gộp nhầm.
- [ ] Sự kiện đến muộn lưu cả thời điểm xảy ra/nhận; sửa sai có lý do, bằng chứng, người duyệt và liên kết sự kiện gốc không bị xóa.
- [ ] COD kế hoạch, đã thu, đã nộp và chênh lệch được đối chiếu riêng; không giảm số gốc để khép lệch hoặc giữ hai quyền thu A/B.
- [ ] Hồ sơ kết quả liệt kê trạng thái từng kiện và phần việc còn mở; “được xuất B” không bị thông báo thành “B đã nhận” hoặc “đã hoàn tiền”.

## Ghi nhớ và giới hạn áp dụng

Khi thiết kế thực tế, cần thu thập quy định hủy/sửa theo dịch vụ cụ thể, khả năng sửa từng kiện trong vận đơn, hiệu lực xác nhận dừng, cách đối tác vận hành ngoại tuyến, bảng phí và quy định COD. Không sao chép thời hạn hay kết quả hủy của một hãng thành cam kết cho hãng khác.

**Điểm chốt:** hủy hoặc đổi đối tác trước xuất chỉ đáng tin khi quyết định có thẩm quyền, kiện được xác minh, quyền thực hiện cũ được xử lý, chỉ dẫn mới khớp nhãn và bảng kê, còn lịch sử và tiền vẫn đối chiếu được theo từng kiện. Trạng thái đẹp trên màn hình không thay được những điều kiện đó.

## Tài liệu tham khảo

- [GS1 Vietnam — Serial Shipping Container Code (SSCC)](https://gs1.gov.vn/en/standards/identify/sscc): căn cứ phân biệt nhận diện đơn vị logistics với chỉ dẫn vận chuyển của hãng. Mã kiện nội bộ trong ví dụ không được tuyên bố là SSCC chuẩn.
- [GS1 — What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-): cơ sở tham khảo cho việc lưu dữ liệu sự kiện theo đối tượng, thời gian, địa điểm và bối cảnh. Không suy từ EPCIS ra một thời điểm chuyển trách nhiệm pháp lý chung cho mọi hợp đồng.
- [UPS Vietnam — How To Void a UPS Shipment](https://www.ups.com/vn/en/support/shipping-support/view-void-shipments): ví dụ một hãng phân biệt thao tác hủy lô chưa gửi theo công cụ tạo lô. Trang cũng lưu ý một số thao tác hủy trên web không tự cập nhật dấu hủy trong WorldShip. Điều này minh họa nhu cầu đối chiếu các nơi cùng giữ thông tin, không phải quy tắc hủy dành cho A/B giả định.
