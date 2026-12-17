# Bản đồ trao đổi dữ liệu giữa HIS, LIS, RIS/PACS, nhà thuốc và tài chính

> **Trọng tâm bài học:** Lập bản đồ chủ sở hữu nghiệp vụ, quyết định có thẩm quyền và giới hạn tham chiếu giữa năm miền trên bảng lớp học. **Nguyên tắc cốt lõi:** Mỗi nhánh quan hệ hồ sơ, lịch, phiên bản và trách nhiệm điểm phải có căn cứ, chủ xác nhận và điều kiện khép việc riêng; một kết luận ở miền này không thay cho quyết định của miền khác.

## Mục tiêu học tập

Sau bài học, người học cần có thể:

- Phân biệt năm loại đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và tham chiếu kết quả.
- Chỉ ra chủ sở hữu, người phê duyệt, bên được tham chiếu và giới hạn sử dụng cho từng quan hệ trên bản đồ.
- Giải thích vì sao đặt trùng lịch, gộp hồ sơ, hủy dịch vụ đã ghi nhận điểm và điều chỉnh phiên bản tham chiếu là bốn thay đổi khác nhau.
- Đối chiếu phần trách nhiệm của các bên bằng điểm lớp học, không suy ra trách nhiệm tài chính từ trạng thái tại một hộp khác.
- Viết tiêu chí nghiệm thu cho trường hợp đủ phê duyệt và trường hợp còn chờ, có dấu vết trước và sau thay đổi.

## 1. Phạm vi của bản đồ

Trong phân tích nghiệp vụ y tế, một bản đồ liên thông cần làm rõ ai chịu trách nhiệm về một thông tin, bên nào được tham chiếu thông tin ấy và thay đổi nào cần được những bên liên quan ghi nhận. Chỉ vẽ các ô hệ thống rồi nối mũi tên sẽ bỏ sót quyền quyết định, giới hạn sử dụng và trách nhiệm giải quyết chênh lệch.

Bài này xây dựng **bản đồ chủ sở hữu nghiệp vụ và ranh giới tham chiếu** cho một lớp học giả lập. HIS, LIS, RIS/PACS, nhà thuốc và tài chính là các nhãn trên bảng. Riêng LIS, RIS/PACS và nhà thuốc được giữ như **hộp kín**: không phân tích nội dung, hoạt động hoặc cơ chế bên trong. Các mũi tên chỉ biểu diễn quan hệ trách nhiệm trên giấy, không mô tả kết nối phần mềm hay hoạt động của cơ sở y tế thật.

Toàn bộ mã trong bài là token hư cấu, không chứa thông tin về con người, cơ sở hoặc dịch vụ. Các con số đều là **điểm lớp học không quy đổi**, không phải tiền, giá dịch vụ, quyền lợi bảo hiểm hay giao dịch. Từ “đã thu” và “hoàn” chỉ được dùng để gọi tên tình huống nghiệp vụ mà thẻ điểm đang mô phỏng. Không có việc thu, chuyển hoặc hoàn tiền thật.

Phạm vi không bao gồm cấu trúc bản tin, nội dung gói dữ liệu, địa chỉ kết nối, thông tin đăng nhập, giao thức hoặc cách triển khai liên thông. Bài không bàn về nội dung chuyên môn của chỉ định và kết quả, không hướng dẫn chẩn đoán, điều trị hay hoạt động vật lý tại các hộp kín.

## 2. Đọc bản đồ theo câu hỏi nghiệp vụ

Mỗi đường nối phải trả lời được một câu đầy đủ:

> Khi điều kiện nghiệp vụ nào đã được người có thẩm quyền xác nhận, bên nào được biết kết luận nào, để đưa ra quyết định gì và trong giới hạn nào?

Ví dụ trên bảng lớp học: “Sau khi người phụ trách định danh duyệt quan hệ giữa hai thẻ hồ sơ, người phụ trách lịch được tham chiếu quan hệ ấy để rà soát hai thẻ lịch đang chiếm cùng ô; quyền tham chiếu không bao gồm quyền tự duyệt gộp.”

Câu này có giá trị hơn nhãn “đồng bộ hồ sơ” vì tách được bốn việc: xác nhận quan hệ, được quyền biết, quyết định về lịch và giới hạn quyền. Nó cũng không giả định rằng một thay đổi tại nơi phát sinh đã hoàn thành ở mọi nơi khác.

| Câu hỏi | Điều cần ghi trên bản đồ | Sai lệch nếu bỏ qua |
|---|---|---|
| Ai có quyền khẳng định thông tin? | Chủ sở hữu nghiệp vụ được chỉ định cho từng loại đối tượng | Nhiều bên cùng coi bản mình giữ là kết luận có thẩm quyền |
| Ai được phê duyệt thay đổi? | Vai trò phê duyệt và phạm vi của quyết định | Người nhận tham chiếu tự nâng quyền thành người quyết định |
| Bên nhận được biết để làm gì? | Mục đích sử dụng cụ thể | Mở rộng việc xem sang mục đích ngoài thỏa thuận |
| Bên nhận đang dựa vào phiên bản nào? | Quan hệ giữa bản đang dùng, bản cũ và quyết định thay thế | Một bên nói “đã điều chỉnh”, bên khác vẫn dựa vào bản trước |
| Nếu chưa thống nhất thì ai xử lý? | Chủ việc chênh lệch, bên phối hợp và điều kiện đóng | Việc bị chuyển vòng giữa các nhóm |

“Chủ sở hữu” trong bài là vai trò chịu trách nhiệm về ý nghĩa và quyết định nghiệp vụ trong mô hình lớp học. Đây không phải kết luận về quyền sở hữu pháp lý đối với dữ liệu của một tổ chức thật.

## 3. Tách đối tượng trước khi nối các miền

### 3.1. Năm đối tượng không thay thế cho nhau

| Đối tượng nghiệp vụ | Ý nghĩa trong mô hình lớp học | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Thẻ hành chính đại diện cho một chủ thể hư cấu; bài chỉ dùng token | Có hồ sơ không có nghĩa đã có lịch hoặc lượt khám |
| Lịch hẹn | Thẻ giữ một ô lịch trừu tượng cho chủ thể ấy | Có lịch không có nghĩa đã hình thành lượt khám |
| Lượt khám | Thẻ ngữ cảnh hành chính của một lượt đã được xác nhận trong tình huống | Một lượt không đồng nghĩa một chỉ định hoặc một khoản điểm |
| Chỉ định | Thẻ yêu cầu nghiệp vụ mang token, chỉ xét quan hệ và quyền thay đổi | Không biểu thị nội dung chuyên môn hoặc kết luận đã hoàn thành |
| Tham chiếu kết quả | Thẻ cho biết phiên bản tham chiếu nào có hiệu lực và ai chịu trách nhiệm xác nhận | Không chứa nội dung kết quả và không tự tạo kết luận về điểm |

Ví dụ, hủy một lịch không mặc nhiên xóa hồ sơ; thay đổi quan hệ hồ sơ không tạo thêm lượt; một chỉ định bị hủy không đồng nghĩa mọi phần trách nhiệm điểm đã được đối chiếu. Mỗi kết luận cần chủ sở hữu và căn cứ riêng.

### 3.2. Token chỉ là tên thẻ

