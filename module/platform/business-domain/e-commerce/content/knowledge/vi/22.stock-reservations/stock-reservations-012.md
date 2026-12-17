# Nghiệm thu việc khôi phục tồn sau một lần đặt hàng thất bại

> **Trọng tâm bài học:** Chứng minh từng quyền giữ đã được khôi phục đúng phạm vi sau quyết định từ chối cuối, kể cả khi mất phản hồi hoặc có nhu cầu mới chen vào. **Nguyên tắc cốt lõi:** Nhả quyền không phải nhập hàng; chỉ kết luận theo bằng chứng tại nguồn và tách nghĩa vụ hàng, ưu đãi, tiền để gửi lại không tạo thêm tác động.

## Mục tiêu học tập

- Phân biệt thất bại nghiệp vụ đã xác minh với mất phản hồi của một đơn đã được chấp nhận.
- Lập bản đồ từ lần xác nhận mua tới từng đoạn quyền, nguồn và nghĩa vụ giải phóng không chồng lấn.
- Tính lượng còn giữ, lượng đã nhả và khả dụng kỳ vọng trong ca có tác động độc lập của khách khác.
- Thiết kế tiêu chí nghiệm thu cho kết quả chưa rõ, gửi lại, cạnh tranh và công việc hết hạn tới muộn.
- Bàn giao kết luận riêng cho tồn, lượt ưu đãi và thu–hoàn, chỉ đóng hồ sơ khi đủ bằng chứng theo từng cửa.

## 1. Đích nghiệm thu: trả lại đúng quyền hàng đã chiếm

Khách bấm đặt hàng, một phần hàng đã được giữ, rồi màn hình báo không thành công. Người kiểm thử mở lại sản phẩm, thấy số lượng còn bán được đã tăng và kết luận hệ thống hoàn tác đúng. Kết luận này có thể sai: quyền giữ ở một kho khác vẫn còn; hàng được tăng vào tồn vật lý dù chưa từng xuất; hoặc một đơn đã được nhận hợp lệ bị nhả hàng chỉ vì khách không nhận được phản hồi.

Bài này tập trung vào **nghiệm thu kết quả khôi phục quyền hàng sau một lần đặt hàng thật sự thất bại**. Đối tượng cần đối chiếu là từng dòng nhu cầu, từng đoạn quyền giữ và từng nguồn hàng. Nhãn “thất bại” ở giao diện chỉ là một dữ kiện cần kiểm chứng, không tự trao quyền giải phóng.

Một bộ kiểm thử đạt phải trả lời được sáu câu hỏi:

- Lần xác nhận mua nào đang được xử lý, kể cả khi có nhiều lần truyền yêu cầu?
- Đã có quyết định chấp nhận đơn có hiệu lực hay mới chỉ có hồ sơ tiếp nhận?
- Hàng nào đã được giữ thành công, ở nguồn nào, với số lượng bao nhiêu?
- Phần nào còn đang chiếm nguồn, phần nào đã được giải phóng hoặc đã chuyển sang cam kết khác?
- Gửi lại, công việc hết hạn và thao tác hỗ trợ có làm khôi phục thêm lần nữa không?
- Các nghĩa vụ về mã ưu đãi và tiền đã được tách rõ khỏi việc trả lại quyền hàng chưa?

“Khôi phục” trong bài thường là **giảm phần quyền giữ còn hiệu lực**, nhờ đó số lượng còn có thể nhận cho nhu cầu mới tăng tương ứng nếu không có biến động khác. Đây không phải một lần nhập hàng. Hàng chưa rời kho thì thất bại đặt hàng không làm tồn vật lý tăng.

Các số liệu, thời hạn và chính sách dưới đây đều là giả định kiểm thử. Khi bàn giao cho một nhà bán cụ thể, BA phải thay bằng mô hình tồn, cửa chấp nhận và chính sách ưu đãi đã được thống nhất của nhà bán đó.

## 2. Chốt hợp đồng nghiệp vụ trước khi viết kết quả mong đợi

### 2.1. Phân biệt năm kết quả thường bị gọi chung là thất bại

| Kết quả đang quan sát | Điều đã biết | Có được giải phóng ngay không? |
| :--- | :--- | :--- |
| Không tiếp nhận được yêu cầu, có bằng chứng chưa tạo tác động | Chưa có lần giữ thành công | Không tạo một lần cộng tồn để “cho chắc”; không có quyền nào cần nhả |
| Từ chối nghiệp vụ đã có quyết định cuối | Lần mua không được chấp nhận theo chính sách đã chọn | Nhả các đoạn quyền còn hiệu lực thuộc đúng lần mua, theo bằng chứng |
| Đang xử lý | Chưa có quyết định cuối | Không coi là từ chối chỉ vì chờ lâu; theo dõi và đối chiếu |
| Mất phản hồi, chưa biết kết quả | Có thể đã chấp nhận đơn | Tra đúng danh tính lần mua và quyết định tại nguồn trước khi chọn nhánh |
| Đơn đã được chấp nhận nhưng thông báo cho khách lỗi | Cam kết bán đã có hiệu lực | Giữ quyền theo đơn; khôi phục phản hồi, không hoàn tác việc mua |

Nếu nhà bán cho phép nhận một phần giỏ, “thiếu một món” có thể dẫn tới đề nghị khách xác nhận phương án khác, không phải thất bại toàn bộ. Bộ ca chính của bài dùng chính sách nhận trọn gói: không tự tạo đơn cho phần còn hàng khi một điều kiện bắt buộc không đạt.

### 2.2. Bộ chính sách giả định cho ca chính

| Nội dung | Quy ước dùng để nghiệm thu |
| :--- | :--- |
| Danh tính lần mua | Một mã ý định mua và một bản xác nhận bất biến; gửi lại cùng nội dung vẫn là một lần mua |
| Cửa chấp nhận | Chỉ chấp nhận khi nguồn hàng, quyền ưu đãi và điều kiện giao bắt buộc cùng đạt; có một quyết định có hiệu lực |
| Nhận thiếu | Không cho phép tự nhận một phần |
| Quyền trước chấp nhận | Giữ tạm theo từng dòng và nguồn; chưa cho xuất hàng |
| Sau từ chối cuối | Không được chấp nhận muộn bằng cùng ý định; tiền đến muộn đi vào xử lý nghĩa vụ tiền riêng |
| Khoản tiền đã thu | Nếu không có đơn được chấp nhận và nhà bán không có căn cứ giữ tiền khác, tạo một nghĩa vụ hoàn theo khoản thu đã xác minh |
| Quyền ưu đãi | Giữ lượt và sử dụng lượt là hai trạng thái khác nhau; chỉ trả lại đúng lượt còn bị chiếm theo chính sách |
| Tồn trả lại | Trả quyền vào đúng nguồn và phần hạn mức liên quan; không làm thay đổi chất lượng hay vị trí vật lý |
| Thời điểm quan sát | Đối chiếu tại nguồn có thẩm quyền; màn hình tìm kiếm hoặc danh mục có thể chậm hơn |

Không có quy tắc chung rằng phải hoàn tiền xong rồi mới nhả hàng, hoặc nhả hàng xong thì tiền đã được hoàn. Đây là hai nghĩa vụ với bằng chứng, trạng thái và điều kiện kết thúc riêng. Luồng nghiệp vụ phải quy định chúng phối hợp thế nào, nhưng không được dùng trạng thái của nghĩa vụ này để giả mạo kết quả nghĩa vụ kia.

### 2.3. Phạm vi phải nêu trong một ca kiểm thử

Một câu “cộng lại hai sản phẩm” thiếu ít nhất mã biến thể, đơn vị tính, nguồn hàng và phần nhu cầu. Hai áo cùng tên nhưng khác cỡ không thay thế nhau. Một kho ảo trỏ về kho vật lý không tạo thêm một nguồn độc lập. Một quyền cấp kho được phân bổ xuống lô không mặc nhiên là hai lần chiếm hàng.

Đầu ca cần chốt:

- Mã hàng/biến thể và đơn vị đo dùng cho giữ chỗ.
- Kho hoặc bể nguồn có thẩm quyền, cùng quan hệ kho hiển thị nếu có.
- Phần nhu cầu được quyền giữ bảo vệ; một dòng có thể chia thành nhiều đoạn.
- Trạng thái chất lượng được phép bán và mức dự phòng.
- Mô hình giữ trực tiếp hay quyền cha có các phân bổ con.
- Thời hạn và phiên quyền tại thời điểm ra quyết định.
- Những biến động của khách khác được phép xảy ra trong lúc đối chiếu.

