# Ngăn hai nhân viên cùng tiếp tục giao một kiện

> **Trọng tâm bài học:** Thiết kế quyền tiếp tục giao duy nhất cho từng kiện sau một lần giao thất bại, kể cả khi đổi nhân viên và thiết bị mất kết nối. **Nguyên tắc cốt lõi:** Quyền giao, trách nhiệm giữ hàng và nghĩa vụ COD là ba luồng phải đối chiếu bằng chứng riêng; dừng quyền cũ không có nghĩa kiện hoặc tiền đã được bàn giao.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và phân công khi xác định phạm vi chống giao chồng.
- Thiết kế điều kiện dừng quyền cũ, bàn giao kiện và kích hoạt duy nhất một quyền giao mới.
- Phân loại sự kiện gửi lại, quét khác mã nhưng trùng nghiệp vụ và bằng chứng đến muộn để chọn cách xử lý phù hợp.
- Đối chiếu nhật ký quét, bằng chứng giao hàng và bảng kê COD để giữ đúng trách nhiệm hàng và tiền khi chuyển người.
- Viết tiêu chí nghiệm thu cho yêu cầu đồng thời, giao một phần đơn, mất kết nối và lệch tiền thu hộ.

## Vấn đề nghiệp vụ sau một lần giao thất bại

Một kiện giao không thành công thường được đưa vào kế hoạch giao lại, chuyển cho nhân viên khác hoặc đưa về bưu cục để xử lý. Rủi ro xuất hiện khi hệ thống đã cho người mới tiếp tục giao nhưng người cũ vẫn giữ kiện, còn lệnh giao trên thiết bị hoặc đang lưu một kết quả chưa đồng bộ. Hai người có thể cùng gọi khách, cùng ghi nhận lần giao, cùng yêu cầu thu COD hoặc cùng khai báo giao thành công cho một kiện.

Không thể giải quyết vấn đề chỉ bằng thông báo “kiện đã có người nhận”. Cần xác định rõ **ai có quyền tiếp tục giao, ai đang giữ kiện thực tế và kết quả nào đã được chấp nhận**. Ba điều này phải được đối chiếu nhưng không được đánh đồng.

Bài học này tập trung vào việc phân tích quy tắc giao lại sau thất bại trong một quy trình logistics hợp lệ. Hàng hóa minh họa là hàng thông thường. Mục tiêu là ngăn giao chồng chéo mà không làm mất nhật ký quét mã, bằng chứng giao hàng hoặc dấu vết tiền thu hộ đã phát sinh.

## 1. Xác định đúng đối tượng cần kiểm soát

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không phải một đối tượng

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ minh họa |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán, có thể được chia thành nhiều kiện | Đơn DH-410 có hai kiện K-410A và K-410B |
| Kiện hàng | Đơn vị hàng hóa được nhận diện và bàn giao thực tế | K-410A có mã quét riêng |
| Vận đơn | Bản ghi dịch vụ vận chuyển liên kết với một hoặc nhiều kiện theo mô hình của doanh nghiệp | VD-410 liên kết hai kiện của DH-410 |
| Lần giao | Một lần thực hiện giao của một kiện, có người thực hiện và kết quả riêng | LG-A1 thất bại; LG-A2 là lần giao lại |
| Phân công tiếp tục giao | Quyền đang có hiệu lực để một nhân viên thực hiện bước tiếp theo đối với kiện | PC-A2 giao K-410A cho nhân viên Bình |
| Bản ghi bàn giao | Bằng chứng chuyển trách nhiệm giữ kiện giữa hai bên | An trả K-410A về bưu cục, Bình nhận lại từ bưu cục |

Trong bài, quy tắc chống giao chồng chéo được áp dụng **theo mã kiện**. Hai nhân viên có thể hợp lệ khi giao hai kiện khác nhau của cùng một đơn. Ngược lại, hai vận đơn hoặc hai mã hiển thị cùng trỏ tới một kiện vật lý không được trở thành cách lách quy tắc. BA cần làm rõ mã định danh kiện gốc và cách nhận diện nhãn thay thế.

Một lần giao thất bại là kết quả của một lần thực hiện. Nó không tự động có nghĩa là kiện đã về kho, nhân viên cũ đã hết trách nhiệm hay người khác đã đủ điều kiện giao lại.

### 1.2. Tách ba góc nhìn

- **Quyền thực hiện:** Ai được phép bắt đầu hoặc tiếp tục giao kiện lúc này?
- **Giữ hàng thực tế:** Ai hoặc vị trí nào đang có kiện, căn cứ vào lần bàn giao nào?
- **Kết quả đã xác nhận:** Lần giao nào đã thất bại, hoàn tất hoặc đang chờ đối soát?

Ví dụ: hệ thống đã thu hồi quyền giao của An nhưng An vẫn đang giữ kiện để mang về bưu cục. Không được suy ra Bình đã có kiện để bắt đầu giao. Cũng không được xóa trách nhiệm giữ hàng của An chỉ vì đã thu hồi lệnh giao trên ứng dụng.

## 2. Mô tả rủi ro trước khi đặt quy tắc

Một chuỗi sự kiện dễ gây lỗi:

1. An thực hiện lần giao LG-A1 đối với K-410A. Khách chưa nhận hàng.
2. An chọn “giao thất bại” trên thiết bị, nhưng thiết bị đang mất kết nối.
3. Điều phối thấy kiện chưa có kết quả mới và tạo yêu cầu chuyển cho Bình.
4. Một màn hình khác vẫn hiển thị An đang phụ trách; Bình lại nhận được danh sách giao mới.
5. An kết nối lại và gửi kết quả cũ, hoặc tiếp tục giao theo lệnh còn lưu trên máy.

Nếu quy tắc chỉ là “ghi nhận người cập nhật sau cùng”, kết quả có thể bị ghi đè theo thứ tự nhận dữ liệu. Nếu chỉ kiểm tra lúc mở màn hình, hai người có thể cùng vượt qua kiểm tra rồi cùng xác nhận sau đó.

Các hậu quả cần ghi vào yêu cầu nghiệp vụ gồm:

- Hai lần hẹn hoặc hai lần gọi khách cho cùng một kiện.
- Không rõ người chịu trách nhiệm khi mất kiện hoặc thiếu bằng chứng bàn giao.
- Một kiện có hai kết quả giao thành công hoặc hai khoản COD được đánh dấu phải thu.
- Kết quả thất bại đến muộn làm kiện đã giao thành công quay lại danh sách giao.
- Điều phối tưởng kiện đã chuyển cho Bình nhưng hàng vẫn nằm trên xe của An.

Mục tiêu kiểm soát không phải là cấm mọi người xem kiện. Nhiều vai trò vẫn cần tra cứu, đối soát và hỗ trợ khách. Phạm vi bị giới hạn là **thao tác tạo nghĩa vụ hoặc kết quả thực hiện giao**.

## 3. Các nguyên tắc bất biến

### 3.1. Một kiện chỉ có tối đa một quyền tiếp tục giao đang hiệu lực

Tại mọi thời điểm đã được hệ thống xác nhận:

```text
Số phân công tiếp tục giao đang hiệu lực của một mã kiện <= 1
```

