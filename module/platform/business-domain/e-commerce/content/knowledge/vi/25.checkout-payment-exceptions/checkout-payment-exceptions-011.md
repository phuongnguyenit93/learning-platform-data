# Nghiệm thu quyền lợi của khách khi kết quả thanh toán đến muộn

> **Trọng tâm bài học:** Nghiệm thu đồng thời tiền, quyền hàng và quyền nhận lại tiền khi kết quả thanh toán được biết sau thao tác của khách hoặc sau một quyết định đơn. **Nguyên tắc cốt lõi:** Một khoản thu chỉ được ghi một lần, nhưng vẫn phải giải quyết đủ quyền khách theo phạm vi và bằng chứng hiện hành; tiền đến muộn không tự phục hồi sản phẩm đã thuộc người khác.

## Mục tiêu học tập

- Phân biệt mốc thu tại nguồn, mốc nhận bằng chứng và mốc chốt quyết định để xây đúng lịch kiểm thử.
- Tính D, C, F, Q và phần tiền bảo đảm sau hủy, trả một phần hoặc hai khoản thu thật.
- Thiết kế kết quả nghiệm thu cho hai lịch xác nhận thắng và hết hạn thắng trên sản phẩm cuối.
- Kiểm chứng gửi lại, gián đoạn và hoàn chưa rõ không tạo thêm đơn, tiền, giữ chỗ hoặc giao hàng.
- Lập phiếu phân biệt đạt hành vi chờ, không đạt và chưa đủ bằng chứng cho kết quả cuối.

## 1. Nghiệm thu một quyền lợi, không chỉ một nhãn thanh toán

Khách trả tiền cho chiếc ấm cuối cùng rồi thấy màn hình chờ. Đến hạn giữ hàng, cửa hàng đóng đơn và cấp chiếc ấm cho người mua khác. Một lúc sau, nguồn thanh toán mới báo khoản thu của khách đầu tiên đã thành công. Đổi đơn cũ thành “đã thanh toán” chưa giải quyết được tình huống: khách có được giao hàng không, được nhận lại bao nhiêu tiền, ưu đãi nào còn hiệu lực và ai đang chịu trách nhiệm với khoản tiền chưa trả lại?

Kết quả đến muộn có thể làm lộ một sự thật đã xảy ra trước đó. Nó không tự sinh thêm sản phẩm, không tự xóa quyết định hủy đã có hiệu lực và cũng không cho phép cửa hàng bỏ qua tiền khách đã bị thu. Nghiệm thu phải kiểm tra đồng thời ba kết quả: **tiền được ghi nhận đúng, quyền hàng được phân xử đúng và quyền nhận lại tiền được theo dõi đến kết quả có căn cứ**.

Một ca không đạt dù nhãn cuối đúng nếu có bất kỳ tác động sai nào ở giữa, chẳng hạn:

- Khách bị mời trả lại khi lần đầu vẫn chưa rõ, dẫn đến hai khoản thu thật.
- Cửa hàng hứa giao sản phẩm đã thuộc quyền giữ hợp lệ của khách khác.
- Đơn hủy được ghi nhận thu nhưng không có người hoặc hồ sơ xử lý tiền.
- Khoản hoàn mới gửi đã được thông báo là khách nhận tiền.
- Đơn đủ tiền bị treo mãi vì lần nhận thông báo đầu tiên gián đoạn.
- Trả một sản phẩm nhưng hoàn theo giá niêm yết thay vì giá thực trả đã phân bổ.

Bài học đứng ở góc nhìn BA xây dựng và nghiệm thu hành vi nghiệp vụ thương mại điện tử. Không yêu cầu lựa chọn giao thức, cơ chế khóa hay cấu trúc bảng. Tuy nhiên, “hệ thống sẽ xử lý sau” không phải kết quả nghiệm thu. Đội thực hiện phải chỉ ra được bằng chứng để chứng minh tiền, lượng và quyền cuối cùng đúng với chính sách đã được chọn.

## 2. Chốt chính sách và dữ kiện trước khi viết kết quả mong đợi

### 2.1. Không có một cách xử lý thu muộn đúng cho mọi cửa hàng

Có nhà bán bảo vệ hàng tới khi có kết luận tiền; có nhà bán đặt hạn tuyệt đối và hoàn tiền phát hiện sau khi quyền hàng đã kết thúc. Có phương thức xác nhận nhanh, có phương thức cần đối chiếu lâu hơn. Không lấy hành vi của một nguồn thanh toán làm chính sách bán hàng mặc định.

BA cần chốt bằng ngôn ngữ khách hiểu được, trước khi nghiệm thu:

| Quyết định | Cần xác định cụ thể | Hậu quả nếu bỏ trống |
|---|---|---|
| Mốc hoàn thành nghĩa vụ trả | Bấm nút, nguồn đã thu, cửa hàng có bằng chứng hay quyết định xác nhận đã chốt? | Khách và đội kiểm thử dùng hai cửa thời gian khác nhau |
| Nguồn thời gian | Mốc tuyệt đối, múi giờ và quy tắc tại đúng hạn | Hai tác vụ cùng cho rằng mình thắng |
| Quyền hàng trong lúc chưa rõ | Giữ tới đâu, có gia hạn được không, ai quyết định? | Hoặc giữ vô hạn, hoặc nhả hàng trái lời hứa |
| Tiền sau hủy | Ghi nhận, xác minh, quyền hoàn và trách nhiệm theo dõi | Có tiền thật nhưng đơn đóng làm hồ sơ biến mất |
| Hủy hoặc trả một phần | Giá từng đơn vị, ưu đãi, phí và nguồn hoàn | Hoàn vượt tiền đã trả hoặc tạo nợ giả |
| Khôi phục hoặc thay thế | Cần nguồn mới và xác nhận nào của khách? | Tự đổi hàng, đổi giá hoặc chiếm quyền người khác |
| Thông tin cho khách | Khi nào nói đang kiểm tra, đã thu, đang hoàn, hoàn xong? | Nhãn hiển thị đi trước bằng chứng |

Các lựa chọn phải phù hợp với cam kết của cửa hàng và ràng buộc áp dụng cho hoạt động thật. Trong bài, các chính sách là dữ kiện học tập, không phải khẳng định về quyền pháp lý mặc định. Nếu đặc tả chưa rõ cửa thời gian hoặc chính sách hoàn phí, kết luận đúng là **chưa đủ cơ sở chốt ca**, không phải tự chọn phương án có lợi cho hệ thống.

### 2.2. Bộ giỏ hàng và chính sách dùng xuyên suốt

Cửa hàng Mây ghi nhận đơn `MAY-911`, trả trước bằng VND. Đơn có giá và phân bổ ưu đãi được chấp nhận như sau:

| Thành phần | Số lượng | Giá đơn vị trước giảm | Tiền trước giảm | Giảm được phân bổ | Giá thực trả |
|---|---:|---:|---:|---:|---:|
| T: hộp trà | 2 | 280.000 | 560.000 | 56.000 | 504.000, tức 252.000/hộp |
| K: ấm pha | 1 | 420.000 | 420.000 | 42.000 | 378.000 |
| Phí giao | 1 | 28.000 | 28.000 | 0 | 28.000 |
| Tổng | Không áp dụng | Không áp dụng | 1.008.000 | 98.000 | **910.000** |

Giảm giá hàng là 10% của 980.000, tổng 98.000. Phí giao không hưởng giảm. Một hộp trà được hoàn theo giá ròng 252.000, không phải giá 280.000. Hai hộp trà là hai đơn vị có cùng giá; khi chỉ hủy một hộp phải phân biệt đơn vị bị hủy với đơn vị còn thực hiện. Ký hiệu T2, T1 và K1 trong các bảng là loại hàng kèm số lượng, không phải mã định danh đơn vị; T1 bị hủy và T1 còn giao là hai đơn vị khác nhau.

Chính sách giả định của bộ ca:

1. Đơn được ghi nhận lúc 10:00, giữ tạm đủ T2 và K1. Đơn chờ xác nhận thực hiện; ghi nhận yêu cầu không tự chứng minh đã thu tiền.
2. Hạn của lần giữ tạm là 10:15 theo nguồn có thẩm quyền. Ca này yêu cầu quyết định xác nhận thực hiện được chốt **trước 10:15** khi có đủ bằng chứng thu và quyền hàng. Từ đúng 10:15, nếu chưa có quyết định đó, tiến trình được chốt kết thúc chờ và nhả quyền theo chính sách đã công bố.
3. Không có gia hạn ngầm do khách tải lại trang, mở lần thử mới hoặc hồ sơ đang đối chiếu. Quyết định gia hạn khác, nếu được phép, phải có đủ căn cứ và quyền hàng tương ứng.
4. Một quyết định xác nhận hợp lệ chuyển quyền giữ sang thực hiện đơn. Tác vụ hết hạn dùng dữ kiện cũ không được nhả quyền đã chuyển.
5. Đơn đã kết thúc và nhả quyền không tự phục hồi do có tiền tới sau. Khách khác đang có quyền hợp lệ với ấm cuối không bị lấy lại hàng.
6. Hủy toàn bộ trước giao và không thực hiện đơn thì hoàn toàn bộ tiền đã thu, gồm phí giao. Nếu chỉ hủy hoặc trả một hộp trà trong khi vẫn giao phần còn lại, hoàn 252.000; không hoàn phí, không tính lại ngưỡng ưu đãi của phần khách giữ.
7. Gửi lại cùng yêu cầu mua hoặc cùng sự thật thu, hoàn không tạo thêm tác động. Hai khoản thu thật khác nhau vẫn phải được ghi đủ và xử lý phần thừa.
8. Thông tin khách theo bằng chứng: chưa rõ thì nói chưa rõ; mới mở hoàn thì nói đang xử lý; không hứa thời điểm tiền về nếu chưa có căn cứ.