## 3. Lập bản đồ từ lần mua tới từng tác động cần khôi phục

### 3.1. Các đối tượng cần giữ riêng

| Đối tượng | Ý nghĩa trong nghiệm thu | Bằng chứng cần có |
| :--- | :--- | :--- |
| Ý định mua | Một lần khách xác nhận mua | Mã, chủ thể có quyền, bản xác nhận và kết quả cuối |
| Lần truyền | Một lần gửi hoặc nhận lại yêu cầu | Liên kết về ý định; không dùng số lần truyền để đếm số lần mua |
| Dòng nhu cầu | Mã hàng và lượng khách yêu cầu | Danh tính dòng, lượng, đơn vị và phiên bản |
| Đoạn quyền giữ | Một phần nguồn đang bảo vệ nhu cầu | Mã quyền, nguồn, lượng cấp, lượng còn hiệu lực, phiên |
| Phân bổ con | Cách thực hiện quyền cha bằng các nguồn/lô cụ thể | Liên kết cha–con và quy tắc cộng không chồng |
| Quyết định từ chối | Lý do không chấp nhận lần mua | Mã quyết định, căn cứ, trạng thái có hiệu lực |
| Nghĩa vụ giải phóng | Phần quyền phải trả lại sau quyết định | Phạm vi, lượng đích, nguồn và kết quả xác minh |
| Lần thử giải phóng | Một lần yêu cầu thực hiện nghĩa vụ | Mã lần thử, tham chiếu nghĩa vụ, kết quả hoặc chưa rõ |
| Khoản thu/hoàn | Dòng tiền thật hoặc nghĩa vụ tiền | Tham chiếu gốc, số tiền, trạng thái và bằng chứng đối chiếu |

Một nghĩa vụ có thể có nhiều lần truyền và nhiều lần thử, nhưng tổng tác động hợp lệ không được vượt phạm vi của nghĩa vụ. Tạo mã lần thử mới không làm phát sinh thêm hàng để trả lại.

### 3.2. Dòng truy vết tối thiểu

```mermaid
flowchart TD
    PI["Lần xác nhận mua và bản giỏ bất biến"] --> D{"Quyết định có hiệu lực là gì?"}
    D -- "Chưa rõ" --> Q["Tra nguồn quyết định, chưa nhả vì timeout"]
    Q --> D
    D -- "Đã chấp nhận" --> P["Bảo vệ quyền theo đơn và khôi phục phản hồi"]
    D -- "Từ chối cuối" --> L["Lập danh sách dòng và đoạn quyền đã cấp"]
    L --> R["Xác định nghĩa vụ nhả phần còn hiệu lực tại từng nguồn"]
    R --> S{"Có kết quả tại nguồn?"}
    S -- "Chưa rõ" --> W["Chờ đối chiếu hoặc can thiệp có quyền"]
    W --> S
    S -- "Đã xác minh" --> I["Đối chiếu lượng cấp, dùng, nhả và quyền mới"]
    I --> C["Chốt cửa tồn, không tăng vật lý"]
    D -- "Từ chối cuối" --> V["Đối chiếu riêng quyền giữ và sử dụng ưu đãi"]
    V --> VC["Xác minh trả đúng lượt thuộc PI"]
    D -- "Từ chối cuối" --> M["Tra khoản thu thực tế, kể cả kết quả muộn"]
    M --> F["Theo dõi nghĩa vụ hoàn và các lần thử"]
    F --> MC["Xác minh kết quả tiền, không coi chờ là thành công"]
    C --> O["Bản bàn giao theo từng cửa bằng chứng"]
    VC --> O
    MC --> O
```

Một bài kiểm thử chỉ đếm số đơn sẽ bỏ sót rò rỉ tồn. Một bài chỉ nhìn tồn cuối sẽ bỏ sót việc nhả hai lần rồi tình cờ có khách khác giữ lại một lần. Cần kiểm tra cả số dư hiện tại lẫn lịch sử tác động theo đúng danh tính.

### 3.3. Không tạo đối tượng giả để ép ca kiểm thử chạy

Nếu bước giữ kho B chưa từng thành công, không dựng một quyền giữ B giả rồi ghi đã giải phóng. Kết quả đúng có thể là “không phát sinh quyền tại B”, kèm bằng chứng. Nếu chưa rõ có giữ thành công không, trạng thái đúng là chờ xác minh, không phải “không có quyền” chỉ vì chưa thấy phản hồi.

Tương tự, một hồ sơ tiếp nhận có mã nội bộ không nhất thiết là đơn được chấp nhận. Tiêu chí nghiệm thu phải kiểm tra cam kết có hiệu lực, thay vì suy từ việc đã có một số tham chiếu trên giao diện.

## 4. Dùng bất biến để định nghĩa thế nào là khôi phục đúng

### 4.1. Bảo toàn ở từng đoạn quyền

Với mô hình minh họa không có chuyển nguồn, một đoạn quyền có:

- `G`: lượng đã cấp.
- `A`: lượng còn hiệu lực và đang chiếm nguồn.
- `U`: lượng đã được sử dụng hợp lệ để xuất.
- `R`: lượng đã giải phóng có hiệu lực.

```text
G = A + U + R
A >= 0; U >= 0; R >= 0
```

Ca thất bại trước chấp nhận trong chính sách của bài không được xuất hàng, nên `U = 0`. Khi giải phóng xong đúng nghĩa, `A = 0` và `R = G`. Nếu kiểm tra thấy `U > 0`, không tiếp tục giả định đây chỉ là hoàn tác một lần mua chưa được nhận. Phải mở sai lệch thực hiện và xử lý theo bằng chứng.

Nếu một phần quyền đã chuyển hợp lệ sang đơn được chấp nhận, cần thêm lượng chuyển và tham chiếu đích vào phương trình. Không cộng cả phần chuyển và phần gốc đang giữ như hai nhu cầu; cũng không nhả phần đã chuyển bằng công việc dọn quyền tạm cũ.

### 4.2. Bảo toàn tại nguồn hàng

Giả sử nguồn dùng mô hình tồn gộp:

```text
Khả dụng = Vật lý - Không được bán - Dự phòng
           - Quyền giữ của các nhu cầu khác
           - Quyền giữ còn hiệu lực của PI đang kiểm tra
```

Các tập số lượng bị trừ phải không chồng nhau. Với mô hình mà số nguồn đã là tồn ròng sau giữ, không được trừ quyền giữ thêm một lần. Tên trường giống nhau ở hai hệ thống không chứng minh công thức giống nhau.

Nếu chỉ nhả một quyền giữ 2 chiếc và mọi yếu tố khác bất biến:

```text
Quyền giữ của PI giảm 2
Khả dụng tăng 2
Vật lý không đổi
Không được bán không đổi
Dự phòng không đổi
```

Trong môi trường có khách khác mua hoặc có điều chỉnh chất lượng, không yêu cầu khả dụng cuối bằng khả dụng đầu. Thay vào đó phải giải thích được chênh lệch:

```text
Khả dụng cuối = Khả dụng đầu
               - Giữ thành công của PI
               + Giải phóng có hiệu lực của PI
               + Các tác động độc lập đã được đối chiếu
```

“Tồn không tăng” không đủ chứng minh giải phóng lỗi. “Tồn đã tăng” cũng không đủ chứng minh giải phóng đúng.

### 4.3. Bảo vệ phạm vi khi một dòng có nhiều nguồn

Giả sử dòng L1 giữ 2 tại kho A và 1 tại kho B. Nếu B chưa nhả, báo “đã khôi phục toàn bộ L1” là sai dù A đã xong. Kết quả tổng hợp phải thể hiện `2/3 đã xác minh giải phóng, 1/3 chưa rõ`, không làm tròn thành hoàn tất.

Với quyền cha 3 có hai phân bổ con 2 và 1, cần biết quyền cha hay các con mới là lớp trực tiếp chiếm nguồn. Trả cả cha 3 và hai con 2 + 1 vào cùng một số khả dụng sẽ tạo 3 chiếc không có thật.

## 5. Chuẩn bị bằng chứng và điểm quan sát