Trong giai đoạn chờ làm rõ hoặc chờ bàn giao, con số này có thể bằng 0. Không bắt buộc lúc nào cũng có một người được giao quyền.

Một tổ hai người cùng đi giao vẫn phải có một người chịu trách nhiệm chính trên phân công. Người hỗ trợ không nhận một quyền giao độc lập có thể tự kết thúc cùng kiện. Nếu doanh nghiệp cần đồng thực hiện, phải mô tả vai trò hỗ trợ và quy tắc xác nhận riêng, không tạo hai chủ sở hữu độc lập.

### 3.2. Chuyển người không đồng nghĩa chỉ sửa tên nhân viên

Một lần chuyển quyền hợp lệ phải trả lời được:

1. Quyền cũ nào bị dừng hoặc thu hồi?
2. Kiện hiện ở đâu, bên nào xác nhận giữ hàng?
3. Quyền mới có hiệu lực từ điều kiện nghiệp vụ nào?
4. Các kết quả và khoản tiền còn treo được xử lý thế nào?

Trong lúc chuyển, quyền cũ không được tiếp tục tạo kết quả giao bình thường; quyền mới cũng chưa được tự động hoạt động nếu chưa đủ điều kiện bàn giao. Nhân viên cũ có thể còn quyền trả hàng, xác nhận bàn giao và nộp tiền, nhưng các quyền này khác với quyền tiếp tục giao.

### 3.3. Không dùng thứ tự đến của bản tin làm sự thật duy nhất

Nhật ký cần phân biệt thời điểm sự việc được khai báo xảy ra trên thiết bị và thời điểm hệ thống nhận dữ liệu. Đồng hồ thiết bị có thể sai; dữ liệu có thể đến muộn.

Một thông điệp hợp lệ về mặt định dạng không mặc nhiên có quyền thay đổi trạng thái hiện tại. Hệ thống phải kiểm tra nó thuộc phân công và lần giao nào, quyền đó còn hiệu lực khi xử lý hay đã thuộc giai đoạn cần đối soát.

### 3.4. Không xóa sự thật vật lý hoặc tài chính để làm sạch trạng thái

Bằng chứng cho thấy người cũ đã trao hàng hoặc nhận tiền, dù gửi muộn, phải được giữ để điều tra. Tuy nhiên, không tự động dùng bằng chứng đó để ghi đè mọi kết quả mới. Trường hợp mâu thuẫn cần tạm dừng xử lý tiếp và đối soát.

Mục tiêu là một kết quả nghiệp vụ được chấp nhận cho mỗi phần việc, không phải chỉ còn một dòng dữ liệu trong cơ sở lưu trữ.

## 4. Thiết kế vòng đời phân công và bàn giao

Nên mô tả trạng thái quyền giao tách khỏi trạng thái vật lý của kiện. Tên dưới đây là mô hình minh họa, không phải bộ tên bắt buộc cho mọi doanh nghiệp.

| Trạng thái quyền | Ai được tiếp tục giao? | Ý nghĩa vận hành |
|---|---|---|
| Chờ điều kiện | Chưa ai | Đang kiểm tra lịch hẹn, kiện, COD hoặc dữ liệu thiếu |
| Đang hiệu lực | Một nhân viên xác định | Có thể bắt đầu hoặc tiếp tục lần giao theo phạm vi được cấp |
| Tạm dừng | Không ai được tạo bước giao mới | Cần làm rõ xung đột, mất kết nối hoặc ngoại lệ |
| Chờ bàn giao | Không ai được tiếp tục giao | Quyền cũ đã dừng; hàng đang được thu hồi hoặc chuyển giao |
| Đã kết thúc/thu hồi | Không còn quyền trong phân công đó | Vẫn xem được lịch sử, gửi bằng chứng bổ sung theo luồng kiểm soát |

“Đã giao thành công”, “giao thất bại”, “đang hoàn” là trạng thái kết quả hoặc hành trình của kiện, không nên bị trộn tùy tiện vào trạng thái quyền. Chẳng hạn, kiện đang chờ giao lại có thể chưa có phân công hiệu lực; kiện giao thất bại vẫn có thể đang do An giữ.

### 4.1. Chuyển từ An sang Bình qua bưu cục

1. Điều phối yêu cầu dừng phân công của An và ghi lý do chuyển.
2. Hệ thống xác nhận dừng quyền tạo bước giao mới, lưu người thao tác và phạm vi dừng.
3. An mang kiện về, quét mã trả; bưu cục đối chiếu nhãn, tình trạng niêm phong và xác nhận nhận.
4. Những kết quả ngoại tuyến hoặc tiền còn treo được đưa vào đối soát. Nếu ảnh hưởng đến khả năng giao lại, chưa được giải phóng kiện.
5. Bình nhận đúng mã kiện; bưu cục và Bình hoàn tất bằng chứng xuất giao theo quy trình.
6. Phân công mới có hiệu lực; lần giao mới mang mã riêng và liên kết với lần thất bại trước.

Có thể tạo trước bản dự kiến cho Bình để lập tuyến, nhưng cần hiển thị rõ **chưa được phép giao**. Bản dự kiến không được xuất hiện như một nhiệm vụ sẵn sàng để nhân viên hoàn tất.

### 4.2. Bàn giao trực tiếp ngoài tuyến

Nếu doanh nghiệp cho phép, cần có xác nhận hai bên hoặc cơ chế thay thế được phê duyệt, mã kiện, thời điểm, vị trí khai báo và tình trạng hàng. Vị trí khai báo hỗ trợ đối chiếu, không tự nó chứng minh hàng đã chuyển tay.

Không kích hoạt Bình chỉ vì An gửi yêu cầu chuyển. Bàn giao trực tiếp phải có bằng chứng nhận kiện theo quy tắc. Nếu một bên không xác nhận được, chuyển sang ngoại lệ; không xem im lặng là đồng ý.

### 4.3. Sơ đồ quyết định cấp lại quyền giao

```mermaid
flowchart TD
    A["Yêu cầu chuyển nhân viên sau giao thất bại"] --> B["Dừng quyền tạo bước giao mới của người cũ"]
    B --> C{"Đã xác minh dừng thực hiện và thu hồi kiện?"}
    C -->|Chưa| D["Chờ xác minh; người cũ vẫn chịu trách nhiệm giữ hàng"]
    D --> C
    C -->|Rồi| E{"Có bằng chứng giao hoặc COD mâu thuẫn?"}
    E -->|Có| F["Tạm dừng giao lại; đối soát hàng và tiền"]
    F --> G{"Kết luận còn đủ điều kiện giao lại?"}
    G -->|Không| H["Ghi kết luận và xử lý nghĩa vụ còn lại; không cấp quyền mới"]
    G -->|Có| I["Xác nhận bàn giao đúng kiện cho người mới"]
    E -->|Không| I
    I --> J["Kiểm tra và xác nhận duy nhất một phân công hiệu lực"]
    J --> K["Tạo lần giao mới; áp dụng COD còn phải thu của kiện"]
```

Trong sơ đồ, “dừng thực hiện” phải được chứng minh theo chính sách ngoại tuyến ở mục 6, không chỉ bằng trạng thái máy chủ. Bằng chứng bổ sung có thể được tiếp nhận ở mọi bước nhưng không tự mở lại quyền cũ; nếu phát hiện mâu thuẫn mới, quay về luồng đối soát trước khi tiếp tục.