Các lịch A, B, C và E là những diễn biến **thay thế nhau**; D là phần hậu mãi nối tiếp A được nói rõ tại mục 8.2. Không cộng kết quả của các lịch thay thế vào nhau.

## 3. Định nghĩa “đến muộn” bằng đối tượng và bằng chứng

### 3.1. Phân biệt ít nhất ba mốc thời gian

Một dòng “thanh toán thành công lúc 10:14” không cho biết cửa hàng đã biết gì khi quyết định nhả hàng lúc 10:15. Hồ sơ cần giữ riêng:

| Mốc | Câu hỏi trả lời | Không tự chứng minh |
|---|---|---|
| Thời điểm phát sinh tại nguồn | Nguồn ghi nhận giữ tiền, thu hoặc hoàn vào lúc nào? | Cửa hàng đã có đủ bằng chứng ở cùng thời điểm |
| Thời điểm cửa hàng nhận hoặc tra được bằng chứng | Khi nào dữ kiện tới kênh xử lý của cửa hàng? | Dữ kiện đã hợp lệ hoặc đã được áp dụng thành công |
| Thời điểm chốt quyết định nghiệp vụ | Khi nào xác nhận, hủy, chuyển quyền hoặc ghi nhận hoàn có hiệu lực? | Mọi tác động tiếp theo như kho bàn giao hoặc tiền đã về khách đã hoàn tất |

Trong chính sách của mục 2, tiền có mốc nguồn trước 10:15 nhưng chỉ được biết sau quyết định kết thúc không mặc nhiên tạo quyền thực hiện hồi tố. Nếu nhà bán chọn chính sách khác, ví dụ bảo đảm theo mốc thu tại nguồn, phải thiết kế cách bảo vệ quyền hàng trong khoảng chờ và nghiệm thu theo chính sách đó. Không vừa nhả hàng không điều kiện vừa hứa chắc chắn giữ hàng cho mọi khoản tiền có mốc trước hạn.

### 3.2. Đến muộn không đồng nghĩa với mới thu hoặc thu lần hai

- Thông báo đầu tiên về khoản `COL-1` có thể đến sau hủy: đó là sự thật tiền mới được cửa hàng biết.
- Thông báo thứ năm về `COL-1` tới sau trả hàng: đó có thể chỉ là bản nhắc lại khoản đã ghi.
- Kết quả tra cứu về `COL-1` tới sau thông báo: hai kênh cùng chứng minh một khoản, không phải hai lần khách trả.
- Khoản `COL-2` khác `COL-1`, cùng giá trị 910.000, có thể là khoản thu thật thứ hai. Không được bỏ chỉ vì cùng mã đơn và cùng số tiền.
- Bản tin cũ nói đang chờ tới sau kết quả đã thu không được làm khoản thu quay lại chưa rõ. Nhưng một nghiệp vụ đảo hoặc hoàn mới đã xác minh cần được ghi riêng theo ý nghĩa của nó.

Cần nhận diện đúng đơn, lần thử, khoản thu, nguồn và loại nghiệp vụ. Mã chuyển thông báo chỉ giải thích một lần giao tin; nó không thay thế danh tính khoản thu. Ngược lại, mã đơn không thay thế mọi danh tính tiền vì một đơn có thể có nhiều khoản thật.

### 3.3. Bộ bằng chứng tối thiểu của một ca thu muộn

Hồ sơ ca phải liên kết được: phiên giá của đơn, quyền giữ từng dòng và lượng, lần thử trả tiền, khoản thu gốc, bằng chứng nguồn, quyết định tại hạn, các yêu cầu hủy hoặc trả, từng nghĩa vụ hoàn và kết quả thực hiện. Chỉ lưu thông tin cần để chứng minh, không đưa dữ liệu thẻ hoặc thông tin xác thực nhạy cảm vào phiếu nghiệm thu.

Một ảnh khách gửi là đầu mối để xác minh. Một trang quay về thành công là kênh hiển thị. Một phản hồi đã nhận thông báo là kết quả giao tin. Không dữ kiện nào trong ba loại đó tự thay thế toàn bộ hợp đồng ghi nhận khoản thu.

## 4. Ma trận quyền lợi phải được bảo toàn

Nên bắt đầu từ điều khách được quyền trông đợi trong từng tình trạng, rồi mới đối chiếu các trạng thái hệ thống.

| Tình trạng đã xác minh | Quyền lợi hoặc cách xử lý bắt buộc theo ca | Điều không được làm |
|---|---|---|
| Chưa đủ bằng chứng có thu, đơn còn hạn | Có hồ sơ theo dõi cùng lần trả, thông tin chưa rõ và quyền hàng theo hạn đã công bố | Báo thất bại chỉ vì mất phản hồi, hoặc mời trả mới vô điều kiện |
| Thu đúng đủ, quyết định xác nhận thắng khi quyền còn hiệu lực | Tiếp tục đúng lượng đã cam kết; không đòi trả lại | Nhả sản phẩm cuối từ tác vụ hết hạn cũ |
| Thu được biết sau khi đơn đã kết thúc hợp lệ | Tiền được ghi đầy đủ và có hồ sơ giải quyết quyền hoàn | Bỏ khoản thu hoặc tự chiếm lại hàng người khác |
| Hủy một phần được chấp nhận trước khi biết khoản thu theo tổng cũ | Tính phần giữ lại và phần phải trả đúng giá từng đơn vị | Thu thêm phần đã đủ hoặc giao đơn vị đã hủy |
| Khoản thu đã ghi, tác động xác nhận còn thiếu do gián đoạn | Tiếp tục phần việc hợp lệ còn thiếu trên hiện trạng | Gặp bản tin lặp thì bỏ hết, hoặc chạy lại toàn bộ để nhân quyền |
| Hoàn còn chưa rõ | Quyền nhận tiền vẫn được giữ và tra cứu cùng hồ sơ | Báo đã nhận tiền hoặc tạo hoàn độc lập chỉ vì chờ lâu |
| Hai khoản thật cho một nghĩa vụ | Ghi đủ tổng thu, xác định phần thừa và hoàn đúng nguồn | Tạo hai đơn hoặc chỉ ghi một khoản rồi coi như xong |
| Khách muốn mua lại sau khi đơn cũ đóng | Được xem lựa chọn mới và xác nhận điều kiện mới nếu có | Tự đổi sản phẩm, giá, thời hạn hoặc chuyển tiền phải hoàn sang đơn khác |
| Đơn thu hộ và khoản trả online đến muộn | Đối chiếu cả tiền online và lệnh thu hộ; không để khách trả hai lần | Chỉ đổi nhãn trên website trong khi đối tác vẫn thu theo lệnh cũ |

Bảo vệ khách đầu tiên không đồng nghĩa tước quyền người mua sau. Nghiệm thu phải xem cả quyền của khách đang giữ sản phẩm cuối, không chỉ nhìn đơn có kết quả tiền đến muộn.

## 5. Tách trạng thái tiền, đơn, quyền hàng và hoàn tiền

### 5.1. Bốn chiều không thể thay bằng một cờ “thành công”

| Chiều | Ví dụ thông tin cần nhìn | Mục đích kiểm tra |
|---|---|---|
| Lần thử và khoản tiền | Chưa rõ, giữ hạn mức, đã thu, khoản mới hoặc đã ghi | Không nhầm khả năng thu với tiền đã thu |
| Quyết định đơn | Chờ xác nhận, đã xác nhận, kết thúc trước thực hiện, hủy một phần | Không dùng tiền để tự ghi đè quyết định mua |
| Quyền và thực tế hàng | Giữ tạm, chuyển quyền, nhả, bị chặn dừng, đã bàn giao | Không vừa xuất vừa nhả cùng đơn vị hoặc bán chiếc cuối hai lần |
| Quyền hoàn và thực hiện hoàn | Được duyệt, đang thực hiện, chưa rõ, thất bại, thành công | Không xóa nghĩa vụ do lần hoàn lỗi hoặc báo xong quá sớm |

Ví dụ hợp lệ: đơn đã hủy toàn bộ, có một khoản thu 910.000 được biết muộn, chưa giao hàng, nghĩa vụ hoàn 910.000 đang xử lý. Không cần “mở lại đơn bán” để tiếp tục xử lý tài chính. Cũng không cần đổi khoản thu thành thất bại cho khớp trạng thái hủy.

### 5.2. Phạm vi từng dòng và số lượng

Một hộp trà bị hủy không làm ấm còn lại tự mất quyền giao; đủ tiền cho cả đơn cũng không làm hộp đã hủy được giao trở lại. Mỗi kết luận phải chỉ ra:

- Dòng nào, số lượng nào được tác động.
- Quyết định nào đã chấp nhận thay đổi và ở thời điểm nào.
- Quyền giữ hoặc quyền thực hiện nào còn hiệu lực.
- Khoản tiền nào đáp ứng phần đó hoặc phải trả lại vì phần đó.
- Tác động nào đã hoàn tất và không được thực hiện lại.