### 5.1. Bộ bằng chứng đầu ca

Để tái lập được ca, ghi lại ảnh chụp có phiên bản hoặc mốc đối chiếu rõ:

1. Bản xác nhận mua: dòng hàng, lượng, giá, ưu đãi, phí và phương thức trả tiền.
2. Nguồn hàng: công thức, vật lý, phần không được bán, dự phòng và quyền đang có.
3. Danh sách quyền thuộc chính PI, không lấy mọi quyền cùng mã hàng.
4. Kết quả đủ điều kiện giao/ưu đãi ở bước cần thử lỗi.
5. Trạng thái quyết định đơn tại nguồn có thẩm quyền.
6. Giao dịch tiền liên quan nếu bài kiểm thử có tiền.
7. Chính sách thời hạn xử lý và tiêu chí báo ngoại lệ.

Không cần đưa thông tin thẻ, bí mật tích hợp hay toàn bộ dữ liệu khách vào hồ sơ nghiệm thu. Mã tham chiếu có kiểm soát, số tiền và bằng chứng trạng thái thường đủ cho mục đích đối chiếu.

### 5.2. Ba nơi quan sát không có cùng vai trò

| Điểm quan sát | Dùng để kết luận điều gì? | Không được suy rộng thành gì? |
| :--- | :--- | :--- |
| Nguồn quyền giữ | Quyền còn hiệu lực, đã nhả hoặc đã chuyển | Không tự chứng minh tiền đã hoàn |
| Sổ quyết định mua | Có hay không một cam kết được chấp nhận | Không tự chứng minh kho đã xử lý từng tác động |
| Bản tổng hợp/màn hình | Trải nghiệm khách, cảnh báo và độ trễ cập nhật | Không dùng một ảnh giao diện làm bằng chứng duy nhất về nguồn |

Nếu bản tổng hợp chậm, cần phân biệt hai lỗi: nguồn chưa nhả thật, hoặc nguồn đã nhả nhưng màn hình chưa phản ánh. Cả hai có thể ảnh hưởng khách, nhưng cách xử lý và mức độ rủi ro khác nhau.

### 5.3. Chụp trước–sau mà vẫn tách được biến động độc lập

Trong kiểm thử cô lập có thể khóa dữ kiện nghiệp vụ để phép so sánh đơn giản. Trong kiểm thử có cạnh tranh, ghi từng tác động độc lập: khách khác giữ, kho chuyển chất lượng, điều chỉnh nguồn. Không xóa những tác động này chỉ để số cuối quay về số đầu.

Một bảng đối chiếu tốt có các cột: đối tượng, số đầu, tác động của PI, tác động khác, số kỳ vọng, số tại nguồn và kết luận. Bảng phải ghi cả số bằng 0, vì “không phát sinh quyền” khác “không thu thập được dữ liệu”.

## 6. Ma trận điểm gián đoạn và kết quả mong đợi

Các hàng dưới đây là các ca độc lập. Không cộng tác động từ hàng này vào hàng khác.

| Điểm đặt lỗi hoặc tình huống | Quyết định cần xác minh trước | Kết quả tồn mong đợi | Bằng chứng chốt ca |
| :--- | :--- | :--- | :--- |
| Trước mọi lần giữ | Chưa có tác động và không có cam kết | Không nhả/cộng tồn giả | Không có quyền thuộc PI; số nguồn không đổi vì PI |
| Sau khi A giữ, trước khi B giữ | Từ chối cuối; B thật sự chưa cấp quyền | Nhả đúng A; không ghi nhả B | A còn 0; B không có quyền hoặc có kết quả không cấp |
| B trả lỗi nhưng có thể đã giữ | Kết quả B chưa rõ | Chờ đối chiếu B, không suy lỗi truyền thành chưa giữ | Kết quả tại nguồn B nối đúng PI và dòng |
| Đã giữ đủ nhưng ưu đãi không đạt | Không tự nhận thiếu/đổi giá | Nhả toàn bộ quyền còn hiệu lực của PI | Mỗi nguồn có kết quả riêng; không có cam kết bán |
| Đã giữ đủ nhưng điều kiện giao không đạt | Từ chối cuối có hiệu lực | Nhả quyền; không xuất kho | Quyết định từ chối và tổng lượng giải phóng |
| Phản hồi chấp nhận đơn bị mất | Có đơn đã được nhận hợp lệ | Giữ nguyên quyền theo đơn, trả lại kết quả cũ | Một cam kết, không có giải phóng sai |
| Phản hồi nhả hàng bị mất | Có thể đã nhả tại nguồn | Tra kết quả; gửi lại không tăng khả dụng lần hai | Một tác động cho cùng nghĩa vụ |
| Công việc hết hạn tới sau chuyển quyền | Quyền đã thuộc cam kết được chấp nhận | Không nhả quyền của đơn bằng phiên cũ | Liên kết chuyển và kiểm tra phiên trạng thái |
| Tiền thu thành công tới sau từ chối | Không còn quyền chấp nhận cùng PI | Không giữ lại hàng; mở nghĩa vụ tiền đúng nguồn | Tồn và tiền có hai kết quả riêng |
| Khôi phục nguồn dữ liệu sau gián đoạn | Không được làm sống lại quyền đã nhả | Kết quả vẫn nhất quán với lịch sử có hiệu lực | Không xuất hiện lại lượng giữ cũ hoặc cộng bù lần nữa |

Trường hợp không xác định được kết quả đơn không được gắn nhãn “khôi phục thành công” để đóng sự cố. Có thể phải giữ trạng thái chờ đối chiếu và ưu tiên xử lý thủ công theo quyền. Đó là một kết quả kiểm thử hợp lệ khi đúng hợp đồng, nhưng chưa phải nghĩa vụ khôi phục đã hoàn tất.

## 7. Ví dụ hoàn chỉnh: hai nguồn hàng, một phản hồi giải phóng mất và một khoản thu muộn

### 7.1. Đề bài và dữ kiện

Nhà bán dùng chính sách nhận trọn gói ở mục 2. Lần mua `PI-2212` có bản xác nhận `C-2212-v1`:

| Dòng | Hàng | Lượng | Đơn giá | Thành tiền trước giảm | Giảm phân bổ | Tiền hàng sau giảm |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Áo cỡ M | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng | | 3 | | 800.000 | 80.000 | 720.000 |

Mã ưu đãi giả định giảm 10% tiền hàng nếu tiền hàng trước giảm đạt 700.000 đồng; phí giao 30.000 đồng không giảm. Tổng khách xác nhận là **750.000 đồng**. Mỗi áo có phần giá sau giảm 270.000 đồng; bình 180.000 đồng. Việc phân bổ được nêu để các biến thể kiểm thử hậu mãi dùng đúng tiền gốc, không lấy giá hiện tại.

Nguồn đầu ca:

| Chỉ tiêu | Áo tại kho A | Bình tại kho B |
| :--- | ---: | ---: |
| Vật lý | 12 | 5 |
| Không được bán | 2 | 1 |
| Dự phòng | 1 | 0 |
| Quyền giữ của nhu cầu khác | 3 | 3 |
| Quyền giữ của PI-2212 | 0 | 0 |
| Khả dụng theo công thức gộp | 6 | 1 |

L1 chỉ lấy từ A, L2 chỉ lấy từ B. Không có quyền cha/con trong ca này. Lượt mã có hạn mức 5, đã sử dụng 2, đang được nhu cầu khác giữ 1, nên còn 2 lượt có thể cấp ở đầu ca.

Hệ thống được thử theo một luồng cho phép khởi tạo tiền trước điểm quyết định cuối. Đây là giả định để nghiệm thu việc bù khi có kết quả không đồng bộ, không phải khuyến nghị nhà bán luôn thu tiền trước khi xác minh giao.

**Nhiệm vụ của người học:** lập diễn tiến lượng tại từng nguồn; chỉ ra lúc nào được báo khôi phục tồn; đối chiếu phản hồi mất; xử lý người mua khác vào sau; tách khoản thu muộn và hoàn tiền khỏi quyền hàng.

### 7.2. Diễn tiến có hiệu lực