## 5. Bộ quy tắc nghiệp vụ có thể nghiệm thu

| Mã | Quy tắc | Kết quả mong muốn khi không đạt |
|---|---|---|
| QG-01 | Mỗi kiện chỉ có một phân công giao đang hiệu lực | Yêu cầu cạnh tranh không được tạo quyền thứ hai |
| QG-02 | Khi xác nhận nhận việc hoặc bắt đầu giao, phải kiểm tra lại quyền hiện tại | Từ chối thao tác trên dữ liệu màn hình cũ và hiển thị hướng xử lý |
| QG-03 | Mỗi thao tác giao phải gắn mã kiện, mã phân công và mã lần giao tương ứng | Không gán thông điệp thiếu ngữ cảnh vào phân công đang mở một cách suy đoán |
| QG-04 | Đổi người phải kết thúc quyền cũ và kiểm tra đủ bằng chứng bàn giao trước khi kích hoạt quyền mới | Giữ kiện ở trạng thái chờ; không có khoảng chồng quyền |
| QG-05 | Gửi lại cùng một sự kiện không tạo thêm lần giao, kết quả hoặc nghĩa vụ COD | Trả lại kết quả đã ghi nhận và lưu dấu gửi lại khi cần |
| QG-06 | Thông điệp thuộc quyền cũ không tự thay đổi quyền mới hoặc lùi trạng thái kiện | Lưu bằng chứng, đánh dấu đến muộn và đưa vào luồng đối soát thích hợp |
| QG-07 | Kiện đã hoàn tất giao không được mở lại bằng thao tác giao lại thông thường | Chỉ xử lý điều chỉnh qua quy trình được phân quyền, có lý do và dấu vết |
| QG-08 | Tạm dừng quyền giao không xóa nghĩa vụ giữ hàng hoặc nghĩa vụ nộp tiền | Hàng và tiền vẫn có người chịu trách nhiệm cho tới khi bàn giao/đối soát xong |
| QG-09 | Việc giám sát can thiệp không được bỏ qua bằng chứng về kiện và tiền | Ghi người duyệt, căn cứ, phạm vi và việc cần xử lý tiếp |

### 5.1. Dùng phiên bản quyền để nhận ra lệnh cũ

Mỗi lần chuyển người hoặc cấp lại quyền có thể mang một số phiên bản tăng dần, ví dụ K-410A có quyền giao phiên bản 7 của An, sau đó là phiên bản 8 của Bình. Thao tác gửi từ thiết bị phải cho biết nó dựa trên phiên bản nào.

Nếu thiết bị An gửi yêu cầu tiếp tục với phiên bản 7 sau khi phiên bản 8 đã có hiệu lực, hệ thống không chấp nhận thao tác đó như một bước giao mới. Đây là cách nhận diện lệnh cũ về mặt nghiệp vụ; không yêu cầu BA phải chọn công nghệ lưu trữ cụ thể.

Việc so quyền và xác nhận thay đổi phải có một kết quả nhất quán: không thể để hai yêu cầu đều được chấp nhận do cùng đọc một trạng thái “chưa có người nhận”. BA cần đưa yêu cầu đồng thời vào tiêu chí nghiệm thu, thay vì chỉ viết một bước kiểm tra trên màn hình.

### 5.2. Quét mã không phải lúc nào cũng là nhận quyền giao

Một lượt quét có thể để kiểm đếm, tìm vị trí, nhận bàn giao hoặc bắt đầu giao. Cùng một mã kiện được nhiều người quét không có nghĩa nhiều người được nhận việc.

Nhật ký quét nên thể hiện mục đích quét, người và thiết bị thực hiện, mã sự kiện, thời điểm khai báo, thời điểm tiếp nhận, vị trí nghiệp vụ và kết quả xử lý. Một lượt quét sai quyền vẫn có thể được giữ làm bằng chứng quan sát; nó không được tự sinh phân công.

Hai bản tin có cùng mã sự kiện là trường hợp gửi lại rõ ràng. Hai sự kiện khác mã nhưng cùng nhận một kiện cũng có thể là thao tác trùng về nghiệp vụ. Ngoài nhận diện gửi lại, vẫn phải kiểm tra trạng thái và quyền hiện tại để không tạo tác động thứ hai.

## 6. Mất kết nối: không được giải phóng quyền chỉ vì hết thời gian

Đây là điểm dễ tạo cảm giác an toàn giả. Nếu ứng dụng của An còn cho phép giao ngoại tuyến, việc máy chủ cho quyền của An “hết hạn” không làm chiếc điện thoại tự biết để dừng lại. Cấp quyền cho Bình ngay sau một khoảng im lặng có thể tạo hai người cùng tin rằng mình được phép giao.

Doanh nghiệp cần chọn một chính sách có thể thực hiện được:

| Chính sách | Điều kiện vận hành | Hệ quả cần chấp nhận |
|---|---|---|
| Chỉ bắt đầu bước giao mới khi xác nhận trực tuyến | Thiết bị phải kiểm tra quyền trước bước thực hiện được quy định | Mất mạng có thể làm chậm giao; sự việc đã thực hiện trước đó vẫn phải được lưu |
| Cho phép tiếp tục ngoại tuyến trong phạm vi đã cấp | Trong thời gian đó không cấp quyền chồng cho người khác; việc chuyển phải có xác nhận dừng và/hoặc thu hồi kiện đủ tin cậy | Khó điều phối lại nhanh khi người cũ chưa liên lạc được |
| Chuyển theo ngoại lệ kiểm soát | Có bằng chứng kiện đã được thu hồi, làm rõ việc đang thực hiện và phê duyệt theo quy trình | Cần thao tác tại hiện trường và đối soát, không chỉ bấm ghi đè |

Không nên cam kết “tuyệt đối không giao trùng ngoài thực tế” nếu vẫn cho phép người cũ hành động ngoại tuyến và không xác định được nơi giữ kiện. Hệ thống có thể ngăn hai quyền trực tuyến, nhưng bảo đảm vận hành còn phụ thuộc việc dừng thực hiện và bàn giao hàng.

Khi không liên lạc được với An, có thể tạm dừng quyền trên máy chủ và đánh dấu chờ xác minh. Chỉ riêng hết giờ, thiếu tín hiệu định vị hoặc không có lượt quét mới không đủ chứng minh An chưa giao hàng.

Thiết bị ngoại tuyến cần thể hiện dữ liệu quyền có thể đã cũ. Khi kết nối trở lại, phải đồng bộ trạng thái trước khi cho bắt đầu bước giao mới. Kết quả đã phát sinh được gửi như bằng chứng của thời điểm trước, không giả làm thao tác mới dưới quyền hiện tại.

## 7. Dữ liệu tối thiểu và dấu vết trách nhiệm

### 7.1. Phân công

- Mã phân công, mã kiện gốc và nhân viên chịu trách nhiệm.
- Phiên bản quyền, trạng thái quyền, điều kiện và thời điểm có hiệu lực/kết thúc.
- Mã lần giao được phép thực hiện; liên kết với lần giao thất bại trước nếu có.
- Lý do tạo, dừng hoặc chuyển quyền; người yêu cầu, người phê duyệt theo phân quyền.
- Mã bàn giao làm căn cứ nhận kiện, cùng các ngoại lệ chưa xử lý.