Nếu kho đang kiểm tra khả năng dừng một đơn vị, không được báo đã hủy hoặc đã hoàn ngay khi khách gửi yêu cầu. Cần phân biệt yêu cầu đang chờ với quyết định hủy đã có hiệu lực, rồi kiểm lại phạm vi tại điểm bàn giao.

### 5.3. Đóng công việc nào thì cần chứng minh công việc đó

Nhận đủ tiền không chứng minh giao xong; gửi yêu cầu nhả không chứng minh nguồn đã khả dụng; phê duyệt hoàn không chứng minh tiền đã trả lại. Phiếu nghiệm thu nên ghi kết quả riêng cho từng công việc. Một ca có thể đạt phần chống thu lại trong lúc chưa rõ nhưng chưa đủ bằng chứng kết luận hoàn đã hoàn tất.

### 5.4. Sơ đồ các cửa phải quan sát trong bộ nghiệm thu

```mermaid
flowchart TD
    A["Có kết quả tiền đến muộn hoặc yêu cầu kiểm tra lại"] --> B{"Đủ bằng chứng nguồn, danh tính và liên kết?"}
    B -->|Chưa| C["Giữ trạng thái chưa rõ; tra cùng hồ sơ và theo dõi hạn riêng"]
    C -->|Có bằng chứng mới| B
    B -->|Đủ| D{"Khoản thu thật đã được ghi?"}
    D -->|Chưa| E["Ghi một khoản thu; giữ liên kết với nghĩa vụ"]
    D -->|Rồi| F["Đối chiếu kết quả cũ; không cộng tiền lần nữa"]
    E --> G["Đọc quyết định đơn và quyền hàng hiện hành"]
    F --> G
    G --> H{"Quyết định kết thúc hợp lệ đã thắng?"}
    H -->|Có| I["Không phục hồi hàng; tính tiền phải trả theo phạm vi đã dừng"]
    H -->|Chưa| J{"Đã có quyết định tiếp tục hợp lệ hoặc còn đủ cửa để chốt?"}
    J -->|Chưa| K["Chặn tác động chưa được phép; chờ hoặc phân xử đúng chính sách"]
    J -->|Đủ| L["Chốt hoặc tiếp tục cùng quyết định; kiểm quyền hiện hành trước giao"]
    I --> M["Đối chiếu từng nghĩa vụ hoàn, nguồn và lần thực hiện còn mở"]
    L --> M
    M --> N{"Có kết quả hoàn thành công mới đủ căn cứ?"}
    N -->|Chưa| O["Nếu Q còn mở: giữ nghĩa vụ; tra lần cũ hoặc xử lý phần chưa dành được phép"]
    N -->|Rồi| P["Chuyển cùng giá trị từ Q sang F đúng một lần"]
    O --> Q["Ghi phiếu kết quả theo phạm vi và thông tin khách thực thấy"]
    P --> Q
    K --> Q
```

Sơ đồ mô tả cửa nghiệp vụ để kiểm thử, không phải thứ tự kỹ thuật có thể bỏ qua cạnh tranh. Đi qua nhánh L vẫn phải kiểm riêng quyền tại bàn giao; ghi tiền không cho phép vượt lệnh hủy mới. Khi C hoặc K kéo dài tới hạn, quyết định về hàng theo chính sách đã công bố, còn trách nhiệm tra soát tiền vẫn tiếp tục. Nhánh I không ép mọi đơn hủy một phần về D=0; phải tính đúng phần hàng và phí còn được giữ. Ở J, đơn đã được xác nhận hợp lệ không bị xét lại bằng hạn giữ tạm cũ. Khi không có nghĩa vụ hoàn còn mở, O không yêu cầu tạo một hồ sơ mới; nếu còn Q, mọi lần thực hiện phải qua kiểm tra nguồn và phần đang có khả năng tác động.

## 6. Đối chiếu quyền tiền sau thu muộn

### 6.1. Các đại lượng dùng trong bộ ca

Trong các ví dụ đã xác minh đúng nguồn, đúng đơn và không có đảo thu, phí nguồn hoặc tiền chưa quy thuộc:

- `D`: giá trị phần đơn cửa hàng được giữ lại theo quyết định hiện hành. Nó bao gồm phần đã thực hiện và phần còn được thực hiện, không phải số dư khách đang nợ. Giao xong không tự làm D về 0.
- `C`: tổng khoản thu thật đã xác minh của đơn, cộng theo giao dịch thực, không theo số thông báo.
- `F`: tổng hoàn đã có bằng chứng thành công.
- `Q`: tổng nghĩa vụ phải trả khách còn chưa hoàn xong, gồm cả chưa gửi, đang xử lý, thất bại hoặc chưa rõ. Một nghĩa vụ chỉ nằm trong Q một lần dù có nhiều lần thực hiện liên kết.
- `A = C − F − Q`: phần tiền còn được xét bảo đảm cho giá trị đơn trong phạm vi mô hình này.

Ở kết quả đã đối chiếu đầy đủ, không có khoản khác chưa giải thích, `C = F + Q + D` và A bằng D. Trong lúc mới thu một phần, A có thể nhỏ hơn D; đó không phải lý do sửa C. Nếu phát hiện hai nguồn trái nhau hoặc tiền chưa ghép được đơn, phải giữ ngoại lệ, không ép mô hình bằng một con số suy đoán.

Q không phải toàn bộ số hủy theo giá niêm yết. Nếu hủy một hộp trà trước khi có bất kỳ chứng cứ thu nào, D giảm 252.000 nhưng chưa tự tạo khoản hoàn tiền thật 252.000. Khi biết nguồn đã thu 910.000 theo tổng cũ, quyền hoàn 252.000 mới được xác định trên tiền thật và điều chỉnh đã chấp nhận.

### 6.2. Bốn ảnh chụp tiền dễ bị nhầm

| Ảnh chụp độc lập | D | C | F | Q | A | Kết luận |
|---|---:|---:|---:|---:|---:|---|
| Đơn còn toàn bộ, đã thu đủ | 910.000 | 910.000 | 0 | 0 | 910.000 | Đạt cửa tiền, còn phải kiểm quyền hàng |
| Đã hủy một hộp trà, hoàn chưa xong | 658.000 | 910.000 | 0 | 252.000 | 658.000 | 252.000 không được dùng làm tiền của phần giữ lại |
| Cùng hủy một hộp, hoàn đã xong | 658.000 | 910.000 | 252.000 | 0 | 658.000 | Quyền hoàn chuyển từ Q sang F, A không tăng giả |
| Đơn hủy toàn bộ, thu được biết muộn | 0 | 910.000 | 0 | 910.000 | 0 | Không còn giá trị đơn được giữ, phải giải quyết hoàn toàn bộ |

Khi hoàn 252.000 thành công, giảm Q và tăng F đồng thời cho cùng hồ sơ. Nếu chỉ giảm Q, A tăng sai lên 910.000; nếu giữ cả F và Q cho cùng số tiền, A giảm sai xuống 406.000. Cả hai lỗi đều có thể làm quyền giao hoặc báo cáo quyền lợi khách sai.

### 6.3. Hạn mức hoàn phải kiểm theo từng nguồn

Tổng tiền đủ chưa chứng minh lệnh hoàn đúng nguồn. Với hai khoản thu mỗi khoản 910.000, một khoản được dùng đáp ứng đơn và khoản kia phải hoàn thừa. Nếu khách hủy thêm một hộp trà, có hai nguyên nhân:

- Hoàn thừa 910.000 từ nguồn thu được chọn là thừa.
- Hoàn hủy 252.000 từ khoản đã đáp ứng đơn.

Tổng quyền hoàn là 1.162.000 nhưng không được gửi toàn bộ vào một khoản gốc chỉ 910.000. Hồ sơ cần liên kết từng nghĩa vụ, nguồn, phần đã hoàn và phần đang thực hiện; không tạo lần hoàn độc lập có thể làm vượt quyền chỉ vì phản hồi cũ bị mất.

Phí nguồn hoặc tiền quyết toán ròng thấp hơn không tự làm khách thiếu tiền. Nếu hoạt động thật có các yếu tố đó, cần sổ đối chiếu riêng; không cộng chi phí nhà bán vào D sau khi khách đã chấp nhận giá, cũng không gọi phần đối tác chưa chuyển là khoản khách chưa trả.

## 7. Ví dụ hoàn chỉnh: nghiệm thu thu muộn và quyền sản phẩm cuối

### 7.1. Nhánh A — xác nhận hợp lệ thắng trước hết hạn

Nguồn hàng ban đầu có đúng một ấm K đủ bán, đã giữ cho MAY-911. Cả hai hộp trà cũng được giữ đủ. Khách chưa hủy phần nào; không có khoản thu khác.

| Mốc | Bằng chứng hoặc sự kiện | Kết quả tiền | Kết quả hàng và thông tin |
|---|---|---|---|
| 10:00 | Ghi nhận đơn và giữ T2, K1 | C=0, D=910.000 | Chờ xác nhận thực hiện; có hạn 10:15 |
| 10:12 | Khách thao tác trả tiền, đóng tab; trang không có kết quả | Chưa cộng C từ hành vi khách | Không mời trả mới tự động; tiếp tục theo dõi lần TRY-1 |
| 10:14 | Cửa hàng có bằng chứng hợp lệ COL-1 thu 910.000 | C=910.000, Q=F=0 | Đánh giá quyền hiện hành, chưa suy từ trang quay về |
| 10:14:30 | Chốt xác nhận khi đủ tiền và giữ còn hiệu lực | A=D=910.000 | Chuyển quyền sang thực hiện đơn đúng một lần |
| 10:15 | Tác vụ hết hạn dùng trạng thái cũ chạy | Không đổi tiền | Không nhả T2/K1 đã chuyển; người mua khác không được giữ ấm ấy |
| Sau đó | Kênh khác nhắc lại COL-1 thành công | C vẫn 910.000 | Không thêm giữ, không thêm yêu cầu giao hoặc thông báo vừa thu lần nữa |
| Bàn giao | Kho kiểm tra quyền hiện hành và giao T2, K1 | D vẫn 910.000 | Tiêu thụ đúng lượng được giao một lần |