Các token như `QAV`, `MEX` hoặc `TUL` không có cấu trúc để giải mã. Loại đối tượng được giải thích bằng chú giải của bài, không suy từ các chữ cái. Chúng không phải định danh thật, mã tiêu chuẩn hay nội dung để gửi cho phần mềm.

Một thẻ hồ sơ có thể liên quan nhiều thẻ lịch và nhiều thẻ lượt. Một thẻ lượt có thể liên quan nhiều thẻ yêu cầu. Khi vẽ, ghi rõ quan hệ nào là thuộc về, quan hệ nào là thay thế, quan hệ nào chỉ là được phép tham chiếu. Không dùng một mũi tên không tên cho cả ba ý nghĩa.

### 3.3. Bốn trục cần theo dõi riêng

Trong mô hình này, bốn trục được ghi riêng trên giấy:

1. **Quan hệ đối tượng:** thẻ nào liên quan thẻ nào, theo quyết định nào.
2. **Hiệu lực nghiệp vụ:** thẻ nào đang được chấp nhận làm căn cứ, thẻ nào đã được thay thế.
3. **Quyền tham chiếu:** vai trò nào được biết kết luận nào cho mục đích nào.
4. **Trách nhiệm điểm:** phần nào thuộc bên A, phần nào thuộc bên B, phần nào còn chờ quyết định.

Một thay đổi ở trục thứ nhất không tự thay đổi ba trục còn lại. Đây là điểm cần chú thích rõ khi bản đồ đi qua nhiều miền.

## 4. Các miền và người chịu trách nhiệm trong lớp học

Lớp học dùng năm miền mang nhãn quen thuộc. Phân công dưới đây là **giả định để học**, không phải cách phân công bắt buộc của mọi cơ sở y tế hoặc đặc tả chức năng của sản phẩm thật.

| Miền trên bảng | Phần được xét trong bài | Chủ trách nhiệm giả lập | Giới hạn |
|---|---|---|---|
| HIS | Quan hệ giữa thẻ hồ sơ, lịch, lượt và yêu cầu; quyết định hành chính liên quan | Người phụ trách hành chính và người duyệt theo từng loại quyết định | Không được thay quyết định phiên bản thuộc miền khác hoặc tự kết luận trách nhiệm điểm |
| LIS, hộp kín | Chỉ nhãn tham chiếu và tuyên bố hành chính về hiệu lực phiên bản do đại diện hộp xác nhận | Đại diện quản trị nhãn LIS | Không mở hay mô tả nội dung bên trong |
| RIS/PACS, hộp kín | Chỉ nhãn tham chiếu và tuyên bố hành chính về hiệu lực phiên bản do đại diện hộp xác nhận | Đại diện quản trị nhãn RIS/PACS | Không mở hay mô tả nội dung bên trong |
| Nhà thuốc, hộp kín | Chỉ quan hệ một nhãn tham chiếu có thuộc phạm vi bản đồ hay không | Đại diện quản trị nhãn nhà thuốc | Không suy ra bất kỳ hoạt động bên trong nào từ nhãn |
| Tài chính | Bảng phân chia trách nhiệm điểm, phần đã ghi nhận và phần điều chỉnh trong bài | Người phụ trách đối chiếu điểm và người duyệt điểm | Không có giao dịch, không có quyền mở tham chiếu kín |

Ngoài năm miền có hai vai trò chung:

- **Người điều phối chênh lệch** theo dõi việc nào còn thiếu quyết định, chỉ định chủ việc và tổng hợp xác nhận. Vai trò này không thay người có thẩm quyền phê duyệt.
- **Người rà soát độc lập** được xem các quyết định, phạm vi quyền và quan hệ phiên bản cần thiết cho việc rà soát. Quyền này không đồng nghĩa được xem nội dung mọi miền.

Cùng một người có thể được tổ chức phân công nhiều vai trò trong một tình huống, nhưng bản đồ vẫn cần tách từng trách nhiệm. Không lấy tên cá nhân hoặc tên phần mềm thay cho câu trả lời “ai được quyết định việc này?”.

## 5. Bản đồ ranh giới ở mức nghiệp vụ

```mermaid
flowchart LR
    H["HIS: quan hệ thẻ hành chính"]
    L["LIS: nhãn hộp kín"]
    R["RIS/PACS: nhãn hộp kín"]
    P["Nhà thuốc: nhãn hộp kín"]
    F["Tài chính: trách nhiệm điểm"]
    G["Điều phối chênh lệch"]

    H -->|"A: phạm vi tham chiếu đã duyệt"| L
    L -->|"B: hiệu lực nhãn do đại diện xác nhận"| H
    H -->|"C: phạm vi tham chiếu đã duyệt"| R
    R -->|"D: hiệu lực nhãn do đại diện xác nhận"| H
    H -->|"E: quan hệ nhãn trong phạm vi"| P
    P -->|"F: xác nhận quan hệ nhãn"| H
    H -->|"G: căn cứ hành chính đã duyệt"| F
    F -->|"H: kết luận đối chiếu điểm"| H
    G -.->|"phân công và theo dõi việc tồn"| H
    G -.->|"phân công và theo dõi việc tồn"| F
```

Các chữ A–H chỉ là chú giải đường nối trên bảng lớp học. Sơ đồ không quy định đường truyền, kiểu kết nối, nội dung gửi nhận hoặc trình tự vận hành bên trong các hộp. Hướng mũi tên biểu thị bên chịu trách nhiệm cung cấp kết luận cho bên được phép tham chiếu.

Sơ đồ cũng **không khẳng định HIS là trung tâm bắt buộc** của mọi kiến trúc. Trong bài, đặt HIS ở vị trí ấy giúp nhìn rõ quan hệ hành chính. Nếu phân công ở một cơ sở khác thay đổi, bản đồ cần đổi theo quyết định quản trị đã được xác nhận, không giữ nguyên chỉ vì sơ đồ trông quen thuộc.

### 5.1. Ý nghĩa của từng nhóm đường nối

| Đường | Bên chịu trách nhiệm kết luận | Bên được tham chiếu | Căn cứ trước khi dùng | Giới hạn ý nghĩa |
|---|---|---|---|---|
| A, C | Chủ việc hành chính | Đại diện hộp kín tương ứng | Quan hệ thẻ và phạm vi quyền đã được duyệt | Biết quan hệ không đồng nghĩa được mở toàn bộ hồ sơ |
| B, D | Đại diện hộp kín tương ứng | Vai trò hành chính được chỉ định | Tuyên bố về nhãn và hiệu lực được đại diện xác nhận | Không diễn giải nội dung bên trong hoặc tự quyết trách nhiệm điểm |
| E, F | Chủ việc hành chính và đại diện nhãn nhà thuốc, mỗi bên trong phần mình | Bên còn lại theo phạm vi đã duyệt | Quan hệ nhãn nằm trong phạm vi của bài | Không suy ra việc đã xảy ra bên trong hộp kín |
| G | Chủ quyết định hành chính | Vai trò đối chiếu điểm | Quyết định có thẩm quyền về quan hệ hoặc hủy thẻ | Chỉ là đầu vào xem xét, chưa phải kết luận điều chỉnh điểm |
| H | Chủ trách nhiệm điểm | Vai trò hành chính có nhu cầu được biết | Bảng điểm đã đối chiếu và được duyệt | Không cho quyền thay đổi thẻ hoặc phiên bản của miền khác |