| Mốc | Sự thật nghiệp vụ đã có bằng chứng | Kết luận cần giữ |
| :--- | :--- | :--- |
| E01 | Tiếp nhận đúng PI và C-v1 | Có hồ sơ tiếp nhận, chưa có cam kết bán |
| E02 | `H-A-2212` cấp 2 áo tại A | A còn khả dụng 4; vật lý vẫn 12 |
| E03 | `H-B-2212` cấp 1 bình tại B | B còn khả dụng 0; vật lý vẫn 5 |
| E04 | `V-2212` giữ 1 lượt mã; yêu cầu trả tiền được khởi tạo nhưng chưa có kết quả cuối | Còn 1 lượt mã có thể cấp; chưa được ghi đã thu |
| E05 | Điều kiện vùng giao bắt buộc không đạt; quyết định `D-2212` từ chối cuối có hiệu lực, xác minh không có cam kết đã chấp nhận | Dừng chấp nhận cùng PI; phát sinh nghĩa vụ nhả các quyền còn hiệu lực |
| E06 | Nhả 2 áo thành công và đọc lại được kết quả A | PI tại A còn 0; A trở về khả dụng 6 nếu chưa có tác động khác |
| E07 | Nguồn B đã thực hiện nhả 1 bình nhưng phản hồi bị mất | Vận hành chưa được kết luận xong chỉ từ phía gọi; cần tra kết quả tại B |
| E08 | Nhu cầu mới N-A giữ 1 áo tại A; N-B giữ 1 bình tại B | Quyền mới hợp lệ không được xóa khi đối chiếu PI cũ |
| E09 | Đọc tại nguồn B xác nhận H-B còn 0 và đã giải phóng 1; lượt V cũng được xác minh đã trả 1 | Nghĩa vụ tồn của PI có thể hoàn tất dù khả dụng B đang là 0 |
| E10 | Nguồn tiền xác nhận khoản `CH-2212` đã thu 750.000 cho PI, kết quả tới sau từ chối | Mở một nghĩa vụ hoàn 750.000; không chấp nhận lại hoặc giành hàng của N-B |
| E11 | Khoản hoàn `RF-2212` đang xử lý | Tồn đã nhả; tiền chưa được báo đã hoàn thành công |
| E12 | RF-2212 thành công; các thông báo thu/hoàn được gửi lại | Tổng thu 750.000, tổng hoàn 750.000, thu ròng 0; số tác động tồn không đổi |

Ở E07, bảng diễn tiến mô tả sự thật của kịch bản kiểm thử: nguồn B đã nhả. Nhưng kết quả mà màn hình điều phối được phép công bố phụ thuộc bằng chứng nó đã nhận. Trước E09, trạng thái của phần B phải là chưa rõ hoặc chờ đối chiếu, không đoán “đã xong” hay “chưa từng nhả”.

### 7.3. Bảng tồn cuối chứng minh vì sao không cần quay về số đầu

Sau E09, giả định không có tác động khác ngoài hai nhu cầu mới đã nêu:

| Chỉ tiêu | Áo tại A | Bình tại B |
| :--- | ---: | ---: |
| Vật lý cuối | 12 | 5 |
| Không được bán cuối | 2 | 1 |
| Dự phòng cuối | 1 | 0 |
| Quyền nhu cầu khác, gồm N-A/N-B | 4 | 4 |
| Quyền còn hiệu lực của PI-2212 | 0 | 0 |
| Khả dụng cuối | 5 | 0 |
| Khả dụng đầu | 6 | 1 |

Đối chiếu áo: `6 - 2 + 2 - 1 = 5`. Đối chiếu bình: `1 - 1 + 1 - 1 = 0`.

Việc B còn 0 không phải rò rỉ quyền PI: bình cuối đang thuộc N-B. Nếu công việc đối chiếu cộng thêm 1 chỉ để B trở về số đầu, nó tạo quyền bán vượt nguồn và xâm phạm một lần mua mới.

Vật lý vẫn là 12 áo tại A và 5 bình tại B; không có lần nhập hoặc xuất trong ca chính. Phải kiểm từng mã hàng, không dùng một tổng cộng nhiều mặt hàng để che sai lệch nguồn. Số còn có thể nhận là 5 áo và 0 bình.

### 7.4. Đối chiếu từng quyền và lượt mã

| Đối tượng | Đã cấp | Còn hiệu lực | Đã sử dụng/xuất | Đã giải phóng | Kết luận |
| :--- | ---: | ---: | ---: | ---: | :--- |
| H-A-2212 | 2 | 0 | 0 | 2 | Hoàn tất nghĩa vụ tại A |
| H-B-2212 | 1 | 0 | 0 | 1 | Hoàn tất sau đọc lại nguồn B |
| V-2212 | 1 lượt | 0 lượt | 0 lượt | 1 lượt | Không có lượt sử dụng do PI tạo ra |

Trước tác động ưu đãi của nhu cầu mới, lượt mã có thể cấp là `5 - 2 - 1 = 2`, trở lại mức đầu do V-2212 được nhả. Nếu một nhu cầu khác sau đó sử dụng 1 lượt, mức còn lại giảm còn 1. Không được trả thêm lượt V-2212 khi thông báo giải phóng được gửi lại.

Quyền hàng mới của N-A và N-B không mặc nhiên chứng minh hai nhu cầu đó cũng dùng mã. Chỉ tính tác động mã của chúng nếu ca có dữ kiện tương ứng. Trong ca chính, không cộng một lượt sử dụng ưu đãi chỉ vì đã có giữ hàng mới.

### 7.5. Kết quả bàn giao cuối

| Phạm vi | Kết quả mong đợi | Không được báo thay thế |
| :--- | :--- | :--- |
| Quyết định mua | Từ chối cuối D-2212, không có cam kết bán được nhận | Không gọi là đơn được nhận rồi hủy nếu bằng chứng chỉ có hồ sơ tiếp nhận |
| Hàng thuộc PI | Còn hiệu lực 0/3; đã nhả đúng A2 và B1 | Không cộng vật lý; không xóa quyền N-A/N-B |
| Ưu đãi thuộc PI | Không còn giữ hoặc sử dụng lượt | Không suy từ hàng đã nhả rằng lượt mã chắc chắn cũng đã nhả |
| Tiền | CH thành công 750.000; RF thành công 750.000; thu ròng 0 | Không coi khởi tạo hoàn hoặc hoàn đang chờ là hoàn thành công |
| Gửi lại | Trả lại kết quả cùng PI; không có tác động mới | Không tạo đơn hoặc nghĩa vụ hoàn độc lập lần hai |
| Thông tin cho khách | Đặt hàng không thành công; mô tả đúng trạng thái tiền tại thời điểm xem | Không hứa đã hoàn tiền trước khi có kết quả |

Có thể chốt bốn lựa chọn thiết kế từ ca:

1. **Tách quyết định mua khỏi kết quả truyền:** để mất phản hồi không trở thành lý do nhả hàng của một đơn có thật.
2. **Nhả theo đoạn quyền và nguồn:** để tổng đúng không che phần bị kẹt ở B hoặc làm tăng nhầm mã hàng tại A.
3. **Đối chiếu lịch sử cùng số dư:** để B bằng 0 vẫn có lời giải thích đúng sau khi bình thuộc N-B, đồng thời phát hiện giải phóng hai lần.
4. **Tách ba nghĩa vụ hàng, mã và tiền:** để mỗi lời báo hoàn tất có căn cứ, không che khoản thu muộn bằng nhãn thất bại chung.

### 7.6. Nhánh ngoại lệ: không đọc lại được B đúng hạn

Đây là biến thể độc lập của đoạn E07–E09, không cộng thêm một lần nhả vào ca chính: mới biết đã gửi lệnh nhả B, chưa biết nguồn đã nhả hay N-B đã giữ được bình. Giả sử nguồn B vẫn chưa thể trả bằng chứng và ngưỡng can thiệp giả định 90 giây ở mục 10 đã qua. Bản bàn giao khi ấy ghi **A2 đã xác minh, B1 chưa rõ**, kèm H-B-2212, nghĩa vụ giải phóng và lần thử đang đối chiếu. Không lấy số khả dụng B bằng 0 để kết luận quyền cũ còn kẹt, vì N-B có thể đang giữ bình vừa được nhả.

