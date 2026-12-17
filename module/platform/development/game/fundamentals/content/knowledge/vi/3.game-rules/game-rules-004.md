# Thiết kế tài nguyên, chi phí, phần thưởng và hình phạt

> **Trọng tâm bài học:** tài nguyên tạo ra giới hạn để người chơi phải chọn, còn chi phí, phần thưởng và hình phạt làm thay đổi những khả năng lựa chọn ấy. **Nguyên tắc cốt lõi:** khi đặc tả một thay đổi, hãy nói rõ điều kiện phát sinh, số lượng thực sự thay đổi, thời điểm ghi nhận và cách người chơi biết hệ quả; một hiệu ứng thu thập đẹp chưa chứng minh số dư đã đúng.

## Mục tiêu học tập

- Phân biệt số dư tài nguyên, luồng vào/ra, chi phí hành động, phần thưởng và hình phạt.
- Viết quy tắc thay đổi tài nguyên có đơn vị, giới hạn và điều kiện áp dụng rõ ràng.
- Phân tích một chuỗi hành động để kiểm tra khả năng hoàn thành, đánh đổi và tình huống cạn tài nguyên.
- Hiện thực hóa một lõi luật nhỏ trong đó phần thưởng chỉ được nhận một lần và giao dịch bị từ chối không làm đổi số dư.
- Dùng dấu vết thay đổi thực tế để tìm lỗi, thay vì suy ra kết quả từ hình ảnh hoặc thông báo.

## 1. Tài nguyên có giá trị vì nó tác động tới khả năng hành động

Trong thiết kế game, tài nguyên là thứ được theo dõi và có thể giới hạn, tiêu dùng, tích lũy, trao đổi hoặc phân bổ để phục vụ luật chơi. Nó có thể là năng lượng, vật liệu, đạn trong một trò chơi hư cấu, số lượt, chỗ trống trong túi, thời gian còn lại hoặc quyền sử dụng một khả năng. Không phải mọi con số trên màn hình đều cần là tài nguyên.

Ví dụ, `điểm thành tích = 200` có thể chỉ ghi nhận kết quả. Nếu không thể tiêu điểm và điểm không mở hoặc khóa hành động nào, đừng gọi nó là tiền mua đồ. Ngược lại, `xu = 5` cho phép mua một lần nghỉ với giá 2 xu là một số dư có tác động trực tiếp tới tập lựa chọn. Nếu một giá trị vừa dùng để xếp hạng vừa bị trừ khi mua đồ, người chơi có thể tránh chi tiêu vì sợ mất thành tích. Đó là một lựa chọn thiết kế cần được nói rõ, không phải tác dụng phụ vô tình của việc dùng chung biến.

### 1.1. Phân loại theo vai trò thay vì chỉ theo tên

| Loại giá trị | Ví dụ | Điều cần đặc tả |
| :--- | :--- | :--- |
| Tài nguyên tiêu hao | Năng lượng, vật liệu | Khi nào bị trừ, có hồi không, cạn thì điều gì xảy ra |
| Đơn vị trao đổi nội bộ | Xu dùng tại trạm nghỉ | Nguồn tạo, nơi tiêu, số dư tối thiểu, có chuyển cho người khác không |
| Sức chứa | 6 ô túi đồ | Một vật chiếm bao nhiêu chỗ, khi đầy thì từ chối hay thay thế |
| Quyền hoặc vật phẩm duy nhất | Ấn mở cổng | Nhận ở đâu, tiêu khi dùng hay giữ lại, phạm vi hiệu lực |
| Đại lượng tiến độ | 3/5 ngọn đèn đã bật | Điều kiện tăng, có giảm được không, có phải số liệu dẫn xuất không |
| Kết quả để so sánh | Điểm cuối màn | Tính khi nào, có bị thay đổi sau kết thúc không |

Một quyền duy nhất thường nên được biểu diễn bằng cờ hoặc tập định danh thay vì số lượng tiền. `hasSeal: true` diễn đạt rõ người chơi có ấn mở cổng; cộng `seal += 1` mỗi lần đi ngang nơi nhặt có thể tạo ra vật phẩm không có nghĩa trong thiết kế.

### 1.2. Đơn vị và phạm vi tồn tại phải đi cùng con số

Một đặc tả tài nguyên tối thiểu cần trả lời:

1. **Đơn vị:** điểm năng lượng, xu, lượt hay giây? Có cho số lẻ không?
2. **Phạm vi:** thuộc người chơi, đội, màn, phiên hay tài khoản?
3. **Giá trị ban đầu và miền hợp lệ:** bắt đầu 5, tối thiểu 0, tối đa 8 chẳng hạn.
4. **Nguồn vào và luồng ra:** nhận qua sự kiện nào, tiêu vào hành động nào?
5. **Cách khôi phục:** tự hồi, mua, nhặt, bắt đầu lại hay không hồi?
6. **Tính bền vững:** khi thua, đổi màn, ngắt ứng dụng thì phần nào được giữ?

Trong nguyên mẫu một màn, có thể chốt mọi số dư đặt lại khi bắt đầu phiên mới. Không suy rộng quy tắc này thành việc được phép xóa tiến trình tài khoản trong một game nhiều phiên. Bài này chỉ thiết kế tài nguyên hư cấu trong game, không có mua bằng tiền thật, giao dịch bên ngoài hoặc phần thưởng quy đổi.

## 2. Nhìn tài nguyên bằng số dư và luồng thay đổi

**Số dư** cho biết đang có bao nhiêu ở một thời điểm. **Luồng** mô tả lượng vào hoặc ra theo một sự kiện hay khoảng thời gian. “Người chơi có 6 xu” và “người chơi kiếm 6 xu mỗi màn” là hai thông tin khác nhau.

Với một bước xử lý đã chốt, có thể ghi:

```text
số_dư_sau = số_dư_trước + nhận_thực_tế - tiêu_thực_tế - mất_thực_tế
```

Các hạng phải có cùng đơn vị. Không cộng “3 xu” với “2 năng lượng” để ra “5 tài nguyên”. Khi một hành động đổi 2 xu lấy tối đa 3 năng lượng, cần hai dòng thay đổi liên kết với nhau, không phải một phép cộng chung.