### 7.2. Sự kiện và bằng chứng

- Mã sự kiện ổn định để nhận diện gửi lại, mã kiện, phân công, phiên bản quyền, lần giao.
- Loại thao tác và mục đích quét; người, thiết bị, thời điểm khai báo và thời điểm nhận.
- Kết quả chấp nhận, từ chối hoặc chờ đối soát; lý do và liên kết tới sự kiện liên quan.
- Bằng chứng giao hàng: xác nhận người nhận theo chính sách, chứng từ, ảnh hoặc dữ liệu được cho phép.
- Bằng chứng bàn giao giữa người giữ hàng, thay vì suy ra từ việc đổi tên phân công.

### 7.3. Tiền COD

- Khoản cần thu được phân bổ hợp lệ cho kiện hoặc phần hàng được giao.
- Mã biên nhận, số tiền thực thu, người thu, lần giao liên quan và phương thức thu.
- Trạng thái nộp/quyết toán, dòng bảng kê liên quan và chênh lệch cần xử lý.

Chỉ lưu dữ liệu cá nhân và bằng chứng thực sự cần cho quy trình, với quyền xem phù hợp. Người có quyền điều phối không mặc nhiên được sửa khoản tiền đã ghi nhận hoặc xóa bằng chứng giao hàng.

## 8. Sản phẩm mẫu: giao lại một trong hai kiện

### 8.1. Dữ kiện minh họa

Đơn DH-410 có hai kiện K-410A và K-410B, cùng liên kết với VD-410. Theo thỏa thuận của tình huống, khách được nhận từng kiện và COD được phân bổ: K-410A là **500.000 đồng**, K-410B là **300.000 đồng**. Không có phí phát sinh khác trong ví dụ.

K-410B đã giao xong và thu đủ 300.000 đồng. K-410A đang do An giữ sau lần giao LG-A1 thất bại, chưa thu tiền. Điều phối muốn giao lại K-410A cho Bình. Quyền hiện tại của An là phiên bản 7.

| Bước | Sự kiện | Quyết định đúng |
|---|---|---|
| 1 | Điều phối lập đề xuất giao lại cho Bình | Chỉ là dự kiến; Bình chưa được bắt đầu |
| 2 | Quyền của An được dừng, chờ nhận lại hàng | Không có quyền tiếp tục giao; An vẫn chịu trách nhiệm giữ kiện |
| 3 | An trả K-410A, bưu cục nhận đủ và xác minh không còn kết quả/tiền treo ảnh hưởng giao lại | Ghi bàn giao; giữ lịch sử LG-A1 |
| 4 | Bình quét nhận K-410A, bưu cục xác nhận xuất giao | Cấp quyền phiên bản 8, tạo LG-A2 |
| 5 | Thiết bị An gửi lại sự kiện thất bại của LG-A1 | Nếu cùng sự kiện đã nhận, không tạo thêm; nếu là bằng chứng bổ sung, lưu đúng LG-A1, không thay đổi LG-A2 |
| 6 | Bình giao xong K-410A, có bằng chứng và thu 500.000 đồng | Ghi kết quả LG-A2; khoản thu thuộc Bình và lần giao này |

Sau bước 6, tổng COD đã thu của đơn là **800.000 đồng**, gồm 300.000 đồng của K-410B và 500.000 đồng của K-410A. Không tạo thêm khoản phải thu 800.000 đồng cho Bình chỉ vì Bình đang phụ trách một phần của đơn.

### 8.2. Nhánh ngoại lệ độc lập: An gửi bằng chứng đã thu tiền

Giả sử ở một tình huống khác, trước khi bàn giao được xác nhận, An gửi bằng chứng cho rằng đã trao K-410A và nhận 500.000 đồng khi ngoại tuyến. Đây không còn là một kiện chắc chắn đủ điều kiện giao lại.

Cần tạm dừng kế hoạch của Bình, kiểm tra hiện trạng kiện, bằng chứng giao và biên nhận. Nếu bằng chứng mâu thuẫn với lượt nhận hàng tại bưu cục, mở hồ sơ đối soát chứ không tự chọn bản tin đến sau. Nếu Bình đã có quyền, phải dừng thực hiện mới và xác minh ngay, không yêu cầu thu lại tiền.

Khi kết luận khoản thu của An là thực tế, khoản đó phải được phản ánh vào nghĩa vụ nộp tiền của An theo quy trình tài chính, kể cả khi thao tác trên quyền cũ không được tự động chấp nhận. “Không hợp lệ về quyền thao tác” không có nghĩa “không có tiền đã thu”. Đây là nhánh thay thế, không cộng thêm 500.000 đồng vào kết quả bình thường ở mục trước.

### 8.3. Đầu ra hoàn chỉnh để giao cho nhóm triển khai và nghiệm thu

**Phạm vi:** chỉ chuyển K-410A; không đổi quyền, bằng chứng hoặc khoản thu của K-410B. Phân công dự kiến của Bình không được tạo nghĩa vụ giao hoặc thu tiền trước khi đủ điều kiện.

| Tình huống kiểm tra | Quyền và hành động được chấp nhận | Dấu vết hàng và tiền bắt buộc |
|---|---|---|
| Vừa lập dự kiến cho Bình, An vẫn giữ K-410A | Bình chỉ xem dự kiến; chưa được bắt đầu LG-A2 | Ghi An là người giữ hàng; COD còn phải thu của K-410A là 500.000 đồng, chưa ghi một khoản thực thu |
| Đã dừng quyền 7 nhưng chưa nhận lại kiện hoặc chưa rõ kết quả ngoại tuyến | Không cấp quyền hiệu lực cho Bình; cho An thực hiện trả hàng, gửi bằng chứng và nộp tiền theo luồng riêng | Giữ hồ sơ chờ xác minh, người chịu trách nhiệm và điều kiện còn thiếu |
| Bưu cục đã nhận K-410A, kiểm tra không có vướng mắc giao/COD, Bình nhận xuất giao | Thu hồi/kết thúc quyền 7; xác nhận duy nhất quyền 8 của Bình và tạo LG-A2 | Liên kết đủ hai chặng bàn giao An → bưu cục → Bình, LG-A1 và khoản còn phải thu 500.000 đồng |
| An gửi lại đúng sự kiện thất bại LG-A1 đã ghi nhận | Trả lại kết quả đã xử lý; không đổi LG-A2, không tạo lần thất bại mới | Giữ cùng mã sự kiện và liên kết LG-A1; không phát sinh dòng COD |
| Bình hoàn tất giao, bằng chứng đạt và biên nhận thu 500.000 đồng hợp lệ | Chấp nhận thành công LG-A2, kết thúc quyền giao của Bình | Ghi một khoản thu của Bình, liên kết bằng chứng giao và dòng bảng kê chờ nộp; K-410B vẫn có khoản thu 300.000 đồng riêng |
| Bằng chứng muộn của An cho thấy có thể đã giao/thu 500.000 đồng | Không ghi đè theo thời điểm nhận; dừng thực hiện mới và đưa vào đối soát | Bảo toàn cả bằng chứng, không tự thu lại hoặc cộng tiền lần hai; ghi kết luận và người chịu nghĩa vụ nộp sau xác minh |