**Kết quả cần chứng minh:** khách vẫn nhận đúng phần đơn hợp lệ dù không xem trang cảm ơn. Tác vụ cũ không tước quyền hàng đã được bảo vệ. Một khoản thu xuất hiện qua hai kênh vẫn chỉ đóng góp 910.000. Ca không đạt nếu tiền đúng nhưng hai yêu cầu giao hoặc hai lượt dùng mã được phát sinh.

### 7.2. Nhánh B — hết hạn thắng, tiền được biết sau khi nhả hàng

Nhánh này thay thế toàn bộ nhánh A, không nối tiếp việc đã giao ở A. Trước 10:15, cửa hàng chưa đủ bằng chứng thu và chưa chốt xác nhận thực hiện. Không có gia hạn.

| Mốc | Sự thật hoặc quyết định | D | C | F | Q | Quyền hàng và quyền khách |
|---|---|---:|---:|---:|---:|---|
| 10:00 | Ghi nhận đơn, giữ T2/K1 | 910.000 | 0 | 0 | 0 | Quyền tạm trong hạn |
| 10:14 | Nguồn thực tế thu COL-1 nhưng cửa hàng chưa biết đủ | 910.000 | 0 trong sổ đã xác minh | 0 | 0 | Giữ trạng thái chưa rõ; không khẳng định nguồn không thu |
| 10:15 | Chốt kết thúc chờ hợp lệ theo chính sách | 0 | 0 | 0 | 0 | Nhả đúng quyền tạm, phí giao không còn nghĩa vụ bán |
| 10:16 | Khách khác được cấp K1 từ nguồn đã nhả | 0 | 0 | 0 | 0 | Ấm cuối thuộc quyền mới hợp lệ |
| 10:17 | Đủ bằng chứng COL-1 đã thu 910.000 | 0 | 910.000 | 0 | 910.000 | Ghi tiền, mở hồ sơ hoàn; không phục hồi T2/K1 |
| Sau đó | Gửi R-LATE cho đúng quyền hoàn toàn bộ | 0 | 910.000 | 0 | 910.000 | Báo đang xử lý hoàn, chưa báo tiền về |
| Lần nhận sau | Thông báo COL-1 lại đến, R-LATE chưa rõ | 0 | 910.000 | 0 | 910.000 | Tra cứu hồ sơ cũ, không tạo hoàn độc lập hoặc giành K1 |
| Có kết quả cuối | R-LATE được xác minh thành công 910.000 | 0 | 910.000 | 910.000 | 0 | Thu ròng 0, quyền hoàn đã giải quyết theo bằng chứng |

Cột C trước 10:17 mô tả sổ đã xác minh của cửa hàng, không phủ nhận tiền thực tế đã bị thu tại nguồn. Hai góc nhìn phải được giải thích trong phiếu ca để người kiểm thử không sửa dữ liệu nguồn chỉ cho khớp trạng thái đơn.

Một phiếu kết quả cuối của nhánh B có thể ghi:

```text
Đơn: MAY-911; nhánh: hết hạn trước khi có xác nhận thực hiện.
Khoản thu: COL-1, 910.000 VND, ghi đúng một lần sau xác minh.
Quyền bán của đơn cũ: đã kết thúc; không phát lệnh bàn giao.
Nguồn hàng: T2/K1 của quyền tạm đã nhả một lần.
Quyền khách khác với K1: không bị thay đổi bởi COL-1.
Quyền hoàn: 910.000 gồm cả phí 28.000, gắn R-LATE.
Kết quả hoàn: chỉ F=910.000 khi có bằng chứng hoàn thành.
Kết quả tiền: C=910.000; F=910.000; Q=0; D=0.
Thông tin khách: hồ sơ cũ vẫn tra cứu được, không cần mua lại để đòi tiền.
```

### 7.3. Vì sao phải nghiệm thu cả hai lịch?

Hai lịch có cùng một khoản thu 910.000, cùng một giỏ và có thể cùng mốc thu tại nguồn. Khác biệt nằm ở quyền còn hiệu lực và quyết định đã chốt. Một phép thử chỉ thay nhãn cuối không phát hiện được lỗi vừa nhả vừa giao cùng sản phẩm.

Người kiểm thử cần chủ động làm tác vụ hết hạn chạy lại, để thông báo qua kênh khác tới trễ và thử người mua thứ hai giữ K1. Nếu chỉ kiểm tra đơn đầu, có thể bỏ sót việc quyền của người mua thứ hai bị xóa sau đó.

Bốn quyết định thiết kế giải thích bộ kết quả mẫu:

1. **Chọn cửa xác nhận trước hạn, không lùi ngày theo mốc thu:** nhánh B vẫn ghi COL-1 lúc đủ căn cứ nhưng không dựng lại một xác nhận trước 10:15. Nhờ vậy phiếu tiền giải thích được khoản đã thu mà không tước K1 của khách sau.
2. **Giữ quyết định đơn và quyền hàng tách sổ tiền:** nhánh A chuyển quyền rồi tác vụ cũ không nhả; nhánh B đã nhả thì khoản thu không cấp lại hàng. Hai kết quả khác nhau từ cùng 910.000 là do lịch quyền, không do sửa tổng tiền cho khớp nhãn.
3. **Giữ nghĩa vụ và tiến độ hoàn riêng:** R-LATE mới gửi không tăng F; khi thành công mới chuyển đúng 910.000 từ Q sang F. Tin thu hoặc hoàn đến lại không được tạo quyền nhận tiền thứ hai.
4. **Nghiệm thu cả người mua sau và các tác động gửi ra:** phiếu nhánh B phải chứng minh không có lệnh giao mới và quyền K1 mới còn nguyên, không chỉ đơn cũ mang nhãn hủy. Điều này bắt được lỗi tiền cuối đúng nhưng nguồn đã từng bị nhân đôi hoặc bị lấy lại.

Sản phẩm mẫu đầu-cuối là lịch B, phiếu kết quả cuối cùng và các tham chiếu thu–nhả–hoàn tương ứng. Lịch A là đối chứng biên thay thế: xác nhận đã thắng hợp lệ thì chính tác vụ hết hạn phải bị vô hiệu với quyền đã chuyển. Không ghép việc đã giao của A vào kết quả hoàn toàn bộ của B.

## 8. Hủy một phần, trả một phần và thu thật hai lần

### 8.1. Nhánh C — hủy một hộp trước khi biết khoản thu theo tổng cũ

Đây là nhánh độc lập. Đơn MAY-911 còn hiệu lực, chưa được kho nhận; giữ T2/K1 còn đủ. Khách được chấp nhận hủy đúng một hộp trà trong khi TRY-1 chưa rõ. D giảm từ 910.000 xuống 658.000. Quyền tạm của một hộp bị hủy được nhả đúng một lần; hộp còn lại và ấm vẫn có quyền hợp lệ.

Sau đó, trước hạn, nguồn xác minh COL-1 đã thu tổng cũ 910.000. Trong nhánh này, quyết định xác nhận phần còn lại cũng được chốt hợp lệ trước hạn. Kết quả mong đợi:

| Bước | D | C | F | Q | A | Tác động được phép |
|---|---:|---:|---:|---:|---:|---|
| Hủy T1, chưa có bằng chứng thu | 658.000 | 0 | 0 | 0 | 0 | Giữ kết quả hủy; chưa tạo hoàn tiền đã thu |
| Biết COL-1 thu theo tổng cũ | 658.000 | 910.000 | 0 | 252.000 | 658.000 | Ghi khoản thu và quyền hoàn 252.000 |
| Hoàn đang xử lý | 658.000 | 910.000 | 0 | 252.000 | 658.000 | Có thể xét giao T1/K1 nếu mọi quyền của phần ấy hợp lệ |
| Hoàn thành công | 658.000 | 910.000 | 252.000 | 0 | 658.000 | Không tạo quyền giao mới; giữ cùng kết quả hủy |

Phần được giữ lại là trà 252.000 + ấm 378.000 + phí 28.000 = 658.000. Không lấy 910.000 đang nằm tại nguồn để cho giao lại hộp đã hủy. Cũng không chặn vĩnh viễn phần còn hợp lệ chỉ vì hoàn của hộp hủy chưa hoàn tất, nếu chính sách cho giao phần còn lại và đã giữ riêng đủ quyền tiền.

Nếu quyết định kết thúc toàn đơn thắng trước khi có bằng chứng thu, phải dùng nhánh B: D=0, quyền hoàn 910.000. Không giữ đồng thời quyền hoàn 252.000 do hủy một hộp và thêm 910.000 do hủy toàn bộ cho cùng một khoản thu.

### 8.2. Nhánh D — trả một hộp sau khi đã giao hợp lệ