Theo cách mô hình hóa trong [Machinations: Framework basics](https://machinations.io/docs/framework-basics), có thể theo dõi nguồn tạo, nơi giữ, nơi tiêu và chỗ chuyển đổi để thấy luồng tài nguyên. Trong bài này ta dùng cách nhìn đó để đặt câu hỏi, không yêu cầu người học cài hay sử dụng công cụ Machinations.

```mermaid
flowchart LR
    A["Sự kiện thu thập hợp lệ"] --> B["Kho xu của người chơi"]
    B --> C["Trạm nghỉ: chi 2 xu"]
    C --> D["Kho năng lượng: hồi tối đa 3"]
    D --> E["Di chuyển: tiêu 1"]
    E --> F["Ô nguy hiểm: có thể mất thêm 1"]
    F --> G["Kiểm tra còn hành động hợp lệ"]
    G --> H["Tiếp tục hoặc chốt kết quả"]
    H --> A
```

Sơ đồ cần đi cùng điều kiện. Nó không có nghĩa đi một vòng là tự sinh thêm xu; ví dụ phía sau chỉ có hai kho nhặt được một lần trong phiên. Mũi tên quay về là người chơi có thể tiếp tục chuỗi hành động, không phải nguồn tài nguyên vô hạn.

### 2.1. Nguồn, kho, nơi tiêu và chuyển đổi

- **Nguồn tạo:** thêm một tài nguyên vào mô hình đang xét. Ví dụ, hoàn thành lần đầu một điểm thu thập tạo 2 xu.
- **Kho giữ:** lưu số dư hiện tại, có thể có sức chứa. `coins` là một kho; `energy` là kho có trần 8.
- **Nơi tiêu hoặc mất:** đưa tài nguyên ra khỏi mô hình. Xu dùng tại trạm nghỉ không chuyển tới một người chơi khác trong nguyên mẫu; nó bị loại khỏi số dư đang theo dõi.
- **Chuyển đổi:** tiêu loại này để nhận loại khác. Mua nghỉ liên kết việc trừ xu với hồi năng lượng trong cùng một quyết định đã chấp nhận.
- **Chuyển giao:** ở game nhiều người, đưa 2 xu từ A sang B không tự làm tổng xu của hai người tăng. Cần phân biệt với một nguồn mới.

Một vật phẩm đã nằm trong thế giới có thể là “kho trên mặt đất” thay vì nguồn tạo nếu mô hình theo dõi cả thế giới và người chơi. Với phạm vi chỉ theo dõi túi người chơi, nhặt nó là một luồng vào. Hãy nói rõ ranh giới mô hình trước khi bàn về bảo toàn hay lạm phát.

### 2.2. Trần và phần dư là luật, không chỉ là phép kẹp số

Giả sử sức chứa năng lượng là 8, gói hồi có lượng danh nghĩa 3:

```text
hồi_thực_tế = min(3, 8 - năng_lượng_trước)
```

Người đang có 7 chỉ nhận 1. Khi đó cần chốt có thu đủ giá không, thông báo ra sao và người chơi có thể hủy trước khi xác nhận không. Ba phương án đều có thể phù hợp trong những thiết kế khác nhau:

| Phương án | Người có 7/8 mua gói hồi 3 | Điều phải giải thích |
| :--- | :--- | :--- |
| Thu giá cố định, chấp nhận phần dư | Trừ đủ 2 xu, nhận 1 năng lượng | Hiển thị trước lượng hồi thực tế và xác nhận nếu cần |
| Không cho mua nếu bị lãng phí | Không đổi trạng thái | Lý do bị từ chối, có gói khác không |
| Thu giá theo lượng nhận | Ví dụ có bảng giá riêng cho 1 điểm | Quy tắc làm tròn và tránh lợi thế do chia giao dịch |

Không được vừa mô tả phương án đầu vừa hiện thực phương án thứ hai. Ở 8/8, nguyên mẫu trong bài từ chối mua vì không có lượng hồi nào; ở 7/8, nó thu đủ 2 xu và chỉ hồi 1, đã công khai trong luật.

## 3. Chi phí, phần thưởng và hình phạt có mục đích khác nhau

### 3.1. Chi phí đặt ra sự đánh đổi trước một hành động

Chi phí là điều người chơi phải trả khi thực hiện một hành động theo hợp đồng đã định: di chuyển tiêu 1 năng lượng, nâng cấp dùng 4 mảnh, xây công trình chiếm 2 ô. Nó giúp biến “có làm được không?” thành “có đáng dành tài nguyên cho việc này không?”.

Chi phí có thể gồm:

- Chi trực tiếp một số dư.
- Thời gian trong thế giới game hoặc số lượt phải chờ.
- Cơ hội bị bỏ qua khi chọn một nhánh.
- Sức chứa hoặc vị trí bị chiếm trong đội hình.

Không phải mọi chi phí đều nên gộp vào một giá quy đổi. Một hành động tốn ít xu nhưng làm lộ vị trí trong trò chơi có thể khác căn bản với hành động tốn nhiều xu mà an toàn. Nếu người chơi không biết sự đánh đổi quan trọng trước khi chọn, đó có thể là lỗi truyền đạt chứ chưa phải “độ khó hay”.

**Điều kiện không đủ chi phí:** với hành động mua có giá 2 xu, người có 1 xu bị từ chối; không trừ 1 rồi báo thiếu, không đẩy số dư xuống âm trừ khi luật nợ được thiết kế rõ. Đầu vào không hợp lệ cũng không được âm thầm thu phí thao tác.

### 3.2. Phần thưởng làm rõ hành vi hoặc kết quả được ghi nhận

Phần thưởng có thể trao tài nguyên, mở một khả năng, cung cấp thông tin mới hoặc phản hồi ghi nhận thành tích. Cần gắn nó với điều kiện cụ thể:

```text
Khi người chơi lần đầu vào ô 1 của phiên hiện tại,
và kho C1 chưa được đánh dấu đã nhận:
    cộng 2 xu và đánh dấu C1 đã nhận trong cùng bước xử lý.
```

“Cộng xu khi animation kết thúc” không tương đương. Nếu người chơi tắt hiệu ứng hoặc callback chạy hai lần, nền tảng của luật có thể thay đổi ngoài ý muốn. Nên xác nhận trạng thái và phát sự kiện kết quả trước; mỹ thuật, âm thanh và giao diện phản ứng theo sự kiện ấy.

Bốn câu hỏi quan trọng:

1. Ai nhận và phạm vi quyền nhận là gì?
2. Sự kiện nào chứng minh đã đủ điều kiện?
3. Một quyền được nhận mấy lần?
4. Phần nào của kết quả cần giữ để phát hiện việc nhận lại?

Với game trực tuyến, máy chủ có thể cần là nơi xác nhận quyền và số dư; một tập trong bộ nhớ máy khách không giải quyết được đồng thời, lưu trữ hay gửi lại qua nhiều phiên. Nguyên mẫu dưới đây chỉ chứng minh quy tắc cục bộ cho một phiên.

### 3.3. Hình phạt phải giúp người chơi hiểu và thử cách khác

Hình phạt là hệ quả bất lợi gắn với một tình huống theo luật: rơi xuống vực mất thời gian, đi vào vùng nguy hiểm mất năng lượng, thất bại quay về điểm đầu. Không nên dùng “hình phạt” như đánh giá phẩm chất của người chơi. Mục đích thiết kế thường là khiến lựa chọn có trọng lượng và làm rõ mối quan hệ nhân quả.

Cần ghi rõ:

- **Tín hiệu báo trước:** người chơi thấy bẫy hoặc biết quy tắc ở đâu?
- **Phạm vi tác động:** mất năng lượng, mất xu hay mất toàn bộ tiến trình?
- **Số lượng thực tế:** mất tối đa 1 khi chỉ còn 0,5 hay làm tròn thế nào?
- **Điểm khôi phục:** còn đường tiếp tục, thử lại hay phải kết thúc?
- **Điều kiện áp dụng lại:** mỗi lần va chạm, mỗi lần vào vùng hay một lần trong màn?

“Nhân vật đứng trong bẫy thì trừ mỗi khung hình” rất khác “trừ một lần khi bước vào ô bẫy”. Khi đổi tần số khung hình, quy tắc thứ nhất còn có thể thay đổi mức thiệt hại nếu không được thiết kế theo thời gian. Trong ví dụ rời rạc, bẫy chỉ tác động khi một bước di chuyển hợp lệ kết thúc ở ô 2, không liên quan tốc độ vẽ hình.

### 3.4. Một số dư có thể chịu cả chi phí lẫn hình phạt

Ở ví dụ sau, bước vào ô nguy hiểm tiêu 1 năng lượng để di chuyển rồi mất thêm tối đa 1 do bẫy. Hai dòng cần tách để người chơi và người thiết kế hiểu vì sao mất 2. Nếu chỉ còn 1 năng lượng, bước đi vẫn được thực hiện, chi phí dùng hết 1, bẫy không thể trừ thêm và người chơi kết thúc thua tại đó. Đây là luật công khai của bài, không phải một quy tắc bắt buộc cho mọi game.

Có thể chọn thiết kế khác: yêu cầu đủ cả 2 điểm trước khi cho bước vào ô nguy hiểm. Khi đó phải đổi hợp đồng hành động, thông báo từ chối và kiểm tra khả năng bị kẹt. Không gọi hai thiết kế này là cùng một quy tắc rồi chỉ thay câu lệnh trong mã.

## 4. Kiểm tra động lực của cả hệ thống

### 4.1. Có đủ đường kiếm và chỗ tiêu chưa?

Nếu phần thưởng vào liên tục nhưng không có nhu cầu tiêu phù hợp, người chơi có thể tích lũy nhiều hơn mức tạo lựa chọn. Ngược lại, chi phí tăng trong khi nguồn nhận không theo kịp có thể chặn tiến trình. Không có quy luật “thu bằng chi là cân bằng”: một game muốn tích lũy để chuẩn bị cho thử thách cuối, trong khi game khác muốn tài nguyên lên xuống quanh một khoảng hẹp.

Hãy bắt đầu bằng chuỗi hành động điển hình và câu hỏi:

- Người mới có đủ tài nguyên để thử cơ chế chính không?
- Một sai lầm sớm có khiến mọi bước sau chỉ còn là chờ thua?
- Người đang dẫn trước có được thêm sức kiếm tài nguyên và tiếp tục dẫn xa hơn không?
- Có hành động lặp lại nào tạo lợi nhuận mà không còn quyết định hay rủi ro?
- Khi đạt trần, phần thưởng dư biến mất, chuyển loại hay được giữ chờ?

Nếu một vòng cho 3 xu nhưng chỉ tốn 2 xu và có thể lặp vô hạn trong điều kiện không đổi, đó là nguồn lợi vô hạn trong mô hình ấy. Nó có thể là hành vi chủ đích của game tăng trưởng; nếu trái mục tiêu nguyên mẫu, phải thay nguồn thưởng, điều kiện lặp hoặc chi phí. Đừng chỉ thêm một con số phạt không liên quan.

### 4.2. Phần thưởng có khuyến khích sai mục tiêu không?

Muốn người chơi giải đố nhưng lại trả thưởng chủ yếu theo số vật bị phá, nhóm có thể khiến họ bỏ qua lời giải và đi phá mọi thứ. Muốn khuyến khích thử hướng đi mới nhưng phạt mất toàn bộ tiến trình cho mỗi lần thử có thể tạo hành vi tránh khám phá. Đây là giả thuyết cần quan sát khi chơi thử, không thể khẳng định chỉ từ bảng số.

Một số cách đối chiếu:

| Ý định thiết kế | Hành vi có thể xuất hiện | Cần quan sát |
| :--- | :--- | :--- |
| Dành xu để giữ biên an toàn | Người chơi ôm xu vì tưởng đó là điểm thành tích | Họ có hiểu xu là công cụ hỗ trợ không? |
| Thưởng kho một lần để khuyến khích đi tiếp | Người chơi quay lại kho đã mở nhiều lần | Họ có nhận biết trạng thái đã nhận không? |
| Bẫy khiến người chơi đọc đường | Người chơi nhận thiệt hại mà không hiểu nguồn | Tín hiệu bẫy xuất hiện trước hay sau bước chọn? |
| Cho phép thắng với năng lượng vừa cạn | Người chơi tưởng kết quả là lỗi | Màn hình kết thúc có giải thích thứ tự luật không? |

Không kết luận “giá 2 xu là tốt” chỉ vì có một đường thắng. Tính khả thi là gate kỹ thuật; độ rõ, mức căng thẳng và cảm giác công bằng cần phiên chơi thử phù hợp.

## 5. Ví dụ hoàn chỉnh: lõi tài nguyên cho màn “Trạm Ánh Sáng”

Đây là tình huống dạy học tự xây dựng, không mô phỏng nền kinh tế có tiền thật. Sản phẩm đầu ra là **lõi luật JavaScript tự chứa**, chạy trong Node để kiểm tra quy tắc. Nó chưa có cửa sổ game, đồ họa, âm thanh, lưu tài khoản hoặc mạng.

### 5.1. Bối cảnh và dữ kiện

Người chơi cần đi từ ô 0 tới cổng ở ô 4 và có ấn nhặt tại ô 3. Mỗi bước sang trái hoặc phải một ô tiêu hao năng lượng. Các số là tham số cố định cho bài, không phải số liệu đã được cân bằng bằng nghiên cứu người chơi.

```text
Ô:          0          1          2          3          4
Nội dung:   Xuất phát  Kho C1     Bẫy       Kho C3     Cổng
                       Trạm nghỉ           Trạm nghỉ
```

| Thành phần | Quy tắc |
| :--- | :--- |
| Năng lượng | Số nguyên, bắt đầu 5, giới hạn 0–8 |
| Xu | Số nguyên không âm, bắt đầu 0 |
| Di chuyển | Sang ô liền kề trong 0–4; cần ít nhất 1 năng lượng; chi 1 |
| Bẫy ô 2 | Sau mỗi lần bước vào ô 2, mất thêm tối đa 1 năng lượng; không âm |
| Kho C1 ở ô 1 | Nhận 2 xu đúng một lần trong phiên |
| Kho C3 ở ô 3 | Nhận 3 xu và ấn đúng một lần trong phiên |
| Trạm nghỉ ở ô 1 và 3 | Chi 2 xu, hồi tối đa 3 năng lượng, không vượt 8 |
| Mua khi đã đầy | Từ chối, không trừ xu |
| Mua khi gần đầy | Thu đủ 2 xu, chỉ hồi phần còn thiếu; phải hiển thị lượng hồi này |
| Thắng | Có ấn và tới ô 4, kể cả năng lượng vừa về 0 |
| Thua | Không thắng, năng lượng bằng 0 và không thể mua hồi tại vị trí hiện tại |
| Năng lượng 0 ở trạm có ít nhất 2 xu | Chưa thua; còn quyền mua hồi |
| Đầu vào sai hoặc trùng mã lệnh đã chấp nhận | Không đổi trạng thái, không mất phí |
| Sau kết thúc | Từ chối mọi hành động; chơi lại tạo trạng thái phiên mới |

Thứ tự trong một bước di chuyển: kiểm tra đầu vào → kiểm tra phiên và quyền thực hiện → chi phí di chuyển → cập nhật vị trí → tổn thất bẫy → nhận kho chưa nhận → xét thắng → xét khả năng khôi phục và thua → phát kết quả. Cùng tới cổng với 0 năng lượng vẫn thắng vì điều kiện thắng được đánh giá trước điều kiện thua.

### 5.2. Mã JavaScript đầy đủ

Lưu đoạn dưới thành một tệp `.js` để tự chạy bằng Node. Phần `assert` dùng để dừng ngay khi kết quả khác đặc tả; nó không thay thế chơi thử giao diện.

```javascript
"use strict";

const CAP = 8;
const REST_PRICE = 2;
const REST_GAIN = 3;
const CAMPS = new Set([1, 3]);
const CACHES = new Map([[1, 2], [3, 3]]);

function initialState() {
  return {
    position: 0,
    energy: 5,
    coins: 0,
    hasSeal: false,
    claimed: [],
    acceptedIds: [],
    phase: "playing"
  };
}

function checkState(s) {
  if (!Number.isInteger(s.position) || s.position < 0 || s.position > 4 ||
      !Number.isInteger(s.energy) || s.energy < 0 || s.energy > CAP ||
      !Number.isInteger(s.coins) || s.coins < 0 ||
      typeof s.hasSeal !== "boolean" ||
      !Array.isArray(s.claimed) || !Array.isArray(s.acceptedIds) ||
      new Set(s.claimed).size !== s.claimed.length ||
      new Set(s.acceptedIds).size !== s.acceptedIds.length ||
      !["playing", "won", "lost"].includes(s.phase)) {
    throw new Error("Trạng thái ngoài miền hợp lệ");
  }
}

function resolve(state, command) {
  checkState(state);
  const reject = reason => ({
    ok: false, state, reason, events: []
  });

  if (!command || typeof command.id !== "string" || !command.id.trim()) {
    return reject("INVALID_COMMAND_ID");
  }
  if (state.acceptedIds.includes(command.id)) return reject("DUPLICATE");
  if (state.phase !== "playing") return reject("FINISHED");

  const next = {
    ...state,
    claimed: [...state.claimed],
    acceptedIds: [...state.acceptedIds]
  };
  const events = [];

  if (command.type === "move") {
    if (command.direction !== -1 && command.direction !== 1) {
      return reject("INVALID_DIRECTION");
    }
    const target = state.position + command.direction;
    if (target < 0 || target > 4) return reject("OUT_OF_BOUNDS");
    if (state.energy < 1) return reject("NO_MOVE_ENERGY");

    next.energy -= 1;
    next.position = target;
    events.push({ type: "MovePaid", energySpent: 1, target });

    if (target === 2) {
      const actualLoss = Math.min(1, next.energy);
      next.energy -= actualLoss;
      events.push({ type: "TrapApplied", nominalLoss: 1, actualLoss });
    }

    const cacheId = `C${target}`;
    if (CACHES.has(target) && !next.claimed.includes(cacheId)) {
      const coinsGained = CACHES.get(target);
      next.coins += coinsGained;
      next.claimed.push(cacheId);
      if (target === 3) next.hasSeal = true;
      events.push({ type: "CacheClaimed", cacheId, coinsGained });
    }
  } else if (command.type === "rest") {
    if (!CAMPS.has(state.position)) return reject("NOT_AT_CAMP");
    if (state.energy === CAP) return reject("ENERGY_FULL");
    if (state.coins < REST_PRICE) return reject("NOT_ENOUGH_COINS");

    const actualGain = Math.min(REST_GAIN, CAP - state.energy);
    next.coins -= REST_PRICE;
    next.energy += actualGain;
    events.push({
      type: "RestPurchased", coinsSpent: REST_PRICE,
      nominalGain: REST_GAIN, actualGain
    });
  } else {
    return reject("UNKNOWN_ACTION");
  }

  next.acceptedIds.push(command.id);
  const canRecover = CAMPS.has(next.position) &&
    next.coins >= REST_PRICE && next.energy < CAP;

  if (next.position === 4 && next.hasSeal) next.phase = "won";
  else if (next.energy === 0 && !canRecover) next.phase = "lost";

  if (next.phase !== "playing") {
    events.push({ type: "SessionEnded", result: next.phase });
  }
  checkState(next);
  return { ok: true, state: next, reason: null, events };
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function play(commands) {
  let state = initialState();
  const trace = [];
  for (const command of commands) {
    const result = resolve(state, command);
    assert(result.ok, `${command.id}: ${result.reason}`);
    state = result.state;
    trace.push({
      id: command.id, position: state.position,
      energy: state.energy, coins: state.coins,
      hasSeal: state.hasSeal, phase: state.phase,
      events: result.events
    });
  }
  return { state, trace };
}

const direct = play([1, 2, 3, 4].map(i => ({
  id: `direct-${i}`, type: "move", direction: 1
})));
assert(direct.state.phase === "won", "Đường trực tiếp phải thắng");
assert(direct.state.energy === 0 && direct.state.coins === 5,
  "Đường trực tiếp kết thúc với 0 năng lượng và 5 xu");

const withRest = play([
  { id: "safe-1", type: "move", direction: 1 },
  { id: "safe-2", type: "rest" },
  { id: "safe-3", type: "move", direction: 1 },
  { id: "safe-4", type: "move", direction: 1 },
  { id: "safe-5", type: "move", direction: 1 }
]);
assert(withRest.state.phase === "won", "Đường có nghỉ phải thắng");
assert(withRest.state.energy === 3 && withRest.state.coins === 3,
  "Mua nghỉ đổi 2 xu lấy 3 năng lượng thực tế trên đường này");

const once = resolve(initialState(), {
  id: "once", type: "move", direction: 1
}).state;
const repeated = resolve(once, {
  id: "once", type: "move", direction: 1
});
assert(!repeated.ok && repeated.reason === "DUPLICATE",
  "Mã lệnh đã chấp nhận không được áp dụng lại");

const loop = play([
  { id: "loop-1", type: "move", direction: 1 },
  { id: "loop-2", type: "move", direction: -1 },
  { id: "loop-3", type: "move", direction: 1 },
  { id: "loop-4", type: "move", direction: 1 }
]);
assert(loop.state.coins === 2, "Quay lại kho C1 không tạo thêm xu");
assert(loop.state.phase === "lost" && loop.state.energy === 0,
  "Vòng đi thừa làm cạn năng lượng ngoài trạm");

const afterEnd = resolve(direct.state, {
  id: "late", type: "rest"
});
assert(!afterEnd.ok && afterEnd.reason === "FINISHED",
  "Không thay đổi tài nguyên sau kết thúc");
assert(afterEnd.state === direct.state,
  "Lệnh bị từ chối phải giữ trạng thái gốc");

console.table(direct.trace.map(({ events, ...row }) => row));
console.table(withRest.trace.map(({ events, ...row }) => row));
console.log("PASS: luật tài nguyên của Trạm Ánh Sáng");
```

### 5.3. Dấu vết của hai lựa chọn hợp lệ

Đường trực tiếp không mua nghỉ:

| Bước | Vị trí | Năng lượng | Xu | Ấn | Kết quả đáng chú ý |
| :--- | ---: | ---: | ---: | :---: | :--- |
| Bắt đầu | 0 | 5 | 0 | Chưa | Sẵn sàng |
| Sang phải | 1 | 4 | 2 | Chưa | C1 được ghi đã nhận |
| Sang phải | 2 | 2 | 2 | Chưa | Chi 1 để đi, mất 1 do bẫy |
| Sang phải | 3 | 1 | 5 | Có | Nhận C3 và ấn |
| Sang phải | 4 | 0 | 5 | Có | Thắng trước khi xét cạn năng lượng |

Đường mua nghỉ tại ô 1:

| Bước | Vị trí | Năng lượng | Xu | Ấn | Kết quả đáng chú ý |
| :--- | ---: | ---: | ---: | :---: | :--- |
| Bắt đầu | 0 | 5 | 0 | Chưa | Sẵn sàng |
| Sang phải | 1 | 4 | 2 | Chưa | Nhận C1 |
| Mua nghỉ | 1 | 7 | 0 | Chưa | Chi 2 xu, hồi 3 năng lượng |
| Sang phải | 2 | 5 | 0 | Chưa | Chi phí và bẫy vẫn được áp dụng |
| Sang phải | 3 | 4 | 3 | Có | Nhận C3 |
| Sang phải | 4 | 3 | 3 | Có | Thắng, giữ biên năng lượng lớn hơn |

Nếu chỉ xét số xu cuối màn, đường đầu có lợi hơn. Nếu nhóm đang kiểm chứng cách người chơi dành tài nguyên cho biên an toàn khi còn dễ đi sai, đường có nghỉ cung cấp một lựa chọn khác. Màn minh họa quá nhỏ để chứng minh hai lựa chọn này hấp dẫn với mọi người; cần cho người thử biết xu cuối màn có ý nghĩa gì trước khi diễn giải hành vi tiết kiệm.

### 5.4. Vì sao tổ chức luật theo cách này?

**Tách kho đã nhận khỏi số dư xu.** Người chơi có thể tiêu hết 2 xu, nhưng điều đó không làm C1 trở lại chưa nhận. `claimed` giữ quyền đã sử dụng; `coins` giữ lượng còn lại. Dùng `coins === 0` để suy ra chưa nhận thưởng sẽ tạo nguồn xu lặp vô hạn sau khi chi tiêu.

**Một bước tạo kết quả hoàn chỉnh trước khi trình bày.** `resolve` trả về trạng thái mới và sự kiện của chính bước đó. Giao diện có thể hiện “di chuyển −1, bẫy −1” nhưng không tự trừ thêm một lần. Với giao dịch mua nghỉ, xu và năng lượng cùng đổi trong một kết quả; không có trạng thái công khai “đã mất xu nhưng chưa hồi” do chờ animation.

**Tính lượng thực tế sau khi xét trần hoặc sàn.** Bẫy có lượng danh nghĩa 1 nhưng lượng mất thực tế có thể là 0. Gói nghỉ danh nghĩa 3 nhưng tại 7/8 chỉ hồi 1. Bảng đối soát dùng số thực tế, còn giao diện nên cho biết cả chính sách danh nghĩa lẫn kết quả đã áp dụng.

**Xét khả năng phục hồi trước khi kết luận thua.** Người chơi hết năng lượng tại trạm với đủ xu vẫn có hành động hợp lệ là nghỉ. Nếu kết luận thua chỉ từ `energy === 0`, cơ chế hồi phục có thể tồn tại trong dữ liệu nhưng không dùng được đúng lúc cần nhất.

**Phân biệt chống nhận lại thưởng với chống áp dụng lại lệnh.** `claimed` bảo vệ kho đã nhận dù người chơi quay lại bằng một lệnh mới. `acceptedIds` bảo vệ việc gửi lại cùng mã lệnh đã xử lý trong phiên. Hai việc không thay thế nhau. Tập mã lệnh hiện tại chỉ sống trong bộ nhớ và tăng theo số lệnh được chấp nhận; khi triển khai phiên dài hoặc trực tuyến phải thiết kế phạm vi mã, giới hạn bộ nhớ và lưu trữ phù hợp.

### 5.5. Một nhánh thất bại và một nhánh có đường khôi phục

Chuỗi `phải → trái → phải → phải` từ đầu đưa người chơi qua các trạng thái:

```text
(ô 0, E=5, xu=0)
→ (ô 1, E=4, xu=2)
→ (ô 0, E=3, xu=2)
→ (ô 1, E=2, xu=2; không nhận lại C1)
→ (ô 2, E=0, xu=2; thua vì không ở trạm)
```

Ngược lại, xét một trạng thái kiểm thử ở ô 2 với 1 năng lượng, chưa nhận C3. Bước sang ô 3 tiêu hết năng lượng nhưng nhận 3 xu và ấn. Vì ô 3 là trạm, người chơi được giữ `playing` rồi mua nghỉ để hồi 3. Đây là một fixture hợp lệ để kiểm tra nhánh luật; không cần khẳng định mọi fixture đều phát sinh từ cùng đường mẫu.

Nếu một đối tượng tiếp tục gửi callback sau khi đã thắng, `phase` chặn việc mua hoặc di chuyển. Nếu chỉ khóa nút mà lõi luật không kiểm tra pha, đầu vào cũ trong hàng đợi vẫn có thể làm đổi kết quả cuối.

## 6. Kiểm chứng bằng hợp đồng và bảng đối soát

### 6.1. Bất biến cần giữ sau mỗi hành động đã chấp nhận

Bất biến là điều luôn phải đúng trong phạm vi trạng thái đã chốt:

- Năng lượng là số nguyên trong 0–8; xu là số nguyên không âm.
- Kho C1/C3 không xuất hiện lặp trong `claimed`.
- Lệnh bị từ chối không làm đổi số dư hoặc quyền đã nhận.
- Cùng mã lệnh đã chấp nhận không được thu phí hoặc phát thưởng lại.
- Một trạng thái đã thắng hoặc thua không trở về đang chơi do đầu vào muộn.
- Xu mới chỉ xuất hiện từ kho chưa nhận; việc nghỉ không tự tạo xu.

`checkState` trong mã kiểm tra một phần miền dữ liệu và tính duy nhất. Nó không chứng minh mọi quy tắc lịch sử đều đúng. Ví dụ, một người dùng bên ngoài vẫn có thể dựng đối tượng `coins: 999` mà không vi phạm điều kiện không âm. Nguồn trạng thái tin cậy và kiểm chứng toàn bộ lịch sử là vấn đề lớn hơn; ví dụ này giả định đầu vào trạng thái do lõi luật phiên tạo ra.

### 6.2. Đối soát lượng thực tế

Với đường có nghỉ, tính riêng hai đơn vị:

```text
Năng lượng cuối = 5 ban đầu + 3 hồi thực tế - 4 chi di chuyển - 1 mất do bẫy = 3
Xu cuối = 0 ban đầu + 2 từ C1 + 3 từ C3 - 2 mua nghỉ = 3
```

Nếu một phiên khác mua ở gần trần và chỉ hồi 1, không được ghi 3 vào cột “hồi thực tế”. Khi số dư không khớp phương trình, kiểm tra xem có sự kiện bị ghi hai lần, một khoản tiêu bị bỏ sót, hoặc đang cộng lượng danh nghĩa thay cho lượng thực tế.

Một bản ghi có ích có thể gồm:

| Mã bước | Số dư trước | Hành động đã xác nhận | Thay đổi thực tế | Số dư sau | Lý do từ chối nếu có |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `safe-2` | E=4, xu=2 | Nghỉ ở ô 1 | E +3, xu −2 | E=7, xu=0 | Không |
| `wrong-1` | E=5, xu=0 | Nghỉ ở ô 0 | Không đổi | E=5, xu=0 | Không ở trạm |

Đừng vừa cộng lại sự kiện cũ vào báo cáo vừa dùng số dư đã bao gồm sự kiện đó. Hãy chốt một lần áp dụng theo mã bước hoặc một nguồn số dư rõ ràng. Dấu vết phục vụ giải thích, không được trở thành nguồn phát thưởng thứ hai.

### 6.3. Những ca cần thử trước khi thêm nội dung

| Ca | Dữ kiện | Điều kiện đạt |
| :--- | :--- | :--- |
| Đúng đủ chi phí | Cần 1 năng lượng để đi, đang có 1 | Đi được; sau đó xét hệ quả và kết thúc theo vị trí |
| Thiếu tiền mua | Ở trạm, xu=1 | Từ chối, cả hai số dư giữ nguyên |
| Gần trần | Ở trạm, E=7, xu=2 | Xu về 0, E lên 8, hồi thực tế 1 |
| Đã đầy | Ở trạm, E=8, xu=2 | Từ chối, giữ 2 xu |
| Kho đã mở | Quay lại C1 bằng mã lệnh mới | Không tăng xu lần hai |
| Cùng lệnh gửi lại | Gửi lại `id` đã chấp nhận | Không di chuyển, thu phí hoặc nhận thưởng thêm |
| Cạn tại trạm có tiền | E=0 ở ô 3, xu≥2, chưa kết thúc | Có thể mua nghỉ, không bị chốt thua sớm |
| Thắng với E=0 | Bước cuối tới cổng có ấn | Thắng; không vừa thắng vừa thua |
| Sau thua | Gửi lệnh di chuyển khác | Trạng thái kết thúc giữ nguyên |

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Vấn đề | Cách sửa có thể kiểm tra |
| :--- | :--- | :--- |
| Không nói trạm nghỉ thu đủ giá khi gần đầy | Người chơi thấy mất xu cho lượng hồi ít hơn tưởng tượng | Hiển thị “2 xu → hồi 1” ở E=7 và có thể yêu cầu xác nhận theo thiết kế giao diện |
| Nhận thưởng dựa vào việc số dư hiện tại bằng 0 | Tiêu hết xu làm quyền nhận lại xuất hiện | Lưu định danh kho đã nhận độc lập với số dư |
| Trừ phí trước rồi mới kiểm tra vị trí mua | Người chơi mất tài nguyên vì một lệnh bị từ chối | Kiểm tra toàn bộ tiền điều kiện trước khi tạo trạng thái mới |
| Hết năng lượng luôn thua tức thì | Chặn nhánh nghỉ hợp lệ và phá ý nghĩa của xu dự trữ | Xét thắng rồi xét các hành động khôi phục đúng luật |
| Giao diện và lõi luật cùng trừ năng lượng | Hai khoản trừ cho một hành động | Lõi luật xác nhận số dư; giao diện chỉ đọc kết quả và hiển thị |
| Chỉ thử đường đi thắng | Không phát hiện nguồn thưởng lặp, trần bị sai hay đầu vào muộn | Thử cả vòng quay lại, thiếu chi phí, gần trần và sau kết thúc |

Bài toán cân bằng còn cần quan sát: người chơi có hiểu lý do mất tài nguyên, có nhận ra nơi hồi và có được cơ hội sửa sai không? Sửa các nhầm lẫn trong tín hiệu trước khi kết luận rằng giá mua hoặc mức phạt cần thay đổi.

## Bài thực hành

### Bài 1. Theo dõi luồng tài nguyên

Bắt đầu phiên mới của “Trạm Ánh Sáng”. Thực hiện: `phải → nghỉ → phải → phải → nghỉ → phải`. Ghi vị trí, năng lượng, xu, ấn và pha sau từng hành động. Cuối cùng đối soát năng lượng và xu bằng tổng nhận, tiêu và mất thực tế. Các mã lệnh đều mới, không bị trùng.

### Bài 2. Thay chính sách phần dư

Với trạng thái thử `vị trí=1, E=7, xu=2, phase=playing`, luật hiện tại cho phép mua nghỉ và thu đủ giá. Nhóm muốn đổi sang “chỉ cho mua khi nhận đủ 3 năng lượng”. Viết tiền điều kiện mới, kết quả cho E=7 và E=5, thông báo từ chối cần có. Không thay mức giá hoặc sức chứa. Nêu một khác biệt người chơi sẽ cảm thấy khi so hai phương án.

### Bài 3. Chặn nguồn thưởng lặp mà không cấm quay lại

Một bản lỗi cho 2 xu mỗi lần đi vào ô 1 và chưa có tập `claimed`. Người chơi đang có E=8 ở ô 1 với 2 xu. Hãy mô tả vì sao “xu đang bằng 0 mới được nhận” vẫn không xác định đúng quyền nhận một lần. Thiết kế lại dữ liệu quyền, điều kiện phát thưởng và một ca thử cho việc quay lại sau khi đã tiêu xu. Không cấm hành động quay lại ô 1.

### Bài 4. Đặc tả một phép chuyển đổi có phần dư và gửi lại

Nguyên mẫu độc lập “Vườn Pin” có năng lượng nguyên trong 0–6, bắt đầu E=4; có 3 thẻ sạc. Kho B01 cho tối đa 3 năng lượng đúng một lần trong phiên: phần vượt trần mất đi, quyền B01 vẫn được ghi đã nhận. Hành động sạc chi 2 thẻ để hồi tối đa 3 năng lượng; ở E=6 bị từ chối không thu phí, ở gần trần vẫn thu đủ 2 thẻ. Hành động đi qua sương mất tối đa 2 năng lượng, không âm. Bài này không có điều kiện thắng/thua.

Mỗi yêu cầu có mã; kiểm tra mã đã chấp nhận trước các điều kiện khác. Chỉ lưu mã của yêu cầu đã chấp nhận. Yêu cầu bị từ chối không đổi bất kỳ trường trạng thái nào. Xử lý lần lượt:

| Mã yêu cầu | Hành động |
| :--- | :--- |
| b1 | Nhận B01 |
| c1 | Sạc |
| h1 | Đi qua sương |
| c2 | Sạc |
| b2 | Nhận B01 lần nữa bằng mã mới |
| c2 | Gửi lại đúng yêu cầu sạc đã chấp nhận |

Nộp (a) các trường trạng thái cần lưu; (b) bảng chấp nhận/từ chối, E, thẻ còn lại và lượng thực tế sau từng dòng; (c) hai phương trình đối soát theo đúng đơn vị; (d) kết quả riêng của yêu cầu sạc c3 trên fixture E=2, còn 1 thẻ. Không lấy phần năng lượng danh nghĩa bị bỏ đi làm luồng đã nhận.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sau bước đầu: ô 1, E=4, xu=2, chưa có ấn, đang chơi. Nghỉ lần một: ô 1, E=7, xu=0. Bước vào ô 2: E=5, xu=0. Bước vào ô 3: E=4, xu=3, có ấn. Nghỉ lần hai: E=7, xu=1. Bước vào ô 4: E=6, xu=1, thắng. Tổng năng lượng: `5 + 3 + 3 − 4 − 1 = 6`. Tổng xu: `0 + 2 + 3 − 2 − 2 = 1`. Cả hai lần nghỉ đều hồi đủ 3 nên không có phần dư bị mất ở đường này.

**Bài 2.** Cần ở trạm, đang chơi, có ít nhất 2 xu và `CAP − E ≥ 3`. E=7 không đạt nên giữ E=7, xu=2; có thể báo “Cần thiếu ít nhất 3 năng lượng để mua gói này”. E=5 đạt, chi 2 xu, E lên 8. Luật mới tránh lãng phí nhưng giảm quyền mua sớm để tạo biên an toàn. Cần làm rõ đó là chủ ý, không hiện nút khả dụng rồi thu phí cho một giao dịch thất bại.

**Bài 3.** Số dư hiện tại không nói kho đã nhận hay chưa. Người đã nhận C1 rồi dùng hết xu vẫn có `coins=0`; nếu coi đó là chưa nhận thì sẽ tạo thưởng lần nữa. Lưu `claimedCacheIds` theo phiên, ghi `C1` cùng lúc cộng 2 xu lần đầu, và chỉ phát thưởng nếu chưa có `C1`. Ca thử: đã nhận C1, đã tiêu 2 xu tại trạm, rời rồi quay lại bằng một mã lệnh mới; bước đi vẫn tiêu năng lượng như luật, nhưng xu không tăng. Bắt đầu một phiên mới tạo tập quyền mới theo chính sách đã chốt, khác với quay lại trong cùng phiên. Với fixture E=8 tại ô 1 đã nhận C1 và có 2 xu, một ca cụ thể là trái → phải → nghỉ → trái → phải, dùng mã mới cho mỗi lệnh. Năng lượng lần lượt 7, 6, 8, 7, 6; xu lần lượt 2, 2, 0, 0, 0. Lần nghỉ chỉ hồi thực tế 2 vì trần là 8, và quay lại C1 sau khi tiêu hết xu vẫn không nhận lại thưởng.

**Bài 4.** Một trạng thái đủ cho luật đã giao gồm E, số thẻ, cờ hoặc tập quyền chứa B01 đã nhận, và tập mã yêu cầu đã chấp nhận. Không dùng E hiện tại để suy ra đã nhận B01 hay chưa; E còn thay đổi bởi sương và sạc.

| Yêu cầu | Kết quả | E sau | Thẻ sau | Thay đổi thực tế và quyền |
| :--- | :--- | ---: | ---: | :--- |
| b1 | Chấp nhận | 6 | 3 | Nhận 2 năng lượng; 1 dư bị bỏ, ghi B01 đã nhận |
| c1 | Từ chối vì đầy | 6 | 3 | Không trừ thẻ; c1 chưa có trong tập mã đã chấp nhận |
| h1 | Chấp nhận | 4 | 3 | Mất 2 năng lượng |
| c2 | Chấp nhận | 6 | 1 | Chi 2 thẻ, hồi thực tế 2; lượng danh nghĩa 3 không được ghi thành 3 đã nhận |
| b2 | Từ chối vì B01 đã nhận | 6 | 1 | Mã mới không tạo quyền thưởng mới |
| c2 gửi lại | Từ chối mã trùng | 6 | 1 | Không chi thêm thẻ, không hồi thêm; kiểm tra mã đứng trước kiểm tra đầy |

Tập mã đã chấp nhận cuối cùng là b1, h1, c2; quyền B01 đã sử dụng. Đối soát năng lượng: 4 + 2 − 2 + 2 = 6. Đối soát thẻ: 3 − 2 = 1. Thẻ bị chi là luồng ra của thẻ, không phải một khoản trừ khỏi năng lượng.

Ở fixture độc lập E=2, còn 1 thẻ, c3 bị từ chối vì thiếu giá 2 thẻ. E vẫn 2, thẻ vẫn 1, không ghi c3 vào tập mã đã chấp nhận. Vì đề đã chốt từ chối không đổi trạng thái, không được thu trước 1 thẻ rồi chờ người chơi bổ sung phần còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao điểm thành tích và xu dùng để mua đồ có thể cần hai trường khác nhau dù cùng hiển thị bằng số nguyên?
2. Tại sao một gói hồi ghi “3 năng lượng” không cho phép báo cáo luôn cộng 3 vào lượng đã nhận?
3. Vì sao trả về cùng trạng thái và danh sách sự kiện rỗng là hợp đồng có ích cho lệnh bị từ chối?
4. Có thể kết luận thua ngay khi năng lượng bằng 0 trong mọi game không? Điều gì cần kiểm tra thêm theo nguyên mẫu này?
5. Vì sao giữ đúng mức trừ trên mỗi khung hình vẫn có thể làm hình phạt thay đổi khi máy chạy nhanh hơn?
6. Một bảng đối soát số dư khớp có đủ để kết luận giá nghỉ và mức phạt tạo trải nghiệm tốt không? Cần bằng chứng nào khác?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Điểm có thể chỉ ghi thành tích, còn xu là quyền chi tiêu. Dùng chung có thể khiến mua hỗ trợ làm giảm thành tích và vô tình khuyến khích giữ tiền; tách trường giúp đặc tả hai ý nghĩa, còn việc liên kết chúng phải là luật có chủ đích.
2. Trần khiến lượng thực tế nhỏ hơn lượng danh nghĩa. Ở E=7 và trần 8 chỉ nhận 1; báo cộng 3 làm phương trình lệch và che phần dư đã mất. Lưu hoặc tính riêng lượng thực tế để giải thích đúng kết quả.
3. Hợp đồng đó cho biết không có hệ quả nghiệp vụ đã được xác nhận. Giao diện có thể thông báo lý do, nhưng không được phát hoạt ảnh hay callback làm tiêu tài nguyên như khi lệnh thành công; nó cũng dễ kiểm thử tính không đổi.
4. Không. Cần xét điều kiện thắng theo thứ tự đã công bố và quyền phục hồi còn hợp lệ. Tới cổng có ấn với E=0 vẫn thắng; E=0 tại trạm với đủ xu vẫn có thể nghỉ, nên chưa được chốt thua.
5. Số lần trừ trong một giây tăng theo số khung hình. Phải chốt theo lần bước vào vùng, theo tick cố định hoặc tốc độ tổn thất theo thời gian; chọn cách nào phụ thuộc luật mong muốn, không chỉ tăng giảm một hằng số theo cảm giác.
6. Chưa đủ. Đối soát xác nhận nhất quán số học trong phạm vi ghi nhận, không chứng minh người chơi hiểu hoặc thấy lựa chọn đáng giá. Cần quan sát việc họ đọc tín hiệu bẫy, hiểu giá và lượng hồi, lựa chọn đường đi, cùng câu hỏi sau phiên trên đúng bản dựng và nhóm người thử.

</details>

## Checklist nghiệm thu luật tài nguyên

- [ ] Mỗi tài nguyên có đơn vị, miền số, giá trị đầu và phạm vi phiên rõ ràng.
- [ ] Điểm thành tích, số dư có thể tiêu và quyền nhận một lần được phân biệt trong dữ liệu.
- [ ] Nguồn vào, nơi tiêu, hình phạt và phép chuyển đổi có điều kiện phát sinh cụ thể.
- [ ] Đối soát mỗi loại tài nguyên riêng bằng lượng thay đổi thực tế, không cộng lẫn đơn vị.
- [ ] Ca thiếu phí và đầu vào sai giữ nguyên số dư, quyền đã nhận và trạng thái phiên.
- [ ] Ca sát trần, đã đầy và sát sàn khớp chính sách phần dư cùng thông báo lượng thực tế.
- [ ] Quay lại kho đã nhận bằng mã mới không tạo thưởng; gửi lại mã đã chấp nhận không thu phí lần hai.
- [ ] Thứ tự chi phí, bẫy, thưởng và chốt kết quả được mô tả, kiểm thử trên cùng một bước.
- [ ] Ca thắng với E=0 và ca cạn tại trạm còn khả năng nghỉ cho kết quả khác nhau đúng luật.
- [ ] Giao diện chỉ trình bày kết quả đã xác nhận, không tự cập nhật số dư qua callback hiệu ứng.
- [ ] Chơi lại đặt lại dữ liệu đúng phạm vi; đầu vào tới muộn sau kết thúc không sửa phiên đã chốt.

## Ghi nhớ khi mở rộng nguyên mẫu

Một tài nguyên cần có đơn vị, miền giá trị, phạm vi tồn tại và luồng vào/ra rõ ràng. Chi phí làm người chơi cân nhắc trước hành động, phần thưởng xác nhận điều kiện đã đạt, còn hình phạt cho hệ quả bất lợi có thể học được. Trần, sàn, phần dư, thứ tự xét kết thúc và quyền nhận một lần đều thuộc luật chơi.

Hãy giữ một nguồn xác nhận số dư, kiểm tra lệnh bị từ chối không đổi trạng thái và đối soát bằng thay đổi thực tế. Khi đưa lõi luật vào giao diện hoặc nhiều người chơi, cần bổ sung kiểm thử phù hợp với môi trường ấy; bài đã chạy bằng Node không tự chứng minh lưu dữ liệu, đồng bộ mạng hay cảm giác chơi đã đạt.

## Tài liệu tham khảo

- [Machinations: Framework basics](https://machinations.io/docs/framework-basics): tra cách nhìn tài nguyên qua nguồn, kho, nơi tiêu và chuyển đổi. Những thông số của “Trạm Ánh Sáng” là giả định dạy học riêng, không phải bộ giá cân bằng từ nguồn này.
- [Machinations: Pools](https://machinations.io/docs/pools): tra vai trò kho giữ và sức chứa khi mô hình hóa số dư tài nguyên.
- [Machinations: Sinks](https://machinations.io/docs/drains): tra nơi loại tài nguyên ra khỏi phạm vi mô hình, để phân biệt tiêu/mất với chuyển giao giữa người chơi.
- [Machinations: Crafting & converters](https://machinations.io/learn/loot-craft-2): tra cách mô hình hóa đầu vào và đầu ra của một phép chuyển đổi; dùng để nhìn giao dịch xu–năng lượng như hai luồng liên kết.