**Tiêu chí bàn giao kết quả bình thường:** Nhật ký thể hiện duy nhất LG-A2 thành công cho lần giao lại K-410A; quyền 7 đã kết thúc, quyền 8 cũng kết thúc sau hoàn tất. Chuỗi giữ hàng truy từ An qua bưu cục đến Bình rồi người nhận theo bằng chứng giao. Bảng kê có khoản thu K-410A 500.000 đồng của Bình và K-410B 300.000 đồng của người đã giao K-410B; tổng thực thu là 800.000 đồng. “Đã thu khách” chưa đồng nghĩa “đã nộp bưu cục”: mỗi khoản vẫn phải có trạng thái nộp/quyết toán riêng.

Ba tiêu chí Given–When–Then bổ sung để chốt sản phẩm:

- **AC-01:** Cho trước K-410A đã đủ điều kiện xuất giao và chưa có quyền mới hiệu lực, khi hai yêu cầu cấp quyền cùng được xử lý, thì chỉ một yêu cầu được xác nhận; yêu cầu còn lại không tạo nhiệm vụ có thể bắt đầu và được trả về người đang có quyền.
- **AC-02:** Cho trước quyền 8 đã có hiệu lực hợp lệ, khi thiết bị An dùng quyền 7 gửi yêu cầu bắt đầu giao mới, thì yêu cầu không thay đổi hành trình hiện tại; hệ thống lưu lý do từ chối và vẫn có đường tiếp nhận bằng chứng cũ để đối soát.
- **AC-03:** Cho trước khoản thu 500.000 đồng của LG-A2 đã được chấp nhận, khi thiết bị Bình gửi lại cùng mã biên nhận/sự kiện, thì bảng kê vẫn chỉ có một khoản thu; nếu bản gửi lại khác số tiền, hệ thống báo mâu thuẫn chứ không ghi đè âm thầm.

### 8.4. Vì sao chọn thiết kế này?

1. **Khóa phạm vi theo kiện:** K-410B đã giao không bị kéo trở lại tuyến, nhưng hai nhãn cùng trỏ K-410A vẫn phải quy về một mã gốc. Thiết kế tránh vừa khóa quá rộng cả đơn vừa bỏ lọt kiện bị đổi nhãn.
2. **Tách dự kiến khỏi hiệu lực:** Điều phối được lập tuyến trước mà không trao quyền thực hiện khi hàng chưa về. Bằng chứng hai chặng bàn giao ngăn việc sửa tên nhân viên làm mất người chịu trách nhiệm giữ kiện.
3. **Gắn quyền, lần giao và sự kiện:** Phiên bản quyền chặn lệnh cũ; mã lần giao giữ đúng lịch sử; mã sự kiện nhận diện gửi lại. Ba dấu vết giải quyết ba vấn đề khác nhau nên không thay thế cho nhau.
4. **Tách tiền phải thu, thực thu và đã nộp:** Chỉ 500.000 đồng gắn với K-410A trong nhánh bình thường. Nhánh bằng chứng muộn cần xác minh người thực sự đã thu, không chuyển công nợ bằng cách đổi người giao và không cộng dồn hai nhánh độc lập.

## 9. Các ngoại lệ BA phải chốt với vận hành

### 9.1. Giao một phần

Nếu một đơn có nhiều kiện, ngăn chồng quyền từng kiện; không khóa cả đơn khi không cần thiết. Nếu kiện được phép mở để giao một phần nội dung, phải có quy tắc tách đơn vị hàng, phần còn lại, COD và bằng chứng. Không tạo hai người cùng giao nguyên mã kiện để mô phỏng hai phần hàng.

Trường hợp kiện niêm phong không được chia, “giao một phần đơn” chỉ có thể là giao một số kiện của đơn theo thỏa thuận, không tự ý mở kiện.

### 9.2. Cập nhật sai thứ tự

Bản tin “bắt đầu giao” đến sau “giao thành công” của cùng lần giao không được làm kiện quay lại đang giao. Bản tin “giao thất bại” của lần cũ không được kết thúc lần mới. Hệ thống giữ thông điệp, đánh giá trong đúng ngữ cảnh và chỉ cập nhật phần dữ liệu cho phép.

### 9.3. Quét nhầm hoặc quét trùng

Quét một kiện không nằm trong danh sách được nhận phải báo rõ: không thuộc phân công, đang chờ bàn giao hoặc đã hoàn tất. Không chỉ báo lỗi chung làm nhân viên tiếp tục thử nhiều lần. Quét trùng một bước nhận đã thành công trả lại kết quả cũ; không tăng số kiện nhận hoặc số lần giao.

### 9.4. Chuyển sang hoàn hàng

Không để quyền giao lại và quyền xuất hoàn cùng có hiệu lực cho một kiện theo hai hướng mâu thuẫn. Chuyển sang hoàn phải có quyết định nghiệp vụ và bàn giao tương ứng. Một kế hoạch giao lại còn treo phải được hủy hoặc dừng rõ ràng trước khi xuất hoàn.

### 9.5. Không tìm thấy kiện hoặc mất thiết bị

Khóa thao tác trên tài khoản/thiết bị không chứng minh đã thu hồi kiện. Cần xác định người giữ hàng, các kết quả ngoại tuyến và tiền chưa nộp. Nếu chưa rõ, giữ ngoại lệ để xử lý; giám sát không được hợp thức hóa quyền mới chỉ bằng quyền quản trị.

### 9.6. Lệch COD

Một lần giao có bằng chứng hàng đã trao nhưng thu thiếu tiền cần luồng lệch tiền, không tự động tạo một lần giao mới cho nhân viên khác để thu bù như giao nguyên kiện. Trách nhiệm thu bổ sung hoặc xử lý chênh lệch phải được xác định riêng, tránh giao lại hàng đã không còn trong mạng lưới.

## 10. Tiêu chí nghiệm thu theo tình huống

Các kiểm thử cần quan sát cả danh sách công việc, quyền thao tác, nhật ký kiện, bằng chứng và bảng kê COD. Chỉ kiểm tra một thông báo trên màn hình chưa đủ.