Giả sử nhánh A đã giao đủ và sau đó chấp nhận trả một hộp trà. Đây là hậu mãi của đơn đã thực hiện, không phải kết quả của việc hết hạn. D được điều chỉnh còn 658.000, Q=252.000 cho hồ sơ trả được duyệt. Khi hoàn xong: C=910.000, F=252.000, Q=0, thu ròng 658.000.

Kết quả thu cũ đến lại sau hoàn không được:

- Đưa số tiền hoàn thành công về 0.
- Yêu cầu khách trả thêm 252.000 vì thu ròng thấp hơn tổng ban đầu.
- Tạo lại quyền giao hộp đã trả hoặc coi hàng trả tự đủ điều kiện bán.
- Khôi phục ưu đãi đã sử dụng nếu chính sách không cho.

Tiền hoàn và chất lượng hàng trả là hai kết quả riêng. Hàng nhận lại có thể cần cách ly hoặc kiểm tra; F tăng không tự làm tồn khả dụng tăng.

### 8.3. Nhánh E — khách trả lại và cả hai lần đều thu thật

Đơn vẫn có đúng một nghĩa vụ ban đầu 910.000. TRY-1 còn chưa rõ nhưng theo một ngoại lệ được phê duyệt, khách mở TRY-2 và cả COL-1, COL-2 đều thu thật 910.000. Ca này phải nói rõ đã cho phép ngoại lệ; không ngầm coi việc mở lần hai luôn an toàn.

Chính sách phân bổ của ca dùng COL-2 đáp ứng đơn; COL-1 phải hoàn thừa 910.000. Nếu sau đó hủy một hộp trà hợp lệ:

| Nguồn | Thu thật | Giá trị được giữ cuối | Hoàn thừa | Hoàn do hủy |
|---|---:|---:|---:|---:|
| COL-1 | 910.000 | 0 | 910.000 | 0 |
| COL-2 | 910.000 | 658.000 | 0 | 252.000 |
| Tổng | **1.820.000** | **658.000** | **910.000** | **252.000** |

Nếu hoàn thừa còn chờ nhưng hoàn do hủy đã thành công, C=1.820.000; F=252.000; Q=910.000; D=A=658.000. Không báo “đã hoàn đủ” chỉ vì một hồ sơ kết thúc. Không tạo đơn thứ hai hoặc giữ thêm K1; việc nhận thêm tiền không phải ý định mua thêm hàng.

## 9. Nghiệm thu gửi lại, cạnh tranh và khôi phục sau gián đoạn

### 9.1. Gửi lại phải kiểm tác động, không chỉ kiểm mã phản hồi

Với cùng yêu cầu và nội dung, người dùng cần nhận lại hồ sơ hoặc kết quả hiện hữu. Với cùng mã nhưng số tiền, dòng hàng hay phương thức khác, cần trả xung đột theo hợp đồng, không âm thầm thay yêu cầu gốc. Với mã mới, vẫn phải kiểm quyền mở tác động mới; mã mới không xóa khoản cũ đang chưa rõ.

Bản nhận lại của COL-1 có thể làm lịch sử nhận tin tăng nhưng C không tăng. Nếu lần đầu đã ghi tiền mà chưa hoàn tất xác nhận, hệ thống cần tiếp tục phần việc hợp lệ còn thiếu. “Gặp trùng thì bỏ ngay” có thể bảo vệ tổng tiền mà vẫn bỏ rơi quyền thực hiện của khách.

### 9.2. Các điểm gián đoạn nên chủ động đưa vào bộ ca

| Điểm dừng giả định | Khi tiếp tục cần quan sát | Không được chấp nhận |
|---|---|---|
| Đã có bằng chứng, chưa ghi khoản thu | C cuối cùng có đúng khoản sau xác minh | Mất luôn tiền vì tin được ghi đã nhận |
| Đã ghi COL-1, chưa chốt quyền thực hiện | Đánh giá quyền hiện hành và hoàn tất đúng phần còn thiếu | C tăng lần hai hoặc phục hồi hàng đã mất quyền |
| Đã xác nhận đơn, chưa cập nhật trang khách | Trang đọc kết quả hiện có | Tạo đơn khác khi khách tải lại |
| Đã gửi yêu cầu hoàn, chưa có phản hồi | Tra cứu cùng hồ sơ, giữ Q và hạn mức | Tạo hoàn độc lập để “thử lại cho nhanh” |
| Đã hoàn xong tại nguồn, chưa áp dụng đủ tại cửa hàng | Đối chiếu để chuyển đúng Q sang F một lần | Vừa giữ Q cũ vừa phát lệnh hoàn mới |
| Đã bàn giao nhưng báo cáo cập nhật chậm | Giữ bằng chứng giao, không dùng trạng thái chậm để giao thêm | Kho nhận thêm một yêu cầu cho cùng lượng |

Đặc tả không cần ấn định công nghệ để chứng minh các kết quả này. Nhưng nếu đội thực hiện chỉ có thể cam kết “thường không xảy ra”, ca cạnh tranh chưa đạt.

### 9.3. Phải có một kết luận hiệu lực cho cùng phạm vi

Nghiệm thu ít nhất các cặp: xác nhận–hết hạn, hủy–giao, hai lần ghi cùng khoản thu, hai yêu cầu hoàn cùng nghĩa vụ, và khoản thu cũ–mở lần trả mới. Kết quả không nhất thiết luôn ưu tiên bên nào; nó phải nhất quán với chính sách và chỉ có một hiệu lực đối với cùng quyền.

Trong nhánh A, xác nhận thắng thì tác vụ nhả cũ không nhả tiếp. Trong nhánh B, hết hạn thắng thì tiền tới sau không lấy lại K1. Với hủy một hộp và bàn giao hộp ấy, không thể vừa xác nhận hủy thành công vừa ghi đã giao hợp lệ cho cùng đơn vị mà không có một nghiệp vụ ngoại lệ giải thích.

## 10. Thiết kế phiếu kiểm thử có thể kết luận được

### 10.1. Mỗi ca có một bộ dữ kiện và một nguồn kết quả mong đợi

Một phiếu nên có: nhánh đang kiểm, phiên giá, lượng nguồn ban đầu, quyền giữ, chính sách hạn, trạng thái đã chốt trước sự kiện, danh tính từng khoản tiền, thứ tự cửa hàng quan sát, hành động thử và kết quả ở từng chiều. Không thay một dữ kiện giữa ca mà vẫn giữ kết quả mong đợi cũ.

Ví dụ, muốn kiểm tiền đến sau khi sản phẩm cuối đã cấp cho khách khác thì phải chứng minh quyền mới đã có hiệu lực, không chỉ mở trang sản phẩm của khách thứ hai. Muốn kiểm hai khoản thu thật thì phải có hai danh tính khoản thu được xác minh, không nhân đôi thông báo về cùng một khoản.

### 10.2. So sánh ít nhất năm lớp kết quả

| Lớp quan sát | Câu hỏi cần trả lời | Ví dụ bằng chứng đủ dùng |
|---|---|---|
| Quyết định đơn | Đã chốt gì, phạm vi nào, theo phiên nào? | Tham chiếu quyết định và lý do, không chỉ ảnh nhãn cuối |
| Tiền | Bao nhiêu khoản thật, khoản hoàn nào đã xong? | Hồ sơ thu/hoàn có nguồn và quan hệ với nghĩa vụ |
| Hàng | Giữ, nhả, chuyển và giao bao nhiêu? | Lịch sử quyền theo dòng/lượng và chứng từ bàn giao |
| Tác động gửi ra | Có thêm lệnh thu, hoàn, giao hoặc dùng mã không? | Danh sách tác động của cùng phạm vi, kể cả tác động đang chờ |
| Khách và hỗ trợ | Thông điệp có khớp mức chắc chắn không? | Kết quả tra cứu và nội dung thông báo được tạo từ quyết định đã ghi |

Một ảnh trạng thái cuối có thể bổ sung nhưng không chứng minh được quá trình không thu/giao hai lần rồi tự sửa. Các đại lượng cuối cần đối chiếu với lịch sử tác động.

### 10.3. Đạt, không đạt và chưa đủ bằng chứng là ba kết luận khác nhau

- **Đạt:** đã quan sát đủ điều kiện và kết quả của mục tiêu ca; không có tác động ngoài phạm vi được phép.
- **Không đạt:** có bằng chứng kết quả trái chính sách, chẳng hạn C tăng hai lần từ COL-1 hoặc K1 của khách khác bị lấy lại.
- **Chưa đủ bằng chứng:** dữ liệu thử chưa tới đúng cửa, nguồn chưa có kết luận cần thiết hoặc thiếu khả năng quan sát. Không đổi thành đạt chỉ vì không thấy lỗi trên màn hình.

Có thể nghiệm thu đạt hành vi chờ khi kết quả vẫn chưa rõ, nếu mục tiêu chính là không thu lại, không giao sai, theo dõi đúng hồ sơ và thông tin đúng. Không từ đó kết luận khoản thu hoặc hoàn cuối cùng đã thành công.

## 11. Bộ tiêu chí nghiệm thu quyền lợi của khách

Các tiêu chí dưới đây dùng chính sách và số liệu ở mục 2. Mỗi nhóm cần kiểm cả trạng thái, tác động và bằng chứng, không chỉ mã phản hồi.