Không vẽ đường trực tiếp từ mọi hộp sang mọi hộp cho đủ hình. Khi một bên không cần biết để hoàn thành trách nhiệm được giao, bản đồ không có lý do tự mở rộng quan hệ tham chiếu cho bên ấy.

### 5.2. Một đường nối gồm ba cam kết độc lập

- **Cam kết về ý nghĩa:** các bên hiểu giống nhau về kết luận được tham chiếu.
- **Cam kết về thẩm quyền:** biết bên nào được xác nhận, bên nào chỉ được sử dụng.
- **Cam kết về khép việc:** xác định bằng chứng nào cho thấy bên nhận đã có đủ căn cứ cho quyết định của mình.

Ví dụ, đại diện một hộp kín xác nhận `WEP` thay `ZUN` chỉ khép phần tuyên bố phiên bản của hộp ấy. Người quản lý tham chiếu còn phải xác nhận việc dùng bản mới trong phạm vi được giao. Người đối chiếu điểm có thể kết luận “không thay đổi điểm”. Ba kết luận cùng tồn tại mà không mâu thuẫn.

## 6. Quyền truy cập và ranh giới sử dụng

Bản đồ quyền cần bám vào mục đích nghiệp vụ và phạm vi được phê duyệt. WHO nhấn mạnh trách nhiệm quản trị dữ liệu, quyền riêng tư và khả năng truy vết; các nguyên tắc ấy là tài liệu tham khảo về quản trị, không phải sự cho phép mặc định để chia sẻ mọi dữ liệu giữa các miền. [WHO data principles](https://data.who.int/about/data/who-data-principles).

Trong lớp học, các bên chỉ được biết phần kết luận cần cho trách nhiệm của mình:

| Vai trò | Được tham chiếu trong bài | Không tự có quyền |
|---|---|---|
| Người phụ trách lịch | Quan hệ thẻ hồ sơ đã duyệt và tình trạng chiếm ô lịch trừu tượng | Duyệt gộp hồ sơ; xem nội dung hộp kín; sửa điểm |
| Người duyệt định danh | Thẻ quan hệ hồ sơ và căn cứ giả lập do đề bài cung cấp | Tự hủy mọi lịch, lượt hoặc phần trách nhiệm điểm |
| Đại diện hộp kín | Phạm vi nhãn và quan hệ được giao; quyết định thuộc thẩm quyền của hộp mình | Đọc nội dung của hộp khác hoặc quyết định trách nhiệm điểm |
| Người đối chiếu điểm | Quyết định hành chính liên quan, phần trách nhiệm điểm và hiệu lực căn cứ | Mở nội dung tham chiếu kín hoặc đổi chủ thể của thẻ hồ sơ |
| Người rà soát độc lập | Chuỗi quyết định và dấu vết cần cho phạm vi rà soát đã duyệt | Dùng thông tin ngoài mục đích hoặc thay quyết định của chủ việc |

Một quyền tham chiếu cần có phạm vi và điều kiện kết thúc. Nếu người phụ trách điểm không còn được phân công cho nhánh đang xét, việc từng được xem trước đó không phải căn cứ tiếp tục sử dụng. Kết luận rà soát quyền phải ghi được ai quyết định, phạm vi nào bị thay đổi và những quan hệ tham chiếu nào còn hợp lệ.

Ở mức nghiệp vụ, dấu vết cần đủ để trả lời: quyết định nào được đưa ra, bởi vai trò nào, dựa trên căn cứ nào và ảnh hưởng tới những quan hệ nào. Bài không quy định kỹ thuật lưu dấu vết hoặc cơ chế cấp quyền.

## 7. Sản phẩm mẫu: một bảng liên thông giả lập

### 7.1. Dữ kiện lớp học

Người học được phát bộ thẻ sau. Mọi token đều là tên hư cấu vô nghĩa ngoài bài. Bộ thẻ không có dữ liệu cá nhân, nội dung chuyên môn hoặc giá trị sử dụng thật.

| Token | Chú giải trên giấy | Dữ kiện được cho |
|---|---|---|
| `QAV`, `MEX` | Hai thẻ hồ sơ hành chính | Chưa được phép coi là một; đang chờ quyết định về quan hệ |
| `TUL`, `NOK` | Hai thẻ lịch | Lần lượt gắn với `QAV`, `MEX`; cùng chiếm ô lịch trừu tượng `VIM` |
| `RAF` | Thẻ lượt hành chính | Gắn với `QAV`; tồn tại độc lập với quyết định giữ lịch nào |
| `YEB`, `DAX` | Hai thẻ yêu cầu | Đều thuộc `RAF`; không có nội dung chuyên môn |
| `ZUN`, `WEP` | Hai phiên bản tham chiếu của một đối tượng | Đại diện nhãn LIS sẽ xác nhận `WEP` thay `ZUN`; quan hệ tham chiếu gắn với `YEB` |
| `FOC` | Nhãn tham chiếu RIS/PACS | Chỉ ghi nhận thuộc phạm vi của `RAF`; hộp vẫn kín |
| `JIQ` | Nhãn tham chiếu nhà thuốc | Chỉ ghi nhận thuộc phạm vi của `RAF`; hộp vẫn kín |
| `PUS` | Thẻ căn cứ phân chia điểm | Gắn với `YEB`, giá trị 80 điểm: A chịu 30, B chịu 50 |
| `CAW` | Thẻ căn cứ phân chia điểm | Gắn với `DAX`, giá trị 40 điểm: A chịu 10, B chịu 30 |

A và B là hai bên trách nhiệm hư cấu để minh họa nguyên tắc tách phần người bệnh và bên bảo trợ trong phân tích viện phí. Chúng không đại diện người bệnh, quỹ bảo hiểm hoặc hợp đồng thật. Không suy ra quy định quyền lợi, tỷ lệ chi trả hay nghĩa vụ pháp lý từ các điểm trong bài.

**Ảnh chụp bảng điểm ban đầu:** A đã được ghi nhận 40 điểm; B đã được ghi nhận 20 điểm, còn 60 điểm đang chờ ghi nhận. Đây là trạng thái thẻ bài, không phải khoản thu hoặc công nợ thật. Tổng 120 điểm khớp hai thẻ căn cứ: 80 + 40.

**Bốn quyết định được đề bài cho ở các mốc tiếp theo:**

1. Người duyệt định danh xác nhận được phép lập quan hệ hợp nhất giữa `MEX` và `QAV`, chọn `QAV` làm thẻ hành chính chính; lịch sử `MEX` vẫn được giữ.
2. Sau khi rà soát quan hệ ấy, người phụ trách lịch được phê duyệt giữ `TUL`, đóng phần chiếm ô của `NOK`; `RAF` vẫn tồn tại.
3. Chủ quyết định hành chính duyệt hủy `DAX`. Người duyệt điểm chấp thuận điều chỉnh đủ 40 điểm của `CAW`: hoàn mô phỏng 10 điểm cho A, giảm phần chờ của B 30 điểm. Không điều chỉnh `PUS`.
4. Đại diện nhãn LIS xác nhận `WEP` thay `ZUN`. Nội dung của cả hai phiên bản vẫn kín; quyết định này không làm thay đổi trách nhiệm điểm.

Bài không yêu cầu người học xác minh hai người thật có trùng nhau hay một dịch vụ thật có được hủy hay không. Thẩm quyền và kết luận đã được giả lập cho mục đích phân tích ranh giới.

### 7.2. Chặng 1: rà soát đặt trùng lịch mà chưa gộp thẻ hồ sơ

Ở ảnh chụp ban đầu, `TUL` và `NOK` cùng chiếm `VIM`, nhưng `QAV` và `MEX` chưa có quyết định quan hệ. Người phụ trách lịch có thể ghi nhận việc cần rà soát; họ không được suy từ sự trùng ô rằng hai hồ sơ là một.

Bản đồ phải chỉ ra việc đang chờ **người duyệt định danh**, không chuyển trách nhiệm ấy cho hộp LIS, RIS/PACS, nhà thuốc hay tài chính. Phần công việc chưa có kết luận được giữ ở trạng thái chờ trên bảng, với chủ việc rõ ràng. Không ghi “đã xử lý trùng” chỉ vì đã tìm được hai token.

### 7.3. Chặng 2: gộp quan hệ hồ sơ với phê duyệt và dấu vết

Khi quyết định hợp nhất đã được cho, thẻ `MEX` được liên hệ về `QAV` theo quyết định ấy. Giữ lại token cũ và quan hệ trước thay đổi để người rà soát hiểu vì sao lịch `NOK` từng gắn với `MEX`.

Tiếp đó, người có trách nhiệm về lịch thực hiện phần quyết định giữ `TUL`, đóng phần chiếm ô của `NOK` trên bảng. Hai kết luận được ghi riêng:

- Quan hệ hồ sơ đã được người duyệt định danh xác nhận.
- Phần chiếm ô lịch đã được người phụ trách lịch giải quyết theo phạm vi được duyệt.

Không tạo thêm lượt `RAF`, không xóa lịch sử lịch và không tăng điểm chỉ vì có thêm quan hệ hồ sơ. Tài chính chỉ cần biết căn cứ định danh được chấp nhận cho việc đối chiếu trong bài; không cần nội dung của các hộp kín.

### 7.4. Chặng 3: hủy yêu cầu đã có ghi nhận điểm

Quyết định hủy `DAX` thuộc nhánh hành chính. Quyết định điều chỉnh `CAW` thuộc nhánh trách nhiệm điểm. Người đọc bản đồ cần thấy được cả hai, thay vì một nhãn “đã hủy” dùng chung cho mọi miền.

Sau khi người duyệt điểm chấp thuận, bảng lớp học thay đổi như sau:

| Nội dung đối chiếu | A | B | Tổng |
|---|---:|---:|---:|
| Trách nhiệm điểm ban đầu | 40 | 80 | 120 |
| Giảm trách nhiệm do quyết định đối với `CAW` | 10 | 30 | 40 |
| Trách nhiệm điểm còn lại | 30 | 50 | 80 |
| Đã ghi nhận ban đầu | 40 | 20 | 60 |
| Hoàn mô phỏng trên thẻ điểm | 10 | 0 | 10 |
| Đã ghi nhận ròng | 30 | 20 | 50 |
| Còn chờ ghi nhận sau điều chỉnh | 0 | 30 | 30 |

Hai phép đối chiếu cần đọc cùng nhau:

- Trách nhiệm còn lại: 30 + 50 = 80 điểm.
- Điểm đã ghi nhận ròng cộng điểm còn chờ: 50 + 30 = 80 điểm.

A chỉ được hoàn mô phỏng 10 điểm theo phần A đã ghi nhận cho `CAW`. Phần B 30 điểm của `CAW` chưa được ghi nhận nên được giảm ở cột chờ, không được tính thêm một lần hoàn mô phỏng. Nếu lấy 40 điểm của `CAW` để hoàn hết cho A sẽ làm sai cả phần trách nhiệm lẫn cột đã ghi nhận.

Trạng thái “hủy `DAX`” không được dùng để kết luận nhãn `FOC` hay `JIQ` thay đổi. Đề bài không cho quyết định như vậy. Các nhãn ấy vẫn kín và chỉ giữ quan hệ trong phạm vi đã nêu.

### 7.5. Chặng 4: điều chỉnh phiên bản tham chiếu có lưu vết

`ZUN` và `WEP` là hai phiên bản của **cùng một đối tượng tham chiếu**, không phải hai yêu cầu mới. Đại diện nhãn LIS chịu trách nhiệm về tuyên bố thay thế. Bản đồ hành chính chỉ ghi quan hệ `WEP` thay `ZUN` và phạm vi vai trò được biết.

Cần giữ được chuỗi giải thích:

1. Trước quyết định thay thế, căn cứ được tham chiếu là `ZUN`.
2. Quyết định của đại diện có thẩm quyền xác nhận `WEP` là bản hiệu lực thay thế.
3. Bên hành chính được phép tham chiếu xác nhận đã ghi nhận quan hệ mới.
4. `ZUN` còn trong lịch sử; việc xem lịch sử phải đúng quyền, không biến bản cũ thành bản hiệu lực hiện tại.
5. Nhánh điểm có kết luận riêng: không thay đổi `PUS` hoặc bảng điểm do thay thế phiên bản này.

Không diễn giải vì sao nội dung được điều chỉnh hoặc điều chỉnh đó có ý nghĩa chuyên môn gì. Các thông tin ấy nằm ngoài phạm vi của bài và ngoài hộp tham chiếu.

### 7.6. Ảnh chụp kết thúc và điều kiện khép việc

| Nhánh | Kết luận cần có | Chủ xác nhận | Điều không bị thay đổi theo đề |
|---|---|---|---|
| Quan hệ hồ sơ | `MEX` được liên hệ về `QAV`, còn lịch sử và phê duyệt | Người duyệt định danh | Không phát sinh thêm lượt |
| Lịch | Giữ `TUL`, đóng phần chiếm ô của `NOK` | Người phụ trách lịch | `RAF` vẫn tồn tại |
| Hủy và điểm | `DAX` được duyệt hủy; `CAW` được điều chỉnh 40 điểm | Chủ quyết định hành chính và người duyệt điểm, mỗi bên trong phần mình | `PUS` giữ 80 điểm |
| Phiên bản | `WEP` thay `ZUN`, còn dấu vết và xác nhận phạm vi tham chiếu | Đại diện nhãn LIS và bên được phép tham chiếu | Không thay đổi điểm |
| Nhãn kín khác | `FOC`, `JIQ` giữ quan hệ theo phạm vi đã cho | Đại diện tương ứng khi cần xác nhận quan hệ | Không có kết luận nào về hoạt động bên trong |

Chỉ khép việc điều phối khi mọi nhánh liên quan có xác nhận phù hợp. Một xác nhận từ miền này không đóng thay phần còn thiếu của miền khác. Nếu nhánh lịch xong nhưng nhánh điểm chưa có người duyệt, ảnh chụp chung phải cho thấy “nhánh điểm còn chờ”, không ghi “hoàn tất liên thông”.

### 7.7. Bộ tiêu chí nghiệm thu của bảng kết thúc

Bộ sản phẩm mẫu gồm sơ đồ A–H ở mục 5, bảng trách nhiệm tại mục 4 và 6, bảng điểm tại mục 7.4, ảnh chụp kết thúc tại mục 7.6 cùng các tiêu chí sau. Đây là tiêu chí đánh giá bản phân tích trên giấy, không phải thao tác thử phần mềm.

| Mã | Cho trước (Given) | Khi xét trên bảng (When) | Kết quả cần thấy (Then) |
|---|---|---|---|
| NT1 | `QAV`, `MEX` chưa có quyết định quan hệ; `TUL`, `NOK` cùng chiếm `VIM` | Ghi nhận trùng ô lịch | Có việc chờ người duyệt định danh; chưa kết luận hai hồ sơ là một |
| NT2 | Quyết định hợp nhất chọn `QAV`; quyết định lịch giữ `TUL` | Rà soát hai nhánh đã có phê duyệt | `MEX` liên hệ về `QAV`, lịch sử còn; `NOK` thôi chiếm ô; `RAF` không phát sinh thêm hoặc bị xóa |
| NT3 | Hủy `DAX` và điều chỉnh `CAW` đã được đúng hai vai trò duyệt | Đối chiếu ảnh chụp kết thúc | A còn trách nhiệm 30, B còn 50; ròng A 30, B 20; B chờ 30; cả hai vế bằng 80 điểm |
| NT4 | Đại diện nhãn xác nhận `WEP` thay `ZUN` | Rà soát căn cứ tham chiếu | `WEP` hiệu lực, `ZUN` còn lịch sử; có xác nhận của bên được phép; không thêm yêu cầu hoặc điểm |
| NT5 | `FOC`, `JIQ` chỉ có quan hệ phạm vi đã cho | Tổng hợp bản đồ năm miền | Hai hộp vẫn kín, không phát sinh kết luận bên trong hoặc quyền xem mới |
| NT6 | Đã duyệt hủy `DAX` nhưng chưa duyệt điều chỉnh `CAW` | Đánh giá điều kiện khép việc chung | Nhánh hành chính có kết luận, nhánh điểm chờ người duyệt; chưa ghi bảng 80 điểm là kết quả đã được duyệt và chưa khép việc chung |

**Bốn điểm phân tích thiết kế:**

1. Tách thẻ hồ sơ, lịch, lượt, yêu cầu và phiên bản giúp NT2 không vô tình nhân thêm `RAF`, còn NT4 không bị hiểu thành yêu cầu mới.
2. Tách chủ quyết định hành chính khỏi chủ duyệt điểm giúp NT3 có đủ căn cứ cho từng nhánh; NT6 giữ được phần còn chờ thay vì tự chuyển kết luận giữa các miền.
3. Giữ quan hệ cũ và quyết định thay thế giúp người rà soát giải thích được lịch sử `MEX`, `NOK`, `ZUN` mà không biến chúng thành căn cứ hiện tại.
4. Chỉ cho từng vai trò biết kết luận cần thiết giúp NT5 không mở nội dung hộp kín; bảng điểm vẫn đối chiếu được mà không cần thông tin chuyên môn.

**Nhánh ngoại lệ hoàn chỉnh:** Với NT6, người điều phối giữ việc điểm ở trạng thái chờ, ghi người duyệt điểm là chủ việc và giữ ảnh chụp trước điều chỉnh làm căn cứ hiện tại của nhánh điểm. Khi đề bài bổ sung phê duyệt đủ 40 điểm theo phân chia đã cho, người đối chiếu mới xác nhận bảng mục 7.4; sau đó chỉ khép việc chung nếu những nhánh khác cũng đủ xác nhận. Nếu quyết định điểm khác dữ kiện đã cho, bản phân tích phải ghi còn thiếu dữ kiện thay vì tự chọn số thay thế.

## 8. Những tình huống chờ quyết định trên bản đồ

Các tình huống dưới đây là thảo luận bằng thẻ giấy, không phải hướng dẫn thử trên hệ thống.

| Tình huống | Cách diễn giải nghiệp vụ | Chủ việc cần xuất hiện | Tiêu chí khép việc |
|---|---|---|---|
| Có đề nghị gộp nhưng chưa có phê duyệt | Chưa được dùng quan hệ giả định làm căn cứ chung | Người duyệt định danh | Có quyết định rõ; các nhánh bị ảnh hưởng được rà soát |
| Đã duyệt hủy nhưng chưa duyệt điều chỉnh điểm | Nhánh hành chính có kết luận, nhánh điểm còn chờ | Người duyệt điểm | Có kết luận về từng bên trách nhiệm và đối chiếu khớp |
| Một vai trò còn dựa vào phiên bản cũ | Chưa đủ căn cứ nói phạm vi tham chiếu đã thống nhất | Chủ quản lý tham chiếu và đại diện nhãn liên quan | Vai trò được phép đã xác nhận căn cứ đúng; bản cũ còn dấu vết |
| Người xử lý đổi phạm vi công việc | Quyền cũ cần được rà soát, không mặc nhiên kéo dài | Người phê duyệt quyền tham chiếu | Có kết luận về phạm vi còn hợp lệ và phần kết thúc |
| Đề nghị điều chỉnh điểm không có căn cứ | Chưa được ghi như quyết định đã duyệt | Chủ quyết định hành chính và chủ trách nhiệm điểm | Căn cứ, thẩm quyền và phần trách nhiệm được thống nhất |
| Hai bên không đồng ý ai là chủ việc | Bản đồ còn thiếu quyết định quản trị | Người điều phối trình người có thẩm quyền phân công | Chủ việc và trách nhiệm phối hợp được xác nhận |

Không “làm sạch” bảng bằng cách bỏ các thẻ còn chờ. Các thẻ ấy biểu thị khoảng trống quyết định cần được giải quyết, không phải chi tiết thừa của bản đồ.

## 9. Dấu vết cần giữ ở mức nghiệp vụ

Dấu vết không chỉ là câu “đã sửa”. Một hồ sơ quyết định trên giấy cần đủ ngữ cảnh để người được phép rà soát có thể nối được trước và sau:

- Đối tượng hoặc quan hệ nào bị tác động, dùng đúng token của tình huống.
- Kết luận trước đó và kết luận đang có hiệu lực khác nhau ở điểm nào về mặt hành chính.
- Vai trò đề nghị, vai trò phê duyệt, phạm vi quyền và căn cứ được sử dụng.
- Những miền nào cần biết; miền nào không có nhu cầu và không được mở rộng quyền.
- Những nhánh đã xác nhận, những nhánh còn chờ và ai chịu trách nhiệm xử lý.
- Phần điểm nào được giữ, giảm, hoàn mô phỏng hoặc còn chờ; không ghi đè mất căn cứ trước thay đổi.

Chẳng hạn, quan hệ `MEX` về `QAV` không làm lịch sử `NOK` biến mất. Quan hệ `WEP` thay `ZUN` không làm như thể `ZUN` chưa từng tồn tại. Điều chỉnh `CAW` không xóa ảnh chụp 120 điểm ban đầu. Khả năng giải thích những chuyển tiếp ấy là kết quả cần đạt của bản đồ.

Giữ dấu vết không đồng nghĩa mở dấu vết cho mọi vai trò. Phạm vi xem lịch sử cũng là một quyết định quyền cần được nêu rõ.

## Lỗi thường gặp và cách sửa

### Lỗi 1: Dùng tên hệ thống thay cho chủ thể quyết định

Ghi “HIS duyệt gộp” chưa cho biết ai có thẩm quyền. Cách sửa là ghi vai trò duyệt định danh, kết luận được phép và phạm vi ảnh hưởng; nhãn HIS chỉ cho biết miền biểu diễn quan hệ hành chính trong bài.

Hệ quả là việc gộp có thể bị coi là đã duyệt dù chưa có vai trò nào chịu trách nhiệm xác nhận.

### Lỗi 2: Một trạng thái đại diện cho toàn bộ chuỗi

Nhãn “xong” có thể đang nói về lịch, yêu cầu, phiên bản hoặc điểm. Cách sửa là giữ các kết luận riêng và chỉ tổng hợp khi các nhánh thực sự đáp ứng điều kiện khép việc.

Hệ quả là người đọc bỏ sót nhánh điểm còn chờ và khép việc chung quá sớm, như trường hợp NT6.

### Lỗi 3: Vẽ mũi tên hai chiều mà không phân biệt trách nhiệm

“Trao đổi hai chiều” không cho biết bên nào khẳng định quan hệ, bên nào xác nhận hiệu lực nhãn. Cách sửa là tách hướng và chú thích kết luận theo thẩm quyền, như A/B và C/D trên sơ đồ.

Hệ quả là hai bên có thể cùng đợi xác nhận của nhau hoặc cùng nhận quyền quyết định một kết luận.

### Lỗi 4: Gộp hồ sơ thành xóa lịch sử

Nếu chỉ còn `QAV`, người đọc không giải thích được `MEX` và lịch `NOK` đã liên quan thế nào. Cách sửa là giữ quan hệ trước thay đổi, quyết định hợp nhất và dấu vết những nhánh đã rà soát.

### Lỗi 5: Đồng nhất thay phiên bản với thêm dịch vụ hoặc thêm điểm

Hai phiên bản tham chiếu không tự tạo hai thẻ yêu cầu hoặc hai phần trách nhiệm. Cách sửa là ghi rõ “cùng đối tượng, quan hệ thay thế”, rồi xem nhánh điểm có quyết định riêng nào hay không.

Hệ quả là một đối tượng bị đếm thành hai, làm sai số lượng thẻ yêu cầu hoặc tổng trách nhiệm điểm.

### Lỗi 6: Hoàn mô phỏng toàn bộ điểm cho một bên

Trong ví dụ, `CAW` có 40 điểm nhưng A chỉ được ghi nhận 10 điểm của phần này. Cách sửa là tách trách nhiệm, phần đã ghi nhận và phần chờ theo từng bên trước khi đối chiếu. Không dùng tổng thẻ thay cho phần của từng bên.

Hệ quả là phần ròng của A và phần chờ của B không còn khớp với trách nhiệm còn lại.

### Lỗi 7: Mở hộp kín để làm bản đồ có vẻ đầy đủ

Bổ sung nội dung không được cấp hoặc suy đoán hoạt động bên trong làm thay đổi phạm vi bài. Cách sửa là ghi “ngoài phạm vi, cần chủ có thẩm quyền xác nhận kết luận hành chính”; chỉ đưa quan hệ đã được cho lên bản đồ.

Hệ quả là người đọc có thể nhầm một suy đoán thành xác nhận của đại diện hộp kín và mở rộng quyền tham chiếu không có căn cứ.

## Bài thực hành

Mỗi bài dưới đây là một bài độc lập trên giấy. Token và điểm không có giá trị ngoài bài; không cộng các ca với nhau. Phần dữ kiện nhắc lại ở từng bài đủ để tự giải mà không cần kết quả bài trước.

### Bài 1: hoàn thiện chú giải trách nhiệm

Dùng bộ thẻ ở mục 7. Chọn hai đường nối bất kỳ từ A–H và viết mỗi đường thành một câu gồm: bên chịu trách nhiệm, kết luận được tham chiếu, bên được biết, mục đích và giới hạn quyền. Không đưa nội dung hộp kín hoặc chi tiết kết nối vào câu trả lời.

Chú giải đủ để giải riêng bài này:

| Đường | Bên chịu trách nhiệm và kết luận | Bên được biết, mục đích và giới hạn |
|---|---|---|
| A | Chủ việc hành chính xác nhận quan hệ và phạm vi được duyệt | Đại diện nhãn LIS dùng để rà soát quan hệ nhãn; không mở toàn bộ hồ sơ |
| B | Đại diện nhãn LIS xác nhận hiệu lực nhãn | Vai trò hành chính dùng để chọn căn cứ tham chiếu; không diễn giải nội dung hoặc quyết điểm |
| C | Chủ việc hành chính xác nhận quan hệ và phạm vi được duyệt | Đại diện nhãn RIS/PACS dùng để rà soát quan hệ nhãn; không mở toàn bộ hồ sơ |
| D | Đại diện nhãn RIS/PACS xác nhận hiệu lực nhãn | Vai trò hành chính dùng để chọn căn cứ tham chiếu; không diễn giải nội dung hoặc quyết điểm |
| E | Chủ việc hành chính xác nhận quan hệ nhãn trong phạm vi | Đại diện nhãn nhà thuốc dùng để rà soát quan hệ được giao; không suy hoạt động bên trong |
| F | Đại diện nhãn nhà thuốc xác nhận phần quan hệ thuộc mình | Vai trò hành chính dùng để xác nhận phạm vi bản đồ; không suy hoạt động bên trong |
| G | Chủ quyết định hành chính cung cấp quyết định đã duyệt | Người đối chiếu điểm dùng làm căn cứ xem xét; chưa phải phê duyệt điều chỉnh điểm |
| H | Chủ trách nhiệm điểm xác nhận bảng đã đối chiếu và duyệt | Vai trò hành chính biết kết luận liên quan; không đổi thẻ hoặc phiên bản của miền khác |

### Bài 2: phân tích ảnh chụp chưa hoàn tất

Ca riêng này có ảnh chụp ban đầu 120 điểm, trong đó `CAW` là 40 điểm. Đã có quyết định hủy thẻ yêu cầu gắn với `CAW`, nhưng chưa có phê duyệt điều chỉnh điểm; 80 điểm chỉ là tổng còn lại dự kiến nếu điều chỉnh đủ 40 điểm được duyệt.

Giả sử quyết định hợp nhất đã có, người phụ trách lịch đã xác nhận phần việc của mình, nhưng người duyệt điểm chưa quyết định về `CAW`. Viết ba dòng mô tả:

1. Nhánh nào có thể ghi đã có kết luận.
2. Nhánh nào phải giữ chờ và ai chịu trách nhiệm.
3. Vì sao chưa được dùng bảng 80 điểm như ảnh chụp đã được phê duyệt.

### Bài 3: đối chiếu độc lập bằng điểm không quy đổi

Đây là ca độc lập, không cộng vào mục 7. Một thẻ hư cấu `SOB` có 25 điểm, A chịu 10 và B chịu 15. A đã được ghi nhận 10, B chưa được ghi nhận điểm nào. Đề bài cho quyết định hủy và phê duyệt điều chỉnh đủ 25 điểm. Xác định số điểm hoàn mô phỏng cho A, số điểm giảm ở phần chờ của B và trách nhiệm còn lại. Giải thích vì sao không có 25 điểm hoàn mô phỏng cho A.

### Bài 4: phân biệt hiệu lực và lịch sử

Ca riêng này chỉ có một đối tượng tham chiếu với hai phiên bản `ZUN`, `WEP`, cùng liên quan một thẻ yêu cầu. Đại diện hộp kín có quyền xác nhận phiên bản; bên hành chính chỉ được tham chiếu; người rà soát chỉ được xem lịch sử. Đề cho kết luận điểm riêng là không thay đổi, không cho biết nội dung trong hộp.

Đại diện hộp kín chỉ xác nhận `WEP` thay `ZUN`; một người rà soát được quyền xem lịch sử nhưng không được đổi hiệu lực. Vẽ quan hệ giữa hai token và ghi riêng quyền xem lịch sử, quyền xác nhận phiên bản và kết luận về điểm trong tình huống mục 7.

Đầu ra cần có quan hệ hai phiên bản, bảng ba vai trò nói trên và một dòng kết luận điểm. Không cần biết nội dung của bất kỳ phiên bản nào để trả lời.

### Bài 5: thiết kế điều kiện khép một bản đồ nhỏ

Ca độc lập có thẻ hồ sơ `NUB`, lịch `FEQ`, lượt `VOT` và yêu cầu `KIR`; đề cho chuỗi quan hệ ấy đã được duyệt. Nhãn kín LIS `DEW` thuộc phạm vi `KIR`; nhãn kín RIS/PACS `GAX` và nhãn kín nhà thuốc `MUF` thuộc phạm vi `VOT`. Mỗi đại diện nhãn chỉ được xác nhận quan hệ của hộp mình. Chưa có xác nhận quan hệ `MUF`; hai đại diện nhãn còn lại đã xác nhận. Trách nhiệm điểm A 12, B 18 đã được duyệt, A được ghi nhận đủ 12, B chưa ghi nhận điểm nào; không có quyết định thay đổi điểm.

Lập bảng sáu dòng, mỗi dòng gồm kết luận, chủ xác nhận, vai trò được biết, giới hạn và trạng thái: quan hệ hành chính; nhãn LIS; nhãn RIS/PACS; nhãn nhà thuốc; điểm; khép việc chung. Viết thêm hai tiêu chí Cho trước–Khi–Thì cho trường hợp còn thiếu xác nhận `MUF` và trường hợp đại diện tương ứng đã xác nhận. Không mở hộp kín hoặc tự thay đổi điểm để khép việc.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Bài 1 cần giới hạn quyền rõ; câu chỉ có “HIS gửi sang LIS” chưa đủ. Ví dụ đường B: “Đại diện nhãn LIS chịu trách nhiệm xác nhận hiệu lực nhãn; vai trò hành chính được biết kết luận để chọn căn cứ tham chiếu, không được diễn giải nội dung hoặc quyết điểm.” Ví dụ đường G: “Chủ quyết định hành chính cung cấp quyết định đã duyệt cho người đối chiếu điểm để xem xét phần trách nhiệm, không thay người duyệt điểm chấp thuận điều chỉnh.” Các cặp đường khác đạt nếu giữ đúng năm thành phần theo chú giải; lý do là quyền được biết khác quyền quyết định.
2. Bài 2 có thể khép phần quan hệ hồ sơ và lịch theo xác nhận đã cho, nhưng nhánh điểm còn chờ người duyệt. Bảng 80 điểm mới là kết quả giả định nếu được duyệt, chưa phải kết luận hiện tại. Ba dòng đầu ra tương ứng là: quan hệ hồ sơ và lịch đã có kết luận; điểm chờ người duyệt điểm; ảnh chụp điểm đã duyệt vẫn là 120, còn 80 chưa đủ căn cứ thay thế. Quyết định hủy hành chính không phê duyệt thay nhánh điểm.
3. Bài 3: A hoàn mô phỏng 10 điểm; B giảm phần chờ 15 điểm; trách nhiệm còn lại bằng 0. Tổng giảm 25 điểm gồm hai phần khác nhau, không phải hoàn 25 điểm cho một bên. Đối chiếu: ròng A là 10 − 10 = 0; ròng B là 0; phần chờ B là 15 − 15 = 0. Không có 25 điểm đã ghi nhận cho A để hoàn mô phỏng.
4. Bài 4 cần giữ được `ZUN` trong lịch sử, đặt `WEP` là bản thay thế theo người có thẩm quyền và ghi “không thay đổi điểm” theo dữ kiện. Quyền xem lịch sử không cho quyền quyết định hiệu lực. Quan hệ vẽ trên giấy là `WEP` thay `ZUN` của cùng đối tượng; đại diện nhãn xác nhận hiệu lực, bên hành chính xác nhận đang tham chiếu bản hiệu lực trong phạm vi được phép, người rà soát xem chuỗi cũ và mới nhưng không đổi kết luận. Tách ba vai trò giúp giữ lịch sử mà không đưa bản cũ trở lại làm căn cứ hiện tại.
5. **Bài 5:** Bảng gợi ý dưới đây tách xác nhận từng miền khỏi khép việc chung; phần đã duyệt không được mở rộng thẩm quyền chỉ vì nhánh khác còn chờ.

| Dòng | Kết luận và chủ xác nhận | Vai trò được biết và giới hạn | Trạng thái |
|---|---|---|---|
| Hành chính | `NUB`–`FEQ`–`VOT`–`KIR` đúng quan hệ; chủ quyết định hành chính | Đại diện nhãn chỉ biết phạm vi liên quan; không tự đổi quan hệ | Đã duyệt theo đề |
| LIS | `DEW` thuộc `KIR`; đại diện nhãn LIS | Bên hành chính biết quan hệ; không mở hộp | Đã xác nhận |
| RIS/PACS | `GAX` thuộc `VOT`; đại diện nhãn RIS/PACS | Bên hành chính biết quan hệ; không mở hộp | Đã xác nhận |
| Nhà thuốc | Đề nêu `MUF` thuộc `VOT`; đại diện nhãn nhà thuốc còn phải xác nhận phần mình | Bên hành chính biết việc còn thiếu; không suy hoạt động bên trong | Chờ đại diện nhãn nhà thuốc |
| Điểm | A chịu 12, B chịu 18; người duyệt điểm | Bên hành chính biết tổng kết; không được đổi nhãn hoặc điểm | Đã duyệt: tổng 30, ròng 12, chờ 18 |
| Khép việc chung | Người điều phối tổng hợp, không phê duyệt thay từng chủ việc | Người rà soát xem kết luận và phần chờ theo phạm vi | Chưa khép vì thiếu xác nhận `MUF` |

- Tiêu chí còn chờ: **Cho trước** các kết luận như đề và `MUF` chưa được đại diện xác nhận; **Khi** rà soát khép việc chung; **Thì** giữ việc chờ đúng đại diện, không mở hộp và không đổi bảng 30 điểm.
- Tiêu chí đủ xác nhận: **Cho trước** các kết luận cũ giữ hiệu lực và có thêm xác nhận quan hệ `MUF` của đúng đại diện; **Khi** điều phối rà soát đủ sáu dòng; **Thì** có thể khép việc chung với dấu vết trước và sau, vẫn giữ tổng 30 điểm, ròng 12 và chờ 18. Chờ ghi nhận điểm là trạng thái đã được đối chiếu, không phải thiếu phê duyệt điểm trong ca này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn và một lượt khám phải là hai thẻ khác nhau trong bản đồ?
2. Một mũi tên có tên bên gửi và bên nhận đã đủ thể hiện trách nhiệm nghiệp vụ chưa? Còn thiếu điều gì?
3. Vì sao người được xem lịch sử không tự có quyền chọn phiên bản hiệu lực?
4. Có thể khép việc đối chiếu khi vẫn còn điểm chờ ghi nhận không? Phân biệt với chờ phê duyệt điều chỉnh điểm.
5. Tại sao gộp quan hệ hồ sơ không cho phép tự mở rộng quyền tham chiếu của mọi miền?
6. Trong bài, nhãn hộp kín đã được xác nhận cho phép kết luận những gì và không cho phép kết luận những gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch giữ một ô trừu tượng, còn lượt là ngữ cảnh hành chính đã được xác nhận. Tách thẻ giúp quyết định đóng chiếm ô không tự xóa lượt hoặc tạo thêm lượt.
2. Chưa đủ. Cần nêu kết luận nào, chủ có thẩm quyền, căn cứ, mục đích tham chiếu, giới hạn quyền và bằng chứng khép phần việc; nếu thiếu, hướng mũi tên không giải thích được bên nào quyết định.
3. Xem lịch sử phục vụ rà soát, còn xác nhận hiệu lực là một quyền quyết định riêng. Đánh đồng hai quyền có thể khiến bản cũ bị dùng lại làm căn cứ dù đã có quyết định thay thế.
4. Có, nếu trách nhiệm, ròng và phần chờ đã đối chiếu khớp và đủ phê duyệt trong phạm vi khép việc. Chờ ghi nhận là một kết luận về bảng điểm; chờ phê duyệt điều chỉnh là một khoảng trống quyết định, nên chưa thể coi ảnh chụp dự kiến là kết quả được duyệt.
5. Quyết định gộp chỉ xác nhận quan hệ đối tượng. Mục đích và phạm vi quyền là trục riêng, cần được người có thẩm quyền rà soát; có thêm quan hệ không đồng nghĩa mọi miền có thêm nhu cầu được biết.
6. Chỉ kết luận quan hệ hoặc hiệu lực nhãn đúng phạm vi đại diện đã xác nhận. Không suy ra nội dung, hoạt động bên trong, thẩm quyền của hộp khác hoặc trách nhiệm điểm; những việc ấy không nằm trong lời xác nhận được cho.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được năm loại thẻ: hồ sơ, lịch, lượt, chỉ định và tham chiếu kết quả; không dùng một thẻ thay loại khác.
- [ ] Mỗi đường A–H có bên chịu trách nhiệm kết luận, bên được biết, mục đích và giới hạn rõ ràng.
- [ ] Các nhãn HIS, LIS, RIS/PACS, nhà thuốc, tài chính đều có vai trò chủ việc; không lấy tên phần mềm thay người phê duyệt.
- [ ] Tình huống trùng ô chưa duyệt quan hệ hồ sơ vẫn hiện việc chờ đúng người; không tự gộp.
- [ ] Sau hợp nhất, còn quan hệ `MEX` về `QAV`, lịch sử `NOK` và xác nhận riêng của người phụ trách lịch; `RAF` không bị nhân thêm.
- [ ] Nhánh hủy và nhánh điểm có phê duyệt riêng; `CAW` giảm 40 gồm A hoàn mô phỏng 10 và B giảm phần chờ 30.
- [ ] Bảng kết thúc khớp trách nhiệm A 30, B 50 và ròng 50 cộng chờ 30 bằng 80 điểm; không lẫn với các bài độc lập.
- [ ] Chuỗi `WEP` thay `ZUN` giữ lịch sử và xác nhận của bên tham chiếu; không tự thêm yêu cầu hoặc điểm.
- [ ] Quyền xem hiện tại, quyền xem lịch sử và quyền quyết định được tách; thay phạm vi công việc có kết luận rà soát quyền.
- [ ] Nhánh thiếu xác nhận có chủ việc và tiêu chí bổ sung rõ; khép việc chung không che mất phần còn chờ quyết định.
- [ ] LIS, RIS/PACS và nhà thuốc vẫn là hộp kín; bản đồ không chứa nội dung chuyên môn, kết nối thật hoặc dữ liệu thật; mọi số chỉ là điểm không quy đổi.
- [ ] Tiêu chí nghiệm thu, bài thực hành và đáp án thống nhất dữ kiện; tài liệu tham khảo hỗ trợ nguyên tắc quản trị, không bị coi là phân công bắt buộc của cơ sở thật.

## Tổng kết

Một bản đồ liên thông ở mức nghiệp vụ cần cho người đọc tìm được chủ quyết định, căn cứ, phạm vi được biết và công việc còn thiếu. Trong mô hình này, HIS biểu diễn quan hệ hành chính; LIS, RIS/PACS và nhà thuốc giữ nguyên là nhãn hộp kín; tài chính chỉ đối chiếu điểm không quy đổi. Không miền nào được tự biến kết luận của mình thành kết luận thay cho mọi miền khác.

Khi trình bày bản đồ, hãy chỉ ra năm đối tượng riêng biệt, quan hệ phiên bản, giới hạn quyền và phần trách nhiệm của từng bên. Những điều ấy giúp giải thích được đặt trùng lịch, gộp hồ sơ có phê duyệt, hủy yêu cầu đã ghi nhận điểm và điều chỉnh tham chiếu có lưu vết mà không cần mở nội dung chuyên môn hoặc thiết kế kết nối.

## Tài liệu tham khảo

Tài liệu tham khảo về quản trị ở mức khái niệm:

- [WHO data principles](https://data.who.int/about/data/who-data-principles): tham khảo về trách nhiệm quản trị, quyền riêng tư, nguồn gốc và dấu vết dữ liệu. Không dùng trang này để suy ra quyền chia sẻ mặc định hoặc quy trình cụ thể của một cơ sở.
- [NIST Privacy Framework – Frequently Asked Questions](https://www.nist.gov/privacy-framework/frequently-asked-questions): mô tả khung tự nguyện về quản lý rủi ro quyền riêng tư và mối liên hệ giữa mục tiêu nghiệp vụ, vai trò, trách nhiệm và hoạt động bảo vệ quyền riêng tư. Khung không thay quyết định quản trị tại từng tổ chức.
- [OECD – Health Data Governance for the Digital Age](https://www.oecd.org/en/publications/health-data-governance-for-the-digital-age_68b60796-en.html): tra cứu quan hệ giữa quản trị dữ liệu y tế, khả năng liên thông, chia sẻ và bảo vệ quyền riêng tư trong báo cáo năm 2022. Chỉ dùng làm nền khái niệm, không suy ra quyền truy cập hay cách triển khai cho một cơ sở cụ thể.

Các phân công, token, quan hệ và điểm trong bài là thiết kế sư phạm hư cấu của tình huống, không phải quy định do WHO hoặc NIST ban hành và không phải hướng dẫn vận hành cơ sở y tế thật.

Tương tự, nguồn OECD không quy định bộ thẻ, phân công vai trò hoặc phép tính điểm lớp học của bài này.