| Mã | Cho trước và thao tác | Kết quả cần kiểm chứng |
|---|---|---|
| NT-01 | K-410A chưa có quyền hiệu lực; hai điều phối đồng thời cấp cho An và Bình | Chỉ một yêu cầu được xác nhận có hiệu lực; yêu cầu còn lại nhận trạng thái hiện tại; không sinh hai nhiệm vụ có thể bắt đầu |
| NT-02 | Bình đang xem bản dự kiến; kiện chưa được nhận bàn giao | Bình không thể bắt đầu giao hoặc xác nhận kết quả; giao diện chỉ rõ điều kiện còn thiếu |
| NT-03 | An mở màn hình theo quyền 7; sau đó quyền 8 của Bình được cấp hợp lệ | Khi An xác nhận bước mới bằng quyền 7, hệ thống không cho thay đổi hành trình hiện tại; vẫn ghi dấu yêu cầu cũ |
| NT-04 | An gửi lại cùng sự kiện nhận/trả kiện nhiều lần vì mạng chập chờn | Một tác động nghiệp vụ; không tăng số lượng nhận, trả hoặc số lần giao |
| NT-05 | Hai lượt quét khác mã sự kiện cùng cố nhận K-410A | Vẫn không tạo hai phân công; phân biệt quét quan sát và nhận quyền |
| NT-06 | Quyền cũ im lặng quá ngưỡng; chưa xác minh kiện và còn khả năng giao ngoại tuyến | Không tự cấp quyền chồng chỉ do hết thời gian; đưa vào chờ xác minh theo chính sách |
| NT-07 | Sự kiện thất bại LG-A1 đến sau khi LG-A2 đã bắt đầu | Lưu ở lịch sử LG-A1, không đóng LG-A2 hoặc trả kiện về trạng thái thất bại hiện tại |
| NT-08 | Kết quả thành công có bằng chứng đã được chấp nhận; bản tin bắt đầu đến muộn | Không lùi trạng thái; không mở thêm lần giao |
| NT-09 | K-410B đã giao 300.000 đồng; chỉ chuyển K-410A cho Bình | Quyền và COD của K-410B không đổi; Bình chỉ nhận nghĩa vụ 500.000 đồng của K-410A |
| NT-10 | An gửi bằng chứng giao/thu tiền muộn, mâu thuẫn với quyền mới | Chặn tự động tiếp tục ở phạm vi cần thiết, mở đối soát; không xóa bằng chứng hoặc yêu cầu khách trả lần nữa |
| NT-11 | Ghi nhận thu 500.000 đồng bị gửi lại | Một khoản thu, một nghĩa vụ nộp tương ứng; bảng kê không tăng thành 1.000.000 đồng |
| NT-12 | Điều phối chuyển kiện sang hoàn trong khi có đề xuất giao lại | Không có quyền giao và xuất hoàn xung đột; lịch sử quyết định và bàn giao vẫn truy vết được |

Với NT-01, cần thực hiện yêu cầu thực sự đồng thời hoặc có khoảng chồng xử lý, không chỉ thao tác lần lượt. Với NT-06, cần mô phỏng thiết bị cũ còn dữ liệu ngoại tuyến; tắt màn hình của người cũ không chứng minh quyền đã được thu hồi trong thực tế.

## 11. Cách vận hành khi phát hiện xung đột

Một hồ sơ xung đột cần hiển thị mã kiện, người giữ hàng cuối cùng đã xác nhận, các quyền liên quan, lần giao, bằng chứng và tình trạng tiền. Không bắt điều phối tự ghép thông tin từ những dòng trạng thái rời rạc.

Trình tự xử lý gợi ý:

1. Tạm dừng bước giao mới và thu COD mới của kiện bị ảnh hưởng. Không khóa các kiện khác của đơn nếu không có lý do.
2. Xác định hiện trạng hàng bằng kiểm tra thực tế và chuỗi bàn giao.
3. Đối chiếu nhật ký quét, bằng chứng giao, thời điểm sự việc và thời điểm đồng bộ.
4. Đối chiếu biên nhận và bảng kê để xác định tiền do ai đã thu, còn phải nộp hay có sai lệch.
5. Người có thẩm quyền quyết định kết quả được công nhận, điều chỉnh cần thực hiện và người tiếp tục chịu trách nhiệm.
6. Chỉ mở lại quyền phù hợp sau khi điều kiện an toàn nghiệp vụ đã rõ; thông báo lại thiết bị và lưu căn cứ quyết định.

Không dùng thao tác xóa lịch sử, đổi mã lần giao hoặc chuyển tiền sang người mới chỉ để hệ thống hết cảnh báo.

Các chỉ số hữu ích gồm số yêu cầu giao chồng bị chặn, số kiện chờ xác minh quyền và hàng, thời gian hoàn tất bàn giao, số bằng chứng đến muộn phải đối soát và số chênh lệch COD liên quan chuyển người. Cần phân biệt số bản tin gửi lại với số vụ xung đột thực sự để không phóng đại chất lượng kém của vận hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ sửa tên An thành Bình trong phân công | Gộp quyền với việc giữ hàng, khiến hệ thống báo Bình giữ kiện trong khi hàng vẫn trên xe An | Sai: đổi tên là hoàn tất. Đúng: dừng quyền cũ, ghi An còn giữ hàng, xác nhận nhận lại/xuất giao rồi mới kích hoạt quyền Bình |
| Chọn trạng thái từ bản tin đến sau cùng | Mạng trễ làm thất bại của LG-A1 đến sau khi LG-A2 bắt đầu, dẫn tới lùi hành trình hoặc đóng nhầm lần giao | Gắn bản tin với lần giao, quyền và thời điểm liên quan; lưu bản tin cũ vào LG-A1, không dùng nó để kết thúc LG-A2 |
| Cấp lại quyền ngay khi thiết bị cũ im lặng quá lâu | Nhầm mất tín hiệu với dừng thực hiện; An vẫn có thể giao ngoại tuyến | Đưa vào chờ xác minh, kiểm tra dừng thực hiện và thu hồi hàng theo chính sách; không dùng riêng ngưỡng thời gian để cấp quyền chồng |
| Xem mọi lượt quét là xác nhận nhận việc | Quét kiểm đếm hoặc tìm hàng tạo nhầm quyền giao thứ hai | Yêu cầu mục đích quét rõ ràng; quét quan sát chỉ ghi nhật ký, còn nhận quyền phải qua kiểm tra phân công và bằng chứng bàn giao |
| Chỉ khử trùng bằng mã sự kiện | Hai lượt quét khác mã cùng cố nhận kiện vẫn tạo hai tác động nếu chỉ so mã | Kiểm tra cả mã sự kiện lẫn điều kiện trạng thái/quyền hiện tại; lượt nhận thứ hai không sinh phân công hoặc tăng số kiện, dù mang mã mới |
| Giao toàn bộ COD của đơn cho nhân viên giao lại một kiện | Không phân biệt khoản đã thu của kiện khác, dễ yêu cầu khách trả lại tiền | Đối chiếu theo kiện và biên nhận: Bình chỉ thu 500.000 đồng cho K-410A; giữ nguyên 300.000 đồng đã thu của K-410B |
| Xóa bằng chứng thu tiền vì người gửi đã hết quyền | Đồng nhất quyền thao tác với sự thật tài chính, làm mất dấu tiền đã thu và nghĩa vụ nộp | Từ chối tác động tự động của quyền cũ nhưng lưu bằng chứng vào hồ sơ đối soát; xác minh người thu, số tiền và bảng kê trước khi điều chỉnh |

## Bài thực hành

Các bài dưới đây độc lập. Mã kiện, số tiền và kết quả của bài này không chuyển sang bài khác; dữ kiện chỉ dùng để phân tích nghiệp vụ.