| Mã | Cho trước và sự kiện | Kết quả phải kiểm chứng |
|---|---|---|
| QL-01 | TRY-1 chưa rõ; khách đóng tab hoặc trang quay về lỗi | Không tự ghi thất bại, không tự tạo lần thu mới; hồ sơ cùng đơn vẫn theo dõi được |
| QL-02 | Chỉ có giữ hạn mức 910.000; chưa có bằng chứng thu theo chính sách trả trước | C chưa tăng thành tiền đã thu; chưa cho bàn giao chỉ từ giữ hạn mức |
| QL-03 | COL-1 hợp lệ tới trước hạn; chốt xác nhận khi quyền còn đủ | C=910.000 một lần; chuyển quyền T2/K1, không giữ mới hoặc dùng mã lần hai |
| QL-04 | QL-03 đã chốt; tác vụ hết hạn bản cũ chạy | Không nhả quyền đã chuyển hoặc làm người mua khác có cùng K1 |
| QL-05 | Đơn kết thúc hợp lệ, nhả T2/K1; COL-1 mới được biết | D=0, C=910.000, Q=910.000; không phát quyền giao hoặc bỏ khoản thu |
| QL-06 | K1 đã thuộc quyền khách khác; COL-1 có mốc nguồn trước hạn nhưng tới sau kết thúc | Giữ quyền khách khác; xử lý tiền của MAY-911 theo nhánh B, không phục hồi hồi tố ngầm |
| QL-07 | COL-1 đã ghi; cùng tin hoặc tin khác mã về COL-1 tới lại | Không tăng C, số đơn, giữ chỗ, lượt mã, lượng giao hoặc nghĩa vụ hoàn |
| QL-08 | Một kênh đã ghi COL-1; kênh tra cứu đồng thời cũng phát hiện cùng khoản | Cuối cùng chỉ một khoản thu 910.000; hai bằng chứng có thể cùng gắn khoản đó |
| QL-09 | Đã ghi C nhưng xác nhận gián đoạn; sự kiện được tiếp tục | Không cộng lại C; hoàn tất phần việc còn hợp lệ theo hiện trạng, không bỏ treo hoặc phát lại quyền đã có |
| QL-10 | Hủy T1 được chấp nhận khi chưa biết thu; sau đó COL-1 xác nhận tổng cũ trước hạn | D=658.000, C=910.000, Q=252.000; chỉ còn T1/K1 được xét giao |
| QL-11 | QL-10, hoàn chưa xong; kho xin giao phần còn lại | Đối chiếu A=658.000 và quyền hiện hành; không dùng Q để giao hộp đã hủy, cũng không tự coi hoàn đã xong |
| QL-12 | R-PART 252.000 hoàn thành và kết quả tới lặp | F tăng một lần lên 252.000, Q giảm cùng nghĩa vụ về 0, không tạo hoàn thứ hai |
| QL-13 | Đơn đã giao, trả một hộp được chấp nhận và hoàn 252.000 | Thu ròng 658.000; không đòi thêm 252.000 vì so với tổng gốc, không tự bán lại hàng chưa kiểm chất lượng |
| QL-14 | COL-1 và COL-2 khác danh tính đều thu thật 910.000 | C=1.820.000; chỉ một nghĩa vụ mua; phần thừa được xác định theo nguồn, không tạo thêm K1 |
| QL-15 | QL-14, COL-1 hoàn thừa còn chờ; hủy T1 và hoàn từ COL-2 đã xong | D=658.000, F=252.000, Q=910.000; không báo đã hoàn đủ hoặc dồn 1.162.000 vào một nguồn 910.000 |
| QL-16 | R-LATE chưa rõ và cùng yêu cầu hoàn được gửi lại | Q và hồ sơ hiện hữu được giữ; tra cứu cùng lần thực hiện, không tạo khoản độc lập có nguy cơ trả hai lần |
| QL-17 | R-LATE thất bại có kết luận | Quyền nhận 910.000 vẫn còn; có trách nhiệm xử lý tiếp, chưa tăng F hoặc đóng xong hồ sơ |
| QL-18 | Cùng mã yêu cầu nhưng đổi số tiền hoặc dòng; hoặc mã mới trong lúc đường cũ chưa rõ | Không tự ghi đè yêu cầu cũ hoặc mở đường thu mới vượt chính sách; kết quả xung đột/chờ có lý do |
| QL-19 | Kho xin giao bằng lệnh T2/K1 cũ sau chấp nhận hủy T1 | Không giao hộp đã hủy; chỉ phạm vi hiện hành được tiếp tục sau kiểm tra |
| QL-20 | Thu được phát hiện sau hủy toàn bộ; khách mở lại chi tiết đơn | Tra được cùng hồ sơ, khoản thu và tiến độ hoàn; không bị buộc mua mới để tiếp cận quyền nhận tiền |
| QL-21 | Nguồn hoặc liên kết tiền còn mâu thuẫn | Giữ ngoại lệ có người phụ trách; chưa ghép theo số tiền rồi giao/hoàn theo suy đoán |
| QL-22 | Đã biết có thu, cửa hàng chưa nhận quyết toán ròng | Không đòi khách trả lại chỉ vì tiền đối tác chưa chuyển; đối soát trách nhiệm đối tác riêng |
| QL-23 | Đơn thu hộ đã phát hành lệnh thu; khoản online tới muộn | Chặn thu/giao theo lệnh không còn phù hợp cho tới khi điều chỉnh được xác nhận theo phạm vi; nếu đã thu cả hai thì ghi đủ và xử lý thừa |
| QL-24 | Khách muốn nhận sản phẩm khác sau khi đơn cũ đóng | Trình bày lựa chọn và lấy quyết định phù hợp với điều kiện mới; không tự dùng tiền phải hoàn hoặc ép giữ số dư thay tiền hoàn |

QL-23 là tiêu chí phạm vi mở rộng: cần bộ dữ kiện riêng về đối tác thu hộ, kiện và mốc xác nhận đổi lệnh. Không lấy chính sách trả trước của MAY-911 để khẳng định mọi đơn COD phải thu tiền trước giao. Mục tiêu không đổi là khách không bị thu hai lần vì nhãn trên website đã đổi mà lệnh ngoài thực tế chưa đổi.

## 12. Lỗi thường gặp và cách sửa

| Lỗi hoặc biểu hiện | Vì sao sai, hệ quả | Cách sửa trong bộ ca |
|---|---|---|
| Thấy trang lỗi là kỳ vọng giao dịch thất bại | Mất phản hồi không phủ nhận khoản thu thật; khách bị mời trả lại | Tạo ca nguồn đã thu nhưng trang không có kết quả, quan sát cả đường tra cứu |
| Chỉ thử tiền tới trước hết hạn | Không phát hiện thu muộn sau khi chiếc cuối đã cấp người khác | Có lịch A/B độc lập và kiểm quyền cả hai khách |
| Cho mốc nguồn thắng mọi quyết định khác | Tự hứa hồi tố dù quyền đã nhả và chính sách không bảo vệ hàng | Chốt cửa thời gian, dùng đúng chính sách của ca và bằng chứng quyết định |
| Dùng mốc nhận cuối làm sự thật mới nhất | Tin chờ cũ xóa khoản đã thu hoặc mở lại hoàn xong | Kiểm danh tính và ý nghĩa biến động, không lấy thứ tự tới thay nghiệp vụ |
| Chỉ so tổng tiền cuối | Có thể đã thu/giao hai lần rồi sửa nhãn | Đối chiếu lịch sử tác động, số lượng từng nguồn và quyền từng dòng |
| Bỏ mọi tin trùng ngay khi thấy COL-1 | Khoản thu đúng nhưng xác nhận bị bỏ dở sau gián đoạn | Có ca dừng giữa các tác động và chỉ tiếp tục phần thiếu |
| Chống lặp bằng mã đơn | Bỏ mất khoản thu thật thứ hai | Dùng hai khoản khác danh tính để kiểm tiền thừa |
| Coi nhận tiền là cấp lại hàng | Lấy lại K1 đã thuộc người khác hoặc tạo bán vượt tồn | Tách sự thật tiền khỏi quyền thực hiện hiện hành |
| Hủy một hộp nhưng hoàn giá 280.000 | Khách được hoàn khác giá thực trả, lệch đối chiếu | Dùng 252.000 và kiểm tổng phân bổ ưu đãi |
| Hủy toàn bộ nhưng quên phí giao | Cửa hàng giữ lại 28.000 trái chính sách bộ ca | Nêu rõ phí trong quyền hoàn 910.000 của nhánh không thực hiện |
| Hoàn đang chờ bị tính như hoàn thành | Khách bị báo đã nhận tiền, Q bị bỏ khỏi theo dõi | Tách duyệt, gửi, chưa rõ, thất bại và bằng chứng thành công |
| Hoàn lỗi thì xóa nghĩa vụ | Sự cố thực hiện tước quyền khách | Giữ Q, liên kết lần thử và trách nhiệm giải quyết tiếp |
| So thu ròng với tổng gốc sau trả hàng | Tạo nợ giả đúng số đã hoàn | Điều chỉnh D theo quyết định hủy/trả, giữ lịch sử thu |
| Hoàn cả hai nguyên nhân từ một nguồn | Vượt hạn mức khoản gốc hoặc trộn hoàn thừa với hậu mãi | Lập bảng nguồn và quyền hoàn của từng nguyên nhân |
| Khách khác chỉ xuất hiện trên màn hình sản phẩm | Chưa chứng minh tranh chấp thật, ca có thể đạt giả | Cấp một quyền giữ hợp lệ cho khách khác và kiểm không bị tước sau thu muộn |
| Mọi ca chưa rõ đều đánh dấu đạt vì không thấy lỗi | Không có bằng chứng hoàn tất mục tiêu đã đặt | Tách đạt hành vi chờ khỏi kết luận giao dịch cuối; giữ trạng thái chưa đủ bằng chứng khi cần |