Người xử lý có quyền tra đúng H-B-2212. Nếu nguồn xác nhận đã nhả 1, chỉ ghi nhận kết quả đó và bảo vệ N-B; không tạo tác động nhả mới. Nếu nguồn xác nhận H-B vẫn còn hiệu lực 1, tiếp tục đúng nghĩa vụ còn thiếu với bảo vệ chống lặp, rồi xác minh lại. Nếu phát hiện chứng từ xuất trái chính sách, chuyển sang sai lệch thực hiện theo mục 10.3, không cộng vật lý. Trong cả ba kết quả, khoản thu 750.000 tới muộn vẫn là nghĩa vụ tiền riêng, không cho phép chấp nhận lại PI bị từ chối.

Tiêu chí bàn giao: **cho trước** B chưa thể xác minh và đã qua ngưỡng, **khi** người nghiệm thu kết luận ca, **thì** cửa tồn chưa hoàn tất, có chủ thể chịu trách nhiệm và bằng chứng thiếu; cửa tiền thể hiện đúng kết quả đang có, không bị đóng theo trạng thái tồn.

## 8. Bộ tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí sau cần được gắn với dữ kiện và nguồn quan sát của từng ca. “Đạt” không dựa vào log có chữ thành công mà phải có trạng thái và số lượng đối chiếu được.

| Mã | Cho trước | Khi | Thì và bằng chứng cần kiểm |
| :--- | :--- | :--- | :--- |
| AC01 | PI bị từ chối trước khi có quyền | Hoàn tất xử lý thất bại | Không tạo một lần nhả số lượng dương; số vật lý/khả dụng không đổi do PI |
| AC02 | Chỉ A giữ thành công 2, B chưa từng cấp | Quyết định từ chối cuối có hiệu lực | Nhả A2, không tạo nhả B; từng kết quả nối đúng PI |
| AC03 | A2, B1 đều còn hiệu lực, chưa xuất | Hoàn tất nhả cả hai | Lượng PI còn 0 tại từng nguồn; tổng đã nhả 3; vật lý không đổi |
| AC04 | Phản hồi giữ B mất | Xác minh nguồn B có quyền 1 | Nhận diện đúng quyền và xử lý nghĩa vụ nhả, không coi chưa giữ |
| AC05 | Phản hồi nhả B mất nhưng nguồn đã nhả | Gửi lại hoặc tra kết quả cùng nghĩa vụ | Đã nhả vẫn là 1, không thêm một lần tăng khả dụng |
| AC06 | PI thất bại nhưng khách gửi lại cùng xác nhận | Tiếp nhận lại nhiều lần | Cùng quyết định từ chối, không tái giữ hàng hoặc sử dụng thêm mã |
| AC07 | Khách muốn mua mới sau từ chối | Xác nhận một ý định mới | Kiểm tra lại giá, tồn, ưu đãi; không dùng quyền đã nhả của PI cũ |
| AC08 | Phản hồi tạo đơn mất nhưng cam kết đã được nhận | Quy trình phục hồi tra được quyết định | Trả về đơn đó, không nhả quyền của đơn vì giao diện đã báo lỗi |
| AC09 | Quyền tạm đã chuyển sang cam kết được nhận | Công việc hết hạn của phiên tạm cũ tới | Không nhả phần đã chuyển; bằng chứng cha/đích và phiên được giữ |
| AC10 | Một phần nguồn đã nhả, phần khác chưa rõ | Hiển thị tiến độ | Chỉ báo phần đã xác minh; không đánh dấu toàn bộ hoàn tất |
| AC11 | N-B đã giữ bình sau khi PI nhả | Đọc lại số khả dụng B bằng 0 | Không cộng thêm để ép về mức đầu; quyền N-B còn nguyên |
| AC12 | Hai bộ xử lý cùng nhắm một quyền | Cùng thực hiện nghĩa vụ nhả | Tổng nhả lũy kế không vượt lượng được duyệt của nghĩa vụ; mỗi lần tác động không vượt lượng còn lại; phân biệt lần thử với tác động |
| AC13 | Nguồn đang điều chỉnh chất lượng hoặc dự phòng | Đối chiếu số khả dụng sau nhả | Tách tác động độc lập, không chuyển hàng cấm bán thành hàng bán được |
| AC14 | PI không được nhận, tiền đến muộn đã thu | Xử lý kết quả tiền | Không tự tái giữ; một nghĩa vụ tiền đúng khoản thu, không hoàn quá tiền thật đã thu |
| AC15 | Hàng đã nhả nhưng hoàn tiền đang chờ | Khách hoặc vận hành xem hồ sơ | Hàng hoàn tất, tiền còn mở; không thông báo đã hoàn thành công |
| AC16 | Một mã chỉ được giữ chứ chưa sử dụng | Hủy lần mua và trả quyền | Giảm lượt giữ đúng 1, không giảm số đã dùng của khách khác hoặc trả hai lần |
| AC17 | Kết quả nguồn chưa thể xác minh trong hạn xử lý | Qua ngưỡng cần can thiệp | Có ngoại lệ, chủ thể xử lý và bằng chứng thiếu; không ghi hoàn tất giả |
| AC18 | Dữ liệu quyền được phục hồi sau gián đoạn | Đối chiếu lại các PI đã đóng | Quyền đã nhả không sống lại và công việc sửa không cộng thêm lần nữa |

Thêm tiêu chí quyền truy cập khi hệ thống cho nhân viên xử lý: người không có quyền trên đơn vị/kho tương ứng không được giải phóng một quyền bằng cách đoán mã. Hồ sơ nghiệm thu lưu ai quyết định, ai thực hiện và nguồn bằng chứng; không để “người xem được màn hình” đồng nghĩa được sửa tồn.

## 9. Nghiệm thu các cuộc cạnh tranh thay vì chỉ chạy từng bước tuần tự

### 9.1. Từ chối cạnh tranh với chấp nhận

Một lần mua không được vừa có quyết định chấp nhận có hiệu lực giữ hàng cho khách, vừa có quyết định thất bại độc lập nhả chính phần hàng đó. Ca kiểm thử phải đặt hai yêu cầu cạnh tranh ở cùng phạm vi quyết định, rồi kiểm tra kết quả cuối:

- Chấp nhận thắng: quyền tiếp tục thuộc đơn; nhánh dọn thất bại không được nhả.
- Từ chối thắng: không chấp nhận muộn cùng PI; nhả phần còn hiệu lực và xử lý tiền đến muộn riêng.

Không chỉ yêu cầu “chỉ một nhãn hiện trên giao diện”. Phải đối chiếu một quyết định có hiệu lực với các tác động thực tế. Có một nhãn nhưng cả hai phía đều đã tác động vẫn là lỗi.

### 9.2. Giải phóng cạnh tranh với gia hạn

Công việc nhả hết hạn phải kiểm tra đúng phiên quyền và quyết định có hiệu lực. Nếu gia hạn thắng và quyền vẫn hợp lệ, công việc dùng hạn cũ không được nhả. Nếu giải phóng hết hạn đã thắng, gia hạn muộn không tự tạo lại quyền bằng mã cũ.

Trong ca thất bại cuối, không cho phép gia hạn vô tình làm sống lại ý định mua đã bị từ chối. Khách mua lại phải qua một xác nhận mới và kiểm tra nguồn hiện tại.

### 9.3. Hai bên cùng sửa một nghĩa vụ giải phóng

Ví dụ bộ xử lý tự động và nhân viên cùng thấy quyền kẹt 1 bình. Cả hai có thể gửi yêu cầu thực hiện, nhưng chỉ có một tác động nhả 1. Đáp ứng cùng kết quả cho yêu cầu gửi lại không được tính là lần nhả mới.

Sau ca, kiểm:

- Nguồn còn giữ 0 cho quyền đó.
- Lượng nhả lũy kế là 1, không phải 2.
- Số vật lý không đổi.
- Không xóa lịch sử của lần thử còn chưa rõ để làm báo cáo đẹp.
- Kết quả thao tác hỗ trợ thể hiện “đã xử lý trước đó” hoặc một diễn giải tương đương khi phù hợp.

### 9.4. Quyền cha/con và một phần đã chuyển

Nếu quyền cha giữ 3, các con chỉ mô tả A2/B1, bộ dọn không được trả cha3 cộng A2 cộng B1 vào cùng nguồn. Nếu 1 đã chuyển hợp lệ sang cam kết khác còn 2 phải giải phóng, kết quả là bảo vệ phần chuyển 1 và nhả 2. Không chọn “từ chối PI” như một lệnh xóa mọi thứ có chung mã tham chiếu.