1. **Xác định đúng phạm vi chuyển giao.** Đơn DH-L60 có hai kiện niêm phong, được phép nhận từng kiện. K-L1 đã giao và thu 120.000 đồng; K-L2 giao thất bại, còn phải thu 280.000 đồng, do Hòa giữ. Hòa còn quyền giao hiệu lực, điều phối mới lập dự kiến cho Mai, chưa có bàn giao. Hãy lập bảng bốn dòng cho quyền của Hòa, quyền của Mai, người giữ K-L2 và COD còn phải thu; nêu phần nào của DH-L60 không được thay đổi khi chuyển K-L2.
2. **Phân loại quét trùng và cập nhật sai thứ tự.** K-M20 đã được bàn giao hợp lệ, quyền 8 của Bình và lần LG-M2 đang hiệu lực. LG-M1 của An đã thất bại với sự kiện E-M1 được chấp nhận. Máy chủ lần lượt nhận: (a) gửi lại E-M1 đúng nội dung; (b) E-M2 là bản tin bắt đầu LG-M1, khai báo đã xảy ra trước thất bại nhưng đến muộn; (c) E-M3 là lượt quét kiểm đếm tại bưu cục của An, không yêu cầu nhận quyền; (d) E-M4 là yêu cầu bắt đầu giao mới của An dựa trên quyền 7. Không bản tin nào kèm bằng chứng giao hoặc thu tiền mới. Hãy lập bảng bốn dòng nêu cách lưu, tác động trạng thái và phản hồi vận hành cho từng bản tin.
3. **Xử lý thiếu COD mà không tạo giao chồng.** K-C31 có COD phải thu 450.000 đồng, đã được Bình trao khách với bằng chứng giao hợp lệ theo phân công hiện tại. Biên nhận R-C31 ghi thực thu 430.000 đồng, chưa nộp; thiết bị gửi lại đúng biên nhận đó hai lần. Điều phối đề nghị tạo một lần giao nguyên kiện mới cho An để thu đủ 450.000 đồng. Hãy tính ba số: thực thu duy nhất, thiếu cần xử lý, tiền còn phải nộp theo biên nhận hiện có; viết ba tiêu chí nghiệm thu cho gửi lại, xử lý lệch tiền và đề nghị giao lại. Không giả định đã có quyết định miễn thiếu hoặc hoàn tiền.
4. **Thiết kế điều kiện mở lại khi người cũ mất kết nối.** Một đơn có hai kiện K-X và K-Y. COD được phép thu theo kiện: K-X là 420.000 đồng, K-Y là 180.000 đồng. K-Y đã giao xong, thu đủ. K-X có lần giao đầu thất bại và Lan vẫn giữ hàng. Điều phối tạo dự kiến chuyển K-X cho Minh. Thiết bị Lan mất kết nối, chưa có xác nhận dừng trên thiết bị và chưa có bản ghi nhận lại kiện. Minh nhìn thấy K-X trong danh sách dự kiến. Sau đó máy chủ nhận một sự kiện quét của Minh, rồi nhận bản tin thất bại cũ của Lan; không có bằng chứng K-X đã được bàn giao thực tế. Hãy lập quyết định có cho Minh giao hay không, giải thích giá trị của thứ tự bản tin, liệt kê trách nhiệm còn lại của Lan, tính COD còn phải thu và viết điều kiện bằng chứng trước khi kích hoạt Minh. Nếu bằng chứng mới mâu thuẫn, chỉ rõ nhánh xử lý.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bảng quyền, hàng và tiền:**

   | Nội dung | Kết luận |
   |---|---|
   | Quyền Hòa | Đang hiệu lực theo dữ kiện; dự kiến chuyển chưa phải xác nhận dừng quyền |
   | Quyền Mai | Chỉ dự kiến, chưa được bắt đầu giao hoặc ghi kết quả |
   | Người giữ K-L2 | Hòa vẫn giữ và chịu trách nhiệm đến khi có bàn giao hợp lệ |
   | COD còn phải thu | 280.000 đồng của K-L2; không tạo khoản thực thu khi mới phân công |

   K-L1 và 120.000 đồng đã thu phải giữ nguyên. Tổng COD của đơn là 400.000 đồng nhưng không phải toàn bộ còn phải thu; kiểm soát theo kiện giúp chuyển K-L2 mà không làm lại phần đã hoàn tất.

2. **Bảng xử lý bốn bản tin:**

   | Bản tin | Cách lưu và tác động | Phản hồi vận hành |
   |---|---|---|
   | (a) E-M1 gửi lại | Nhận diện cùng sự kiện; giữ một kết quả thất bại LG-M1 | Trả kết quả đã ghi nhận; không tăng số lần giao |
   | (b) E-M2 đến muộn | Lưu lịch sử LG-M1 với thời điểm khai báo/tiếp nhận; không đưa LG-M1 hay K-M20 trở lại đang giao | Báo đã tiếp nhận vào lịch sử, không thay đổi công việc LG-M2 |
   | (c) E-M3 kiểm đếm | Lưu là quan sát tại bưu cục; không đổi quyền 8 hay người giữ hàng chỉ từ lượt quét | Xác nhận mục đích kiểm đếm; nếu quan sát mâu thuẫn vị trí bàn giao thì yêu cầu kiểm tra, không tự cấp quyền |
   | (d) E-M4 dùng quyền 7 | Lưu dấu yêu cầu bị từ chối; không tạo lần giao mới | Báo quyền cũ không còn hiệu lực, hướng dẫn đồng bộ trạng thái hoặc liên hệ điều phối |

   Kết quả được quyết định theo ngữ cảnh từng sự kiện, không theo vị trí trong hàng đợi nhận tin. Không có bằng chứng giao/thu tiền mới nên không được suy đoán một khoản thu hoặc một lần giao thành công khác.

3. **Đối chiếu COD:** Thực thu duy nhất là 430.000 đồng, thiếu 20.000 đồng so với mức phải thu, và tiền Bình còn phải nộp theo biên nhận hiện có là 430.000 đồng. Hai bản gửi lại không tạo thêm tiền hoặc nghĩa vụ nộp. Khoản thiếu 20.000 đồng là ngoại lệ cần phân định trách nhiệm, chưa được mặc định cộng thành tiền Bình đã thu.

   - Cho trước R-C31 đã ghi nhận, khi nhận hai bản gửi lại đúng nội dung, thì chỉ có một dòng thu 430.000 đồng và một nghĩa vụ nộp tương ứng.
   - Cho trước đã có bằng chứng trao hàng nhưng thiếu 20.000 đồng, khi đối chiếu COD, thì giữ sự thật đã trao hàng, ghi ngoại lệ thiếu tiền, người xử lý và căn cứ quyết định; không báo hoàn tất tài chính khi chưa có kết luận.
   - Cho trước kiện đã trao khách, khi đề nghị giao nguyên kiện lại cho An, thì không tạo quyền giao/lần giao mới hoặc nghĩa vụ thu lại 450.000 đồng. Nếu được phê duyệt thu bổ sung, đó là nhiệm vụ xử lý chênh lệch riêng và chỉ theo phần được xác minh, không giả làm giao lại kiện.