## 13. Bài thực hành

Giải từng bài với dữ kiện riêng. Không lấy số thu, hoàn hoặc quyền hàng của MAY-911 cộng sang bài tập. Mỗi câu trả lời cần có số tiền, phạm vi hàng, thông tin khách và ít nhất một bằng chứng để kiểm chứng.

### Bài 1. Tiền có mốc trước hạn nhưng được biết sau khi ấm cuối đã cấp người khác

Đơn BT-LATE-1 gồm một ấm thực trả 460.000 và phí giao 20.000, tổng 480.000. Giữ tạm hết hạn 11:15. Chính sách ca giống cửa thời gian của mục 2: quyết định xác nhận cần chốt trước hạn; không có gia hạn ngầm. Nguồn ghi thu C1 lúc 11:14, nhưng cửa hàng chỉ đủ bằng chứng lúc 11:18. Đơn đã kết thúc và nhả hàng lúc 11:15; khách B được cấp ấm cuối lúc 11:16. Chưa có hoàn nào. Cùng thông báo C1 được gửi thêm hai lần, rồi nhân viên mở hồ sơ hoàn.

Nộp: bảng D/C/F/Q sau khi biết tiền và sau khi gửi hoàn; quyền của cả hai khách; nội dung thông tin cho khách cũ; ba tiêu chí nghiệm thu đủ phân biệt ca này với nhánh xác nhận thắng.

<details>
<summary>Tự đối chiếu Bài 1</summary>

Khi đủ bằng chứng C1, D=0, C=480.000, F=0, Q=480.000. C1 tới lại không đổi các tổng. Sau khi gửi hồ sơ hoàn, Q vẫn 480.000, F vẫn 0 nếu chưa có kết quả thành công. Không được giữ lại phí 20.000 vì chính sách ca hoàn toàn bộ khi không thực hiện.

Đơn cũ không có quyền giao; quyền ấm của B vẫn được giữ. Mốc nguồn 11:14 là dữ kiện tài chính, không tự đảo quyết định hợp lệ theo cửa đã công bố. Khách cũ được tra cùng hồ sơ và biết đã ghi nhận 480.000, đang xử lý hoàn khi hồ sơ thực sự mở; chưa nói tiền đã về. Không yêu cầu mua lại hoặc chấp nhận số dư để được giải quyết tiền.

Ba tiêu chí tối thiểu: (1) cho trước quyết định kết thúc và quyền của B, khi C1 được xác minh thì không tạo giữ/giao cho đơn cũ; (2) cho trước C1 đã ghi, khi các bản tương đương tới lại thì C và Q không tăng; (3) cho trước hoàn mới gửi, khi chưa có bằng chứng hoàn tất thì F=0, Q=480.000 và thông tin vẫn là đang xử lý. Ở lịch xác nhận hợp lệ thắng trước hạn, tác vụ hết hạn cũ phải không nhả quyền; không dùng kết quả của lịch ấy cho bài này.

</details>

### Bài 2. Hủy một phần trước khi khoản thu theo tổng cũ xuất hiện

Đơn BT-LATE-2 có 2 bình giá 250.000/bình, 1 túi giá 300.000. Giảm toàn đơn 80.000 phân bổ theo tỷ trọng hàng; phí giao 25.000. Chính sách giữ nguyên ưu đãi sau hủy một phần, không hoàn phí nếu vẫn giao phần còn lại. Giữ hàng còn hiệu lực và chưa có bàn giao. Khi lần trả tiền chưa rõ, khách được chấp nhận hủy một bình. Sau đó, trước khi hết quyền thực hiện, nguồn xác minh đã thu toàn bộ tổng cũ bằng C2. Hoàn cho bình hủy còn chờ, khách gửi lại cùng yêu cầu hủy và kho xin giao theo lệnh cũ 2 bình/1 túi.

Nộp: phân bổ giảm, giá từng đơn vị, tổng cũ, D/C/F/Q/A sau khi biết C2; lượng được xét giao; ba tiêu chí về giá, gửi lại và lệnh kho cũ.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Tiền hàng 800.000; giảm 80.000. Dòng bình nhận 50.000 giảm nên hai bình ròng 450.000, mỗi bình 225.000. Túi nhận 30.000 giảm, ròng 270.000. Tổng cũ là 450.000 + 270.000 + 25.000 = 745.000.

Hủy một bình làm D=520.000. Khi C2 được xác minh theo tổng cũ: C=745.000, F=0, Q=225.000, A=520.000. Phần còn lại là một bình 225.000 + túi 270.000 + phí 25.000. Hoàn còn chờ không cho phép dùng 225.000 để giao bình đã hủy; cũng không tự tạo thêm nợ khi nghĩa vụ còn lại đã đủ bảo đảm theo chính sách.

Chỉ một bình và một túi còn được xét giao nếu quyền hàng vẫn hợp lệ; lệnh kho cũ phải bị loại phạm vi bình đã hủy. Cùng yêu cầu hủy không hủy thêm bình thứ hai, không nhả thêm một quyền và không nhân Q. Ba tiêu chí: đúng giá hoàn 225.000 thay vì 250.000; gửi lại giữ nguyên lượng hủy và nghĩa vụ; kho không được bàn giao 2 bình từ lệnh cũ dù tổng tiền đang có là 745.000. Nếu hoàn thành công, F=225.000, Q=0 và A vẫn 520.000.

</details>

### Bài 3. Hai khoản thu thật, một khoản hoàn còn chưa rõ

Đơn BT-LATE-3 đã hủy toàn bộ trước giao. C3-A và C3-B là hai khoản thu thật khác nhau, mỗi khoản 600.000, cùng được xác minh sau khi đơn đóng. Chính sách hoàn toàn bộ vì không thực hiện đơn. Hồ sơ R-A 600.000 đã gửi nhưng chưa rõ; R-B 600.000 đã có bằng chứng hoàn thành. Hai thông báo mới về C3-A và một yêu cầu hỏi hoàn lại tới. Nhân viên đề xuất phát một lệnh hoàn mới 600.000 từ C3-B vì nguồn B “đã hoạt động được”.

Nộp: bảng tiền theo từng nguồn, D/C/F/Q chung; quyết định với đề xuất; bốn kết quả phải quan sát khi tin và yêu cầu được gửi lại.

<details>
<summary>Tự đối chiếu Bài 3</summary>

D=0, C=1.200.000, F=600.000, Q=600.000, A=0. Nguồn A đã thu 600.000, chưa có hoàn thành công và còn nghĩa vụ 600.000 đang gắn R-A. Nguồn B đã thu 600.000, đã hoàn 600.000, không còn quyền hoàn thêm theo dữ kiện. Hai khoản thu không bị gộp theo mã đơn hoặc số tiền.

Chặn đề xuất hoàn thêm từ B: nguồn B đã hoàn đủ và việc R-A chưa rõ không chuyển quyền hoàn sang B. Cần tra cứu R-A, giữ nghĩa vụ và các giới hạn của nguồn A; chỉ quyết định bước tiếp theo theo căn cứ về kết quả cũ và hợp đồng thực hiện, không phát một khoản độc lập để né sự không chắc chắn.

Bốn kết quả: (1) C vẫn 1.200.000 khi C3-A được báo lại; (2) F vẫn 600.000, Q vẫn 600.000 khi R-A chưa có kết luận; (3) không có lệnh hoàn thêm từ B hoặc giữ/giao mới cho đơn hủy; (4) khách thấy một khoản đã hoàn và một khoản còn xử lý, không thấy nhãn “đã hoàn đủ”. Nếu R-A sau đó thành công, F=1.200.000, Q=0; bản kết quả ấy gửi lại không làm F tăng lần nữa.

</details>

### Bài 4. Nghiệm thu hành vi chờ khi chưa biết kết quả cuối

Đơn BT-LATE-4 phải trả 350.000. Khách đóng trang sau khi xác nhận ở ứng dụng nguồn, nói đã thấy biến động tiền. Cửa hàng chưa có bằng chứng đủ để phân loại giữ hạn mức hay đã thu. Đơn đang trong hạn giữ; không có xác nhận thực hiện và chưa bàn giao. Màn hình đã có trạng thái đang kiểm tra, cùng yêu cầu gửi lại trả cùng hồ sơ, không có lần thu mới. Hồ sơ tra cứu có người phụ trách và mốc kiểm tra tiếp theo. Nhóm kiểm thử muốn kết luận “đã thanh toán đúng và ca hoàn tất” vì chưa thấy khách bị thu hai lần.

Nộp: phần nào có thể đạt; phần nào chưa đủ bằng chứng; những hành vi không được mở; dữ kiện cần bổ sung để tách hai lịch nhận thắng/hết hạn thắng. Viết hai tiêu chí cho thông tin khách và kết luận nghiệm thu.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Có thể kết luận đạt mục tiêu hẹp về hành vi chờ nếu đã quan sát đủ: cùng hồ sơ, không thu mới, không giao sớm, không báo thất bại hoặc đã thu khi chưa có căn cứ, có trách nhiệm tra cứu và quyền hàng vẫn theo hạn công bố. Không thể kết luận khoản 350.000 đã được thu hoặc hoàn đúng, cũng chưa thể đóng toàn bộ ca theo kết quả cuối.