Mô hình của ca phải chỉ rõ lớp nào thực sự trừ khả dụng. Người kiểm thử không được suy điều đó từ hình thức quan hệ trong dữ liệu.

## 10. Xác định khi nào kết thúc và khi nào phải mở ngoại lệ

### 10.1. Ba cửa kết thúc khác nhau

| Cửa | Điều kiện để qua | Trường hợp chưa được qua |
| :--- | :--- | :--- |
| Kết quả lần mua | Có quyết định cuối có hiệu lực, không còn kết quả tạo đơn chưa rõ | Chỉ có timeout hoặc màn hình báo lỗi |
| Nghĩa vụ tồn | Mọi đoạn phải nhả có bằng chứng còn hiệu lực 0 hoặc đã chuyển hợp lệ theo nhánh khác | Một nguồn chưa đọc lại được; chỉ biết đã gửi lệnh |
| Hồ sơ thất bại toàn diện | Ngoài tồn, các quyền ưu đãi và nghĩa vụ tiền liên quan đều đã có kết quả phù hợp | Tồn đã nhả nhưng còn khoản hoàn chờ, tiền chưa xác minh hoặc lượt mã bị kẹt |

Không bắt màn hình khách phải chờ hồ sơ toàn diện mới được biết quyết định mua. Nhưng thông điệp phải cho biết phần nào đã xong, phần nào đang xử lý, không gộp ba cửa thành một câu “đã hoàn tất”.

### 10.2. Hạn xử lý phải là dữ kiện nghiệm thu

Có thể giả định nhà bán yêu cầu giải phóng được xác minh trong 60 giây từ quyết định từ chối cuối; quá 90 giây thì mở cảnh báo xử lý. Đây là mục tiêu giả định của một bộ thử, không phải thời hạn phổ quát.

Nếu dùng quy ước này, cần ghi thời điểm bắt đầu, nguồn thời gian, cách tính thời gian nguồn gián đoạn và người nhận cảnh báo. Sau 90 giây, kết quả phải là ngoại lệ có chủ thể chịu trách nhiệm, không phải tự đánh dấu đã nhả vì đã hết thời gian chờ.

Việc đặt một công việc chạy lại không chứng minh đã khôi phục tồn. Lần chạy lại cần trả lời được nghĩa vụ nào chưa xong, vì sao lần trước chưa rõ và lần này xác minh được điều gì.

### 10.3. Khi hàng đã xuất trái với giả định

Nếu phát hiện có chứng từ xuất cho một PI đã bị từ chối trước chấp nhận, dừng phép hoàn tác đơn giản. Không tăng vật lý bằng đúng lượng đã giữ để ép phương trình về số đầu. Cần xác minh hàng còn ở kho, đang vận chuyển hay đã giao; bảo vệ quyền của người liên quan; chọn luồng thu hồi/nhập trả có thẩm quyền nếu thích hợp.

Bộ kiểm thử phải phát hiện sai lệch đó, giữ bằng chứng và phân công xử lý. “Không đủ điều kiện hoàn tác tự động” là kết luận đúng hơn một màn hình xanh nhưng số hàng không có thật.

## 11. Mẫu bản bàn giao nghiệm thu và cách phân loại lỗi

### 11.1. Bản bàn giao ngắn nhưng không mất đường đối chiếu

```json
{
  "purchaseIntent": "PI-2212",
  "confirmationVersion": "C-2212-v1",
  "purchaseDecision": "REJECTED_FINAL",
  "decisionReference": "D-2212",
  "acceptedCommitmentFound": false,
  "inventoryRecovery": {
    "status": "VERIFIED_COMPLETE",
    "reservedInitially": 3,
    "stillActive": 0,
    "releasedEffectively": 3,
    "physicalStockChangedByRecovery": false,
    "segments": [
      {"hold": "H-A-2212", "source": "A", "item": "AO-M", "released": 2},
      {"hold": "H-B-2212", "source": "B", "item": "BINH", "released": 1}
    ]
  },
  "promotionRight": {"reserved": 0, "usedByThisIntent": 0, "released": 1},
  "money": {
    "currency": "VND",
    "capturedSuccessfully": 750000,
    "refundedSuccessfully": 750000,
    "refundPending": 0,
    "netCaptured": 0
  },
  "otherDemandsPreserved": ["N-A", "N-B"]
}
```

Mẫu này là bản bàn giao nghiệp vụ cuối ca, không phải cam kết về tên trường triển khai. Mỗi con số phải có liên kết tới bằng chứng nguồn trong hồ sơ kiểm thử. Không đưa kết quả “không tìm thấy cam kết” vào bản bàn giao nếu chưa có phương pháp xác minh đầy đủ theo hợp đồng.

### 11.2. Phân loại lỗi để sửa đúng chỗ

| Quan sát | Loại vấn đề nên điều tra | Vì sao không xử lý bằng cùng một cách? |
| :--- | :--- | :--- |
| PI còn giữ 1 tại B sau từ chối cuối | Rò rỉ quyền giữ | Cần hoàn tất hoặc xác minh nghĩa vụ tại B |
| PI còn 0 nhưng màn hình hiển thị đang giữ | Bản tổng hợp chậm/sai | Không gửi nhả thêm chỉ để sửa giao diện |
| Vật lý tăng dù không có nhập/xuất | Sai loại tác động tồn | Có thể đã tạo hàng giả, cần đối chiếu chứng từ |
| Tồn đúng nhưng lượt mã vẫn bị giữ | Rò rỉ quyền ưu đãi | Sửa đúng sổ quyền mã, không nhả thêm hàng |
| Tồn đúng nhưng khách đã bị thu chưa hoàn | Nghĩa vụ tiền còn mở | Cần đối chiếu khoản thu/hoàn, không thay đổi tồn |
| Đơn hợp lệ mất quyền sau timeout | Chọn sai nhánh phục hồi | Phải bảo vệ cam kết và xác minh nguồn; không chỉ gửi lại thông báo |
| Số dư cuối đúng nhưng đã nhả hai lần | Lịch sử tác động sai | Không chấp nhận chỉ vì một giữ mới tình cờ bù lại |

Khi báo lỗi, ghi rõ điều kiện đầu, yêu cầu, quyết định có hiệu lực, tác động kỳ vọng và tác động thực tế. Tránh mô tả “rollback lỗi” mà không chỉ ra sai ở hàng, mã, tiền hay phản hồi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc dấu hiệu | Cách sửa và điểm kiểm cụ thể |
| :--- | :--- | :--- |
| Lấy lỗi mạng làm bằng chứng đặt hàng thất bại | Nhả quyền của một đơn đã được nhận | Tra cùng PI và quyết định có hiệu lực; thêm ca mất phản hồi sau chấp nhận |
| Cộng trực tiếp vào tồn vật lý | Có hàng bán thêm dù chưa nhập | Giảm quyền còn hiệu lực; đối chiếu vật lý trước–sau không đổi |
| Nhả theo toàn bộ giỏ yêu cầu | Trả cả phần chưa từng giữ | Lấy các quyền cấp thành công, xử lý phần chưa rõ riêng |
| Nhả theo mã hàng nhưng không theo nguồn | Kho A tăng thừa, kho B vẫn kẹt | Gắn nghĩa vụ với đoạn quyền và nguồn thật |
| Trả cha và con như các quyền độc lập | Cộng gấp đôi khả dụng | Xác định lớp chiếm nguồn; đối chiếu nhu cầu không chồng lấn |
| Đóng ca ngay sau gửi lệnh | Mất phản hồi bị coi đã thành công | Có bước xác minh tại nguồn hoặc kết quả có thẩm quyền |
| Mỗi lần thử nhả tạo một tác động mới | Khả dụng vượt nguồn sau gửi lại | Nhận diện một nghĩa vụ và bảo vệ lượng đã nhả lũy kế |
| Ép khả dụng cuối về mức đầu | Xóa tác động giữ mới hoặc điều chỉnh chất lượng | Tách lịch sử biến động độc lập và tính số kỳ vọng theo từng tác động |
| Dọn quyền theo hạn cũ | Giải phóng phần đã gia hạn hoặc chuyển sang đơn | Kiểm đúng phiên và trạng thái có hiệu lực tại lúc quyết định |
| Hàng nhả thì mặc định mã và tiền đều xong | Còn kẹt lượt mã hoặc khoản hoàn chờ | Theo dõi ba nghĩa vụ riêng và một kết luận tổng có điều kiện |
| Tiền tới muộn làm tự tạo lại đơn thất bại | Giành hàng của khách khác hoặc tạo đơn không đủ ưu đãi | Giữ quyết định từ chối cuối; xử lý tiền theo nghĩa vụ riêng |
| Chỉ kiểm tổng cuối, không kiểm lịch sử | Hai tác động sai bù nhau bị lọt | Đối chiếu lượng cấp/dùng/nhả và từng giao dịch nguồn |