4. **Quyết định:** Minh chưa được tiếp tục giao. Bản dự kiến và một lượt quét không thay thế bằng chứng nhận kiện hoặc điều kiện dừng thực hiện của Lan; phải làm rõ cả khả năng giao ngoại tuyến.

   - Không chọn nhân viên theo bản tin đến sau. Thứ tự tiếp nhận không chứng minh ai giữ hàng hoặc có quyền; bản tin thất bại phải gắn với lần giao cũ.
   - Lan vẫn chịu trách nhiệm giữ và trả/bàn giao K-X, đồng bộ kết quả còn treo và giải trình tiền nếu có. Yêu cầu dừng quyền chưa tự chuyển trách nhiệm vật lý.
   - COD còn phải thu theo dữ kiện là 420.000 đồng của K-X. K-Y đã thu 180.000 đồng, không tạo lại nghĩa vụ này cho Minh. Tổng 600.000 đồng của đơn không phải toàn bộ còn phải thu.
   - Trước khi kích hoạt Minh, cần xác nhận hiện trạng K-X; rà soát kết quả và khoản thu ngoại tuyến; có căn cứ dừng quyền/thực hiện cũ; có bằng chứng nhận/trả hoặc bàn giao; xác nhận chỉ một phân công mới hiệu lực. Nếu có bằng chứng mâu thuẫn, giữ chờ đối soát, không ép trạng thái để giao hoặc thu lại.

   Các điều kiện này ngăn một quyền mới trên máy chủ trở thành lý do hợp thức hóa hai người cùng hành động ngoài thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quy tắc một quyền tiếp tục giao cần đặt theo kiện gốc thay vì chỉ theo đơn hàng hoặc vận đơn hiển thị?
2. Một lượt quét kiểm đếm hợp lệ có đủ chứng minh người quét đã nhận quyền giao và trách nhiệm giữ kiện không? Vì sao?
3. Điều gì xảy ra nếu máy chủ cho quyền cũ hết hạn rồi cấp quyền mới khi người cũ vẫn được phép giao ngoại tuyến?
4. Vì sao cần cả thời điểm khai báo xảy ra và thời điểm máy chủ tiếp nhận sự kiện, nhưng không dùng riêng đồng hồ nào để chọn sự thật?
5. Tại sao bằng chứng thu tiền từ một quyền đã thu hồi vẫn phải được giữ, dù yêu cầu cập nhật trạng thái bị từ chối?
6. Hai sự kiện nhận kiện có mã khác nhau có bảo đảm đó là hai nghiệp vụ hợp lệ khác nhau không? Cần kiểm tra thêm điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Kiện là đơn vị bàn giao thực tế.** Một đơn có nhiều kiện có thể được giao bởi các nhân viên khác nhau, nên khóa cả đơn sẽ cản trở phần việc hợp lệ. Ngược lại, nhãn/vận đơn hiển thị khác nhau mà cùng trỏ một kiện phải quy về cùng mã gốc để tránh chồng quyền.
2. **Không đủ.** Quét kiểm đếm chỉ chứng minh một quan sát trong phạm vi được ghi nhận, không thay cho xác nhận nhận bàn giao. Nhận quyền giao còn phải đạt điều kiện phân công duy nhất và căn cứ giữ hàng theo quy trình.
3. **Có thể có hai người cùng tin rằng được phép giao.** Hết hạn phía máy chủ không tự vô hiệu hóa khả năng hành động của thiết bị mất mạng. Cần chính sách dừng thực hiện và bằng chứng thu hồi/bàn giao kiện đủ tin cậy trước khi cấp quyền mới.
4. **Hai thời điểm giúp giải thích dữ liệu đến muộn và dựng lại lịch sử.** Thời điểm nhận không phản ánh thứ tự ngoài thực tế, còn đồng hồ thiết bị có thể sai. Phải đối chiếu thêm quyền, lần giao và bằng chứng thay vì chọn bản tin có giờ lớn nhất.
5. **Quyền cập nhật và sự thật tài chính khác nhau.** Tiền thực tế có thể đã được thu trước khi đồng bộ, nên xóa bằng chứng sẽ làm mất dấu nghĩa vụ nộp hoặc dẫn tới thu khách lần nữa. Bằng chứng được giữ để đối soát, không mặc nhiên được công nhận là kết quả hợp lệ.
6. **Không.** Hai mã khác nhau vẫn có thể là hai lần bấm/quét cho cùng một bước nhận kiện. Ngoài mã sự kiện, phải kiểm tra kiện gốc, mục đích quét, trạng thái quyền, lần giao và bằng chứng bàn giao để bảo đảm chỉ có một tác động nghiệp vụ hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mã kiện gốc và nhãn thay thế được quy về cùng một đơn vị kiểm soát, không nhầm với đơn hàng/vận đơn/lần giao.
- [ ] Thử hai yêu cầu cấp quyền có khoảng xử lý đồng thời và xác minh chỉ một nhiệm vụ có thể bắt đầu.
- [ ] Bản dự kiến không cho nhân viên mới bắt đầu giao hoặc xác nhận kết quả khi thiếu bàn giao.
- [ ] Dừng quyền cũ không xóa người giữ hàng; kiểm tra được chuỗi bằng chứng nhận/trả và xuất giao cho người mới.
- [ ] Mô phỏng thiết bị cũ ngoại tuyến; thời gian im lặng đơn thuần không tự giải phóng điều kiện cấp quyền mới.
- [ ] Thử gửi lại cùng mã sự kiện và quét khác mã cùng bước; cả hai không tăng lần giao, số kiện nhận hoặc khoản COD.
- [ ] Bản tin thất bại của lần cũ và bản tin bắt đầu đến muộn không lùi trạng thái hoặc đóng lần giao mới.
- [ ] Đơn giao một phần giữ nguyên kết quả kiện đã xong; COD chuyển người chỉ thuộc phần còn phải thu được phép giao lại.
- [ ] Bằng chứng giao/thu tiền muộn được lưu và đối soát; khoản thiếu hoặc khoản chưa nộp không bị xóa khi thu hồi quyền.
- [ ] Mỗi kết quả chấp nhận, từ chối hoặc điều chỉnh truy được người thao tác, quyền, lần giao, lý do và bằng chứng; quyền xem/sửa hàng và tiền được phân tách.

## Kết luận

Ngăn hai nhân viên cùng tiếp tục giao một kiện là kiểm soát sự liên tục của **quyền giao, quyền giữ hàng và trách nhiệm tiền**. Quyền giao phải duy nhất, chuyển người phải có điều kiện bàn giao, và dữ liệu đến muộn phải được xử lý trong đúng lần giao. Một thiết kế tốt vừa chặn được thao tác chồng chéo, vừa giữ đủ sự thật để giải quyết trường hợp hàng đã trao hoặc COD đã thu ngoài luồng dự kiến.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra cấu trúc sự kiện truy xuất và ngữ cảnh hàng hóa qua các điểm bàn giao; hỗ trợ thiết kế nhật ký quan sát và đối chiếu thời điểm sự kiện. EPCIS không tự đặt chính sách một người được quyền giao, nên quy tắc đó vẫn phải đặc tả riêng.
2. [GS1 — Core Business Vocabulary (CBV)](https://www.gs1.org/): Từ mục Standards, tra bộ EPCIS/CBV và từ vựng chuẩn cho bước nghiệp vụ, tình trạng trong sự kiện EPCIS; dùng để phân biệt quét quan sát, nhận và xuất hàng thay vì suy mọi lượt quét thành nhận quyền.
3. [IETF — RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra mục 9.2.2 về tính lũy đẳng khi trao đổi dữ liệu, phục vụ phân tích gửi lại do mất kết nối. Ngữ nghĩa HTTP không tự bảo đảm một tác động giao/COD duy nhất; vẫn cần quy tắc nghiệp vụ cho mã sự kiện, quyền và trạng thái hiện tại.