Phát biểu khách là đầu mối xác minh, không tự phân biệt giữ tiền với đã thu. Chưa mở bàn giao theo chính sách trả trước; chưa phát hoàn 350.000 như tiền thật đã xác minh; không mời trả mới vô điều kiện. Theo dõi hạn giữ riêng, không coi trạng thái đang kiểm tra là gia hạn tự động.

Cần bổ sung bằng chứng nguồn, liên kết đúng đơn, ý nghĩa trạng thái, mốc cửa hàng đủ căn cứ và quyết định quyền hàng tại hạn. Nếu nhận thắng hợp lệ, tác vụ hết hạn cũ không nhả quyền đã chuyển. Nếu hết hạn thắng, tiền sau đó được ghi và giải quyết theo chính sách mà không tự phục hồi hàng. Hai lịch phải có dữ kiện tách riêng.

Tiêu chí thông tin: cho trước chưa đủ bằng chứng giữ hay thu, khi khách xem lại thì hiển thị đang xác minh cùng đơn và cách theo dõi, không nói thành công/thất bại như kết luận. Tiêu chí nghiệm thu: cho trước chỉ mới chứng minh hành vi chờ, khi lập phiếu thì ghi đạt phần chờ và chưa đủ bằng chứng phần kết quả tiền cuối, không thay thế bằng nhãn hoàn tất chung.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao hai ca có cùng mốc thu tại nguồn vẫn có thể cần hai kết quả quyền hàng khác nhau?
2. Phân biệt giữ hạn mức, khoản thu đã xác minh và phản hồi nhận thông báo; loại nào đủ để tăng C trong bộ ca?
3. Vì sao không thể định nghĩa Q chỉ bằng tổng các lệnh hoàn đã gửi, và vì sao bàn giao xong không tự làm D về 0?
4. Khi cùng khoản thu đã ghi nhưng tác động xác nhận bị gián đoạn, vì sao cả “bỏ ngay vì trùng” và “chạy lại toàn bộ” đều có thể sai?
5. Một hồ sơ hoàn thừa đã kết thúc có chứng minh mọi quyền hậu mãi của đơn đã được giải quyết không?
6. Khi nào được nghiệm thu đạt hành vi chờ mà vẫn phải để kết quả tài chính cuối là chưa đủ bằng chứng?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Mốc nguồn mô tả tiền, còn quyền hàng phụ thuộc cửa đã công bố và quyết định hợp lệ tại thời điểm chốt. Nhánh A đã chuyển quyền trước hạn nên tác vụ cũ không được nhả; nhánh B đã kết thúc và cấp K1 cho người khác nên không tự phục hồi. Không dùng mốc tiền để sửa lại lịch quyền.
2. Giữ hạn mức chỉ cho biết khả năng thu theo điều kiện nguồn; phản hồi nhận tin nói về giao thông báo. C chỉ tăng từ khoản thu thật đã qua kiểm tra nguồn, danh tính, liên kết, tiền và tính duy nhất. Một thông báo hợp lệ về trạng thái chưa thu vẫn không đủ cho C.
3. Q là toàn bộ nghĩa vụ trả khách còn chưa giải quyết, gồm cả phần chưa gửi hoặc lần thực hiện đã lỗi; nó không chỉ đếm lệnh đang chạy. D là giá trị cửa hàng được giữ cho phần đã hoặc còn được thực hiện, không phải số dư còn nợ. Giao hợp lệ không xóa căn cứ giữ tiền ấy.
4. Bỏ ngay có thể để khách đủ điều kiện bị treo; chạy toàn bộ có thể ghi thu, cấp quyền hoặc dùng mã lần hai. Phải tìm phần tác động chưa hoàn tất, kiểm quyền hiện hành và tiếp tục đúng phần đó dưới cùng danh tính, không mặc nhiên phát lại mọi bước.
5. Không. Hoàn thừa xử lý tiền vượt một nghĩa vụ; trả một dòng là quyền khác theo hàng và giá đã chốt. Cần đối chiếu từng nguyên nhân, nguồn và phần còn mở. Hoàn 910.000 tiền thừa không thay cho quyền hoàn 252.000 của một hộp trà được hủy hợp lệ.
6. Khi mục tiêu hẹp là giữ cùng hồ sơ, không thu lại/giao sớm, thông tin đúng và tra cứu có trách nhiệm, đồng thời đã quan sát đủ các hành vi đó. Chưa có bằng chứng kết quả tiền cuối thì không kết luận đã thu hoặc đã hoàn; phiếu phải tách phạm vi đạt khỏi phần còn chờ chứng cứ.

</details>

## 15. Checklist nghiệm thu

- [ ] Chốt cửa thời gian, nguồn có thẩm quyền và quy tắc đúng mốc hạn trước khi viết kết quả của từng lịch.
- [ ] Lưu riêng mốc tiền tại nguồn, mốc đủ bằng chứng và mốc chốt quyết định; không lùi ngày để hợp thức hóa kết quả.
- [ ] Chuẩn bị cả lịch xác nhận thắng và hết hạn thắng, chứng minh quyền của người mua sau trên sản phẩm cuối.
- [ ] Xác minh khoản thu theo danh tính và nguồn; cùng khoản qua nhiều tin không tăng C, hai khoản thật vẫn được ghi đủ.
- [ ] Đối chiếu giá từng đơn vị, ưu đãi và phí đã chấp nhận trước khi tính D và quyền hoàn toàn bộ hoặc từng phần.
- [ ] Kiểm D/C/F/Q cùng từng nguồn ở mỗi mốc; hoàn thành công chuyển Q sang F cho cùng giá trị, không tính hai lần.
- [ ] Thử hoàn chưa rõ hoặc thất bại; giữ quyền khách và hạn mức của lần còn khả năng tác động trước khi thử lại.
- [ ] Thử lệnh kho cũ sau hủy một đơn vị; chỉ lượng còn quyền được xét giao, không vừa xuất vừa nhả cùng quyền.
- [ ] Thử gián đoạn sau ghi thu và sau xác nhận; chỉ tiếp tục phần thiếu, không nhân đơn, giữ hàng, lượt mã hoặc bàn giao.
- [ ] Tách hoàn thừa, hoàn hủy/trả và công nợ đối tác thu hộ; không dùng cùng một nguồn vượt hạn mức hoặc đòi khách trả lại vì chậm quyết toán.
- [ ] Kiểm thông tin khách theo bằng chứng; mới gửi hoàn không báo đã về tiền, xem lại đơn không buộc phát sinh mua mới.
- [ ] Phiếu ghi rõ đạt, không đạt hoặc chưa đủ bằng chứng theo phạm vi; công việc còn mở có người phụ trách và mốc kiểm tiếp.

## 16. Chốt một bộ nghiệm thu theo quyền lợi và bằng chứng

Bộ nghiệm thu tốt giải thích được vì sao hai ca cùng số tiền lại dẫn tới hai kết quả hàng khác nhau, và vì sao một đơn hủy vẫn còn công việc tiền chưa được kết thúc. Người duyệt không phải đoán từ một nhãn “thành công” hoặc “hết hạn”.

Bản bàn giao cần chỉ rõ chính sách của ca, dữ kiện đầu vào, cửa thời gian, giá từng đơn vị, nguồn thu/hoàn, quyết định thắng và phạm vi tác động. Mỗi ca cuối cần đối chiếu được D/C/F/Q, quyền của từng dòng và số lượng, tác động gửi ra cùng thông tin khách nhìn thấy. Những nhánh chưa đủ bằng chứng phải còn người chịu trách nhiệm và điều kiện để kết luận tiếp, không bị đóng chỉ vì hết một vòng kiểm thử.

Điểm đến của bài không phải ép mọi sự kiện tới đúng thứ tự. Điểm đến là khi kết quả tới muộn, **khách không mất tiền hoặc quyền đã được xác lập, người mua khác không bị tước sản phẩm hợp lệ, và mọi khoản phải trả vẫn được theo dõi đến kết quả có căn cứ**. Muốn đạt điều đó, phải giữ sự thật tiền, quyết định đơn, quyền hàng và tiến độ hoàn độc lập nhưng đối chiếu được với nhau.

## 17. Tài liệu tham khảo

Các nguồn sau dùng đối chiếu hành vi của kênh thanh toán và xây dựng tình huống kiểm thử. Chính sách giá, quyền hàng và hạn 15 phút của MAY-911 là giả định học tập, không phải cấu hình thời hạn Checkout Stripe hoặc kết luận pháp lý áp cho mọi nhà bán.

1. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra kiểm chứng nguồn, sự kiện gửi lại và thứ tự không được bảo đảm; dùng để phân biệt một khoản thu được biết nhiều lần với tác động mới cần ghi nhận.
2. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn toàn phần/từng phần, giới hạn tổng theo khoản gốc và trạng thái hoàn chờ hoặc thất bại; dùng khi nghiệm thu Q, F và việc thử lại đúng hồ sơ.
3. [Stripe Documentation — Manage limited inventory](https://docs.stripe.com/payments/checkout/managing-limited-inventory): Tra hết hạn phiên và sự kiện liên quan tới hàng giữ tạm; đối chiếu với quyền đã chuyển sang thực hiện, không dùng hết hạn phiên làm bằng chứng chưa thu tiền.