## Bài thực hành

Mỗi bài dưới đây có dữ kiện riêng. Không lấy số dư của bài trước làm đầu vào bài sau.

### Bài 1. Giữ được một phần rồi thất bại

Một mã hàng tại kho A có vật lý 9, không được bán 1, dự phòng 1 và quyền của nhu cầu khác 2. PI-X yêu cầu 4 chiếc ở A; luồng xử lý cấp từng phần và mới cấp thành công một quyền 3 chiếc thì điều kiện vùng giao bắt buộc bị xác minh không đạt. Quyết định từ chối cuối có hiệu lực, không cấp tiếp chiếc còn lại. Không có xuất, điều chỉnh hoặc nhu cầu mới. Kho B không có quyền thuộc PI-X.

Yêu cầu đầu ra:

- Tính khả dụng trước giữ, sau cấp 3 và sau giải phóng đúng.
- Nêu lượng phải nhả và lượng không được nhả.
- Viết một tiêu chí phát hiện việc cộng sai vào vật lý hoặc nhả cả 4 chiếc.

<details>
<summary>Tự đối chiếu bài 1</summary>

Khả dụng đầu là `9 - 1 - 1 - 2 = 5`; sau giữ 3 còn 2. Lượng phải nhả là 3 vì chỉ 3 đã được cấp thành công. Sau nhả, khả dụng là 5 và vật lý vẫn 9. Chiếc thứ tư trong yêu cầu chưa được giữ nên không tạo quyền trả lại; B không phát sinh một lần nhả giả.

Một tiêu chí: cho trước G = 3, U = 0 và từ chối cuối, khi hoàn tất khôi phục thì quyền PI còn 0, nhả lũy kế 3, khả dụng 5 và vật lý 9. Kết quả khả dụng 6 hoặc vật lý 12 đều không đạt, dù giao diện cho rằng đã khôi phục đủ.

</details>

### Bài 2. Phản hồi nhả mất và một khách mới giữ hàng

Kho B có vật lý 6, không được bán 1, dự phòng 1 và các quyền khác 2. PI-Y giữ 2, rồi bị từ chối cuối. Nguồn đã nhả đúng 2 nhưng phía điều phối mất phản hồi. Sau đó N-2 giữ mới 1. Không có biến động khác.

Yêu cầu đầu ra:

- Tính khả dụng đầu, sau giữ PI-Y và cuối ca.
- Chỉ ra vì sao số cuối không cần bằng số đầu.
- Xác định kết quả mong đợi khi gửi lại yêu cầu nhả PI-Y.

<details>
<summary>Tự đối chiếu bài 2</summary>

Khả dụng đầu là `6 - 1 - 1 - 2 = 2`. PI-Y giữ 2 thì còn 0. Nguồn nhả 2 làm còn 2; N-2 giữ 1 nên cuối còn 1. Vật lý vẫn 6, quyền khác cuối là 3, PI-Y còn hiệu lực 0 và đã nhả 2.

Số cuối ít hơn số đầu 1 do một nhu cầu mới hợp lệ. Gửi lại cùng nghĩa vụ PI-Y chỉ trả lại kết quả đã nhả 2, không nhả thêm 2 và không xóa N-2. Trước khi đọc lại nguồn, điều phối chỉ được giữ kết quả phần PI-Y là chưa rõ, không tự coi timeout là chưa nhả.

</details>

### Bài 3. Màn hình lỗi nhưng đơn đã được nhận

Một giỏ có 2 áo đơn giá 300.000 và 1 bình 200.000, giảm hàng 10% phân bổ 60.000 cho áo và 20.000 cho bình, phí giao 30.000. Nguồn đã giữ đủ, khoản thu 750.000 thành công, quyết định chấp nhận đơn O-Z có hiệu lực. Chỉ phản hồi về điện thoại bị mất. Khách gửi lại cùng PI và bản xác nhận, nhân viên đồng thời đề nghị “nhả tồn vì đặt hàng lỗi”.

Yêu cầu đầu ra:

- Chọn nhánh phục hồi và nêu tác động nào bị cấm.
- Nêu số đơn, lượng còn được cam kết và tổng thu sau gửi lại.
- Nếu sau này khách hủy đúng một áo chưa xuất theo một quyết định hủy riêng, xác định tiền hoàn theo chính sách giữ phân bổ gốc và phần quyền được giải phóng.

<details>
<summary>Tự đối chiếu bài 3</summary>

Đây là mất phản hồi sau chấp nhận, không phải một lần mua thất bại. Trả lại O-Z cho cùng PI và giữ quyền đúng cam kết. Không nhả 2 áo + 1 bình, không tạo đơn mới, không thu thêm 750.000 và không tạo khoản hoàn chỉ vì màn hình lỗi. Sau gửi lại vẫn một đơn, cam kết 3 đơn vị theo hai dòng và tổng thu thành công 750.000.

Nhánh hủy về sau là nghiệp vụ khác có quyền quyết định riêng. Mỗi áo sau giảm là 270.000 nên quyết định hủy một áo chưa xuất giải phóng đúng 1 áo từ quyền chưa sử dụng, tạo nghĩa vụ hoàn 270.000 nếu đủ điều kiện đã nêu. Không giải phóng bình hoặc áo còn lại. Sau khi hoàn thành công, thu ròng 480.000, gồm áo giữ lại 270.000 + bình 180.000 + phí 30.000. Trước khi có kết quả hoàn thành công, không báo thu ròng thực tế đã giảm.

</details>

### Bài 4. Hồ sơ thất bại có ba nghĩa vụ khác tiến độ

PI-W không được nhận và có quyết định từ chối cuối đã xác minh. Nguồn A cấp 2 đơn vị, nguồn B cấp 1; cả hai chưa xuất. A đã nhả 2 có bằng chứng. B đã nhận yêu cầu nhả nhưng chưa thể xác minh kết quả. Một lượt ưu đãi đang giữ đã được trả lại có bằng chứng. Có khoản thu 620.000 thành công; nghĩa vụ hoàn 620.000 đã được lập, lần thử hoàn đang chờ. Không cho phép tự chấp nhận lại cùng PI.

Yêu cầu đầu ra:

- Lập bảng trạng thái cho quyết định mua, A, B, ưu đãi và tiền.
- Đề xuất thông điệp nội bộ không cam kết vượt bằng chứng.
- Viết bốn tiêu chí kiểm chứng khi B được xác minh đã nhả, thông báo nhả lặp, tiền hoàn thành công và một thông báo thu cũ tới muộn.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Phần | Trạng thái có căn cứ hiện tại |
| :--- | :--- |
| Lần mua | Từ chối cuối, không chấp nhận lại cùng PI |
| A | Nghĩa vụ nhả hoàn tất: còn 0, đã nhả 2 |
| B | Chờ đối chiếu; không biết chắc còn giữ 1 hay đã nhả |
| Ưu đãi | Đã trả đúng 1 lượt; không còn giữ vì PI |
| Tiền | Thu thành công 620.000, hoàn đang chờ 620.000; chưa có tiền hoàn thành công |

Thông điệp nội bộ có thể là: “PI-W đã bị từ chối cuối. Đã xác minh nhả A2 và trả 1 lượt ưu đãi; B1 còn chờ kết quả tại nguồn. Khoản hoàn 620.000 đang xử lý theo khoản thu gốc; chưa được đóng hồ sơ toàn diện.”

Bốn tiêu chí mẫu:

1. Cho trước nguồn B xác nhận quyền còn 0 và đã nhả 1, khi đối chiếu PI-W thì tổng tồn khôi phục được xác minh 3/3; vật lý không tăng bởi thao tác nhả.
2. Cho trước B đã nhả, khi nhận lại cùng kết quả hoặc gửi lại cùng nghĩa vụ thì đã nhả vẫn 1 tại B, không tăng thêm khả dụng do PI-W.
3. Cho trước lần hoàn đang chờ, khi nguồn tiền xác nhận thành công 620.000 thì hoàn thành công là 620.000, pending 0, thu ròng 0; không tạo nghĩa vụ hoàn thứ hai.
4. Cho trước cùng khoản thu 620.000 đã được ghi nhận, khi thông báo thu cũ tới lại thì tổng thu vẫn 620.000, không chấp nhận lại PI-W và không giữ thêm hàng.

Đóng cửa tồn không cần giả vờ tiền đã hoàn. Đóng hồ sơ toàn diện chỉ sau khi mọi nghĩa vụ liên quan đều có kết quả phù hợp và không còn phần chưa rõ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một số tham chiếu tiếp nhận không chứng minh đã có đơn được chấp nhận và cũng không chứng minh chưa có tác động giữ?
2. Vì sao công thức `G = A + U + R` phải được mở rộng khi có chuyển quyền hợp lệ sang cam kết khác?
3. Một nguồn có khả dụng cuối bằng khả dụng đầu có đủ để chốt ca khôi phục không? Cần thêm bằng chứng nào?
4. Khi nguồn đã nhả nhưng màn hình chưa cập nhật, vì sao gửi thêm một lệnh nhả độc lập không phải cách sửa giao diện?
5. Vì sao trả quyền ưu đãi phải phân biệt lượt đang giữ với lượt đã sử dụng và chủ thể của từng lượt?
6. Nghĩa vụ tồn đã hoàn tất nhưng hoàn tiền thất bại cuối cùng thì có phải mở lại giữ hàng hoặc đóng toàn bộ hồ sơ không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã tiếp nhận chỉ định danh hồ sơ của yêu cầu. Cam kết cần quyết định chấp nhận có hiệu lực; quyền giữ cần bằng chứng cấp tại nguồn. Luồng có thể giữ trước rồi từ chối, hoặc đã chấp nhận nhưng mất phản hồi, nên phải tra cả hai loại bằng chứng.
2. Phương trình đơn giản giả định không có lượng chuyển ra. Khi chuyển hợp lệ, phần đó không còn là A ở quyền tạm nhưng chưa phải U hay R; cần thêm lượng chuyển và tham chiếu đích để bảo toàn G. Nếu không, bộ dọn có thể coi phần đã thuộc đơn là quyền chưa được xử lý rồi nhả sai.
3. Chưa đủ. Một lần nhả thừa và một giữ mới có thể bù nhau về số cuối. Cần lượng cấp, lượng còn hiệu lực, lượng nhả từng nghĩa vụ, lịch sử từng tác động và những biến động độc lập tại đúng nguồn, cùng vật lý không đổi nếu không có nhập/xuất.
4. Đó là độ trễ hoặc lỗi bản tổng hợp, không phải quyền chưa được nhả. Lệnh mới có thể tạo tác động trùng hoặc trả quyền của nhu cầu khác. Cần sửa/đối chiếu bản tổng hợp từ bằng chứng nguồn và giữ nguyên kết quả nghĩa vụ đã hoàn tất.
5. Trả một lượt giữ làm giảm phần đang bị chiếm bởi PI, không cho phép giảm số đã dùng của khách khác. Lượt đã sử dụng cần chính sách hoàn quyền riêng nếu có; chỉ chung mã chương trình không đủ để chọn đúng sổ, trạng thái và chủ thể cần điều chỉnh.
6. Không làm cả hai. Quyền hàng đã nhả không tự sống lại khi hoàn thất bại; nghĩa vụ tiền vẫn còn mở theo khoản thu gốc và cần phương án xử lý có thẩm quyền. Cửa tồn có thể giữ kết luận hoàn tất, nhưng hồ sơ toàn diện chưa đóng cho đến khi nghĩa vụ tiền được giải quyết có bằng chứng.

</details>

## Checklist nghiệm thu

- [ ] Xác minh quyết định cuối của đúng PI và bản xác nhận; có ca phân biệt mất phản hồi sau chấp nhận với từ chối thật.
- [ ] Liệt kê từng quyền đã cấp, dòng, nguồn, đơn vị tính và phiên; quyền chưa rõ không bị ghi thành chưa từng cấp.
- [ ] Chọn đúng lớp chiếm nguồn khi có quyền cha/con; không cộng lượng nhả của cả cha lẫn con cho cùng phần nhu cầu.
- [ ] Đối chiếu lượng cấp, còn hiệu lực, đã dùng, đã nhả và lượng chuyển nếu có; mọi phần đều có căn cứ, không âm hoặc vượt quyền.
- [ ] Chứng minh thao tác nhả không làm tăng tồn vật lý, không chuyển chất lượng và không xóa dự phòng.
- [ ] Tính số kỳ vọng theo từng nguồn, tách giữ mới và điều chỉnh độc lập; không ép khả dụng cuối quay về mức đầu.
- [ ] Có ca mất phản hồi giữ/nhả; kết luận dựa trên kết quả tại nguồn và cùng nghĩa vụ, không dựa riêng vào timeout.
- [ ] Kiểm gửi lại và hai bộ xử lý đồng thời không làm lượng nhả lũy kế tăng lần hai hoặc làm quyền đã nhả sống lại.
- [ ] Kiểm công việc dùng hạn/phiên cũ không nhả quyền đã gia hạn hoặc chuyển hợp lệ sang đơn được chấp nhận.
- [ ] Đối chiếu riêng lượt giữ, sử dụng và trả ưu đãi; khoản thu/hoàn có nguồn gốc, số tiền và trạng thái độc lập với hàng.
- [ ] Có kết quả đúng cho tiền tới muộn, hoàn đang chờ/thất bại và vật lý đã xuất trái giả định; không tự tái chấp nhận PI bị từ chối.
- [ ] Bản bàn giao chỉ chốt từng cửa khi đủ bằng chứng; phần quá hạn/chưa rõ có người xử lý, quyền truy cập và dữ liệu tối thiểu cần thiết.

## 12. Kết luận bàn giao cho vận hành và đội nghiệm thu

Một ca khôi phục tồn đạt không chỉ cho ra một số khả dụng có vẻ hợp lý. Nó chứng minh được **vì sao được nhả, nhả quyền nào, lượng nào, về nguồn nào và tại sao không được tác động lần nữa**.

Trước khi ký kết quả, người nghiệm thu cần chỉ được đường đối chiếu sau:

- Từ nhãn thất bại về quyết định từ chối cuối của đúng lần xác nhận mua.
- Từ quyết định đó về các đoạn quyền đã cấp và phần còn phải xử lý.
- Từ kết quả nhả về số dư nguồn, giữ nguyên các nhu cầu mới và các điều chỉnh độc lập.
- Từ mọi lần gửi lại về cùng một kết quả nghiệp vụ, không nhân thêm hàng hoặc tiền.
- Từ tiền thu muộn, lượt mã và việc giải phóng hàng về ba nghĩa vụ được theo dõi riêng.

Nếu một mắt xích thiếu, kết luận phải nói đúng phần còn chờ, không dùng một thao tác cộng tồn để che lỗ hổng bằng chứng. Đó là cách bảo vệ đồng thời khả năng bán tiếp của nhà bán, quyền của khách đã được cam kết và sự chính xác của từng khoản thu–hoàn.

## Tài liệu tham khảo

1. [Adobe Commerce — Source algorithms and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/selection-reservations): Tra sự phân biệt giữa số lượng có thể bán, quyền dự trữ và khấu trừ nguồn khi xử lý giao; dùng để đối chiếu mô hình tồn cụ thể, không áp đặt kiến trúc của một sản phẩm lên mọi nhà bán.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách nhận diện yêu cầu gửi lại và khác biệt hành vi theo phiên bản API; hợp đồng nghiệm thu của nhà bán vẫn phải bảo vệ riêng tác động đơn, hàng, mã và tiền, không lấy thời hạn khóa của nhà cung cấp thay cho lịch sử nghĩa vụ.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn theo khoản thu gốc, trạng thái hoàn và giới hạn số đã hoàn; dùng để tách khởi tạo/đang chờ với kết quả tiền thành công, không suy tiền đã xong từ việc tồn đã được nhả.
