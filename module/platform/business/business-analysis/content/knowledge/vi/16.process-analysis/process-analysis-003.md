# Nhận diện lãng phí, bước trùng lặp và hoạt động không tạo giá trị

Rút ngắn quy trình không đơn giản là xóa bớt ô trên sơ đồ. Một bước kiểm tra có thể bảo vệ điều kiện tiếp nhận hoặc thẩm quyền; một thao tác nhập lại có thể đang bù cho dữ liệu chưa được chia sẻ. BA cần hiểu kết quả khách hàng cần, bằng chứng công việc đang diễn ra và ràng buộc phải giữ trước khi đề xuất thay đổi.

Bài học thuộc chương **Phân tích quy trình** của module Business Analysis. Bạn sẽ tìm dấu hiệu lãng phí, kiểm tra bước trùng lặp và phân biệt cơ hội giảm công sức với cơ hội giảm thời gian chờ. Ví dụ chính là phiếu đề nghị; các tình huống hoàn tiền và API giao hàng giúp nhận ra hoạt động có vẻ lặp nhưng thực chất là kiểm soát cần thiết.

## 1. Mục tiêu và nguyên tắc phân tích

Sau bài học, bạn có thể:

- Xác định giá trị từ đầu ra và người sử dụng kết quả của quy trình.
- Phân biệt công việc trực tiếp tạo giá trị, công việc cần thiết trong điều kiện hiện tại và ứng viên lãng phí.
- Nhận ra các dấu hiệu chờ, làm lại, nhập trùng, chuyển giao thừa hoặc tạo đầu ra không được dùng.
- Kiểm tra hai bước có thực sự trùng về mục đích, đầu vào, thời điểm và mức bảo đảm hay không.
- Tính thời gian trôi qua, thời gian thao tác và công sức theo dữ liệu có giới hạn rõ.
- Viết cơ hội cải tiến có căn cứ, tiêu chí bảo vệ kết quả và cách đo sau thay đổi.

Trong bài, “lãng phí” mô tả đặc điểm của công việc hoặc luồng vận hành, không đánh giá giá trị của người thực hiện. Một người có thể phải làm nhiều việc bù để hệ thống vẫn phục vụ được khách hàng. Hiểu lý do tồn tại của việc đó là bước đầu để cải thiện.

## 2. Giá trị phải gắn với khách hàng và kết quả

### 2.1. Bắt đầu từ đầu ra dùng được

Hỏi: quy trình phục vụ ai, giúp họ đạt mục tiêu gì và đầu ra nào làm họ tiếp tục được việc? Khách hàng có thể là người bên ngoài, bên nội bộ nhận đầu ra hoặc công đoạn sau. Không đồng nhất khách hàng của mọi quy trình với người trả tiền.

Ví dụ, ở phạm vi tiếp nhận và định tuyến phiếu, người gửi cần biết phiếu đã được tiếp nhận hay cần sửa gì; người duyệt cần nhận hồ sơ đủ điều kiện ở đúng cấp. Một đầu ra “đã chuyển” nhưng thiếu chứng từ hoặc gửi sai nơi chưa đáp ứng mục tiêu đó.

Lean Enterprise Institute đặt giá trị từ góc nhìn khách hàng và phân biệt hoạt động khách hàng đánh giá có giá trị với hoạt động chỉ cần do cách vận hành hiện tại. Xem [LEI: Value](https://www.lean.org/lexicon-terms/value/).

Trong dịch vụ nội bộ, việc hỏi “người dùng có trả tiền cho bước này không?” chỉ là một gợi ý thảo luận, chưa đủ để quyết định. Cần xem đầu ra, chất lượng, quyền hạn và nghĩa vụ đã được xác nhận trong phạm vi, đặc biệt khi người dùng muốn đi nhanh nhưng quy trình có kiểm soát bắt buộc.

### 2.2. Ba nhóm công việc dùng trong bài

| Nhóm phân tích | Cách nhận diện | Hướng xử lý ban đầu |
|---|---|---|
| Trực tiếp tạo giá trị theo mục tiêu đã xác nhận | Tạo hoặc thay đổi đầu ra theo cách người nhận cần và dùng được | Bảo vệ chất lượng, làm đúng, giảm gián đoạn |
| Cần thiết trong điều kiện hiện tại | Chưa trực tiếp tạo giá trị theo cách phân loại đã chọn nhưng bảo vệ kiểm soát, khả năng thực hiện hoặc yêu cầu đã xác nhận | Làm gọn cách thực hiện, xem có thể thiết kế lại mà giữ kết quả/bảo đảm không |
| Không cần thiết hoặc nghi lãng phí | Tiêu tốn thời gian/công sức mà chưa chứng minh đóng góp cần có; có khả năng loại hoặc giảm mà không làm mất kết quả/kiểm soát | Kiểm chứng căn cứ, thử phương án và đo tác động |

Cách chia này phục vụ phân tích trong bài, cần thống nhất tiêu chí với bên nghiệp vụ. LEI cũng phân biệt công việc tạo giá trị, công việc thiết yếu nhưng không trực tiếp thêm giá trị và lãng phí trong [Lean Operations](https://www.lean.org/explore-lean/operations/).

Không dùng nhãn “cần thiết” để miễn xem xét mãi mãi. Một bước nhập lại có thể cần để phục vụ báo cáo hiện tại nhưng vẫn là cơ hội cải tiến cách cung cấp dữ liệu. Ngược lại, nhãn “không trực tiếp tạo giá trị” chưa cho quyền bỏ kiểm soát trước khi có phương án thay thế được xác nhận.

### 2.3. Câu hỏi đánh giá một bước

1. Bước tạo đầu ra, quyết định hoặc bằng chứng gì? Ai dùng nó?
2. Nếu bỏ bước nhưng giữ nguyên các phần khác, điều gì có thể mất hoặc sai?
3. Có quy tắc hoặc yêu cầu độc lập nào bắt buộc kết quả của bước không?
4. Đầu vào đã có đủ ở nơi khác chưa, cùng phiên bản và cùng nghĩa không?
5. Bước đang làm đúng chức năng hay chủ yếu sửa lỗi từ trước?
6. Có thể giữ kết quả/bảo đảm bằng cách ít công sức hơn không?

Nếu chưa biết ai dùng đầu ra, ghi câu hỏi “chưa xác định người sử dụng” thay vì kết luận ngay “không ai dùng”. Cần quan sát cả chu kỳ báo cáo, ca ngoại lệ và người nhận trước khi quyết định bỏ.

## 3. Nhận diện dấu hiệu lãng phí trong quy trình thông tin

Lean thường dùng các nhóm lãng phí như lỗi/làm lại, sản xuất thừa, chờ, vận chuyển, tồn, chuyển động và xử lý thừa; một cách mở rộng còn nêu chưa tận dụng năng lực con người. Xem [ASQ: What is Lean?](https://asq.org/quality-resources/lean). Các ví dụ văn phòng sau là ứng dụng giả lập, không phải kết luận rằng hễ có một dấu hiệu là phải bỏ ngay.

| Nhóm dấu hiệu | Ví dụ trong xử lý thông tin | Bằng chứng nên tìm |
|---|---|---|
| Lỗi và làm lại | Sửa mã, sửa cấp, nhập lại vì sai phiên bản | Mã ca, nội dung trước/sau, lý do và công sức sửa |
| Tạo thừa | Lập báo cáo hoặc gửi bản sao trước nhu cầu, không rõ bên dùng | Người nhận, lần sử dụng thật, yêu cầu về thời điểm |
| Chờ | Hồ sơ nằm trong hàng, chờ câu trả lời hoặc chờ gom lô | Hai mốc cùng nghĩa, trạng thái chờ và nguyên nhân cần kiểm tra |
| Chuyển giao thừa | Chuyển cùng gói dữ liệu qua nhiều bên chỉ để chuyển tiếp | Bên giao/nhận, đầu ra mới, trách nhiệm hoặc kiểm soát được tạo |
| Tồn việc | Nhiều hồ sơ mở không rõ chủ xử lý, tuổi chờ tăng | Số việc còn mở tại thời điểm chốt, tuổi việc, điều kiện loại trùng |
| Tìm kiếm/di chuyển | Mở nhiều nơi tìm bản đúng, hỏi lại mã hồ sơ | Đường đi quan sát, số lần tìm, dữ liệu thiếu hoặc khó truy cập |
| Xử lý thừa | Gõ lại cùng dữ liệu, định dạng quá mức, kiểm tra lặp không thêm bảo đảm | Mục đích, đầu vào, quy tắc và kết quả của từng lần |
| Năng lực chưa được dùng đúng | Người có chuyên môn dành nhiều thời gian chép bảng vì thiếu chia sẻ dữ liệu | Cơ cấu công việc, nhu cầu thực tế và cách bố trí được xác nhận |

Các nhãn có thể chồng lên nhau: sai cấp dẫn đến chuyển giao thêm, chờ rồi làm lại. Không cộng mọi nhãn thành nhiều sự cố hoặc nhiều khoản tiết kiệm cho cùng một thao tác. Dùng nhận diện ca và một cách tổng hợp nhất quán.

### 3.1. Chờ lâu chưa chỉ ra nguyên nhân

Hồ sơ có thể chờ vì đến sai nơi, thiếu dữ liệu, gom lô, thiếu người đủ quyền hoặc nhiều nhu cầu dồn tới. Cũng có thể có khoảng chờ bắt buộc theo chính sách đã xác nhận. Mốc thời gian chỉ cho thấy khoảng kéo dài, chưa tự xác định nguyên nhân hoặc phần có thể giảm.

Người duyệt bắt đầu muộn chưa chứng minh họ rảnh hoặc làm việc chậm; họ có thể đang xử lý việc khác. Đo thời gian hồ sơ chờ khác đo thời gian người thực hiện không làm việc.

### 3.2. Tồn việc khác số dòng nhật ký

Một hồ sơ có thể có nhiều sự kiện và nhiều lần gửi. Đếm mọi dòng như một việc mở sẽ phóng đại tồn. Cần nhận diện đối tượng, trạng thái hiện tại và thời điểm chốt; giữ sự kiện để giải thích lịch sử nhưng không lẫn đơn vị đếm.

Tương tự, chờ ở hai hàng liên tiếp khác một hàng bị nhân đôi do truyền lại. Phân biệt chúng trước khi tìm nút thắt hoặc ước lượng nhu cầu năng lực.

## 4. Khi nào hai bước thực sự trùng lặp?

Hai bước cùng tên chưa chắc cùng chức năng; hai bước khác tên vẫn có thể cùng xử lý một dữ liệu mà không tạo thêm kết quả. Dùng bảng so sánh thay vì chỉ nhìn nhãn activity:

| Mặt cần so | Câu hỏi |
|---|---|
| Mục tiêu | Hai bước bảo vệ cùng điều kiện hay hai mục tiêu độc lập? |
| Đối tượng và phiên bản | Có cùng phiếu, cùng bản gửi, cùng bộ chứng từ không? |
| Đầu vào/quy tắc | Có thông tin mới hoặc quy tắc khác giữa hai bước không? |
| Người thực hiện/quyền | Có yêu cầu kiểm tra độc lập hoặc thẩm quyền khác đã xác nhận không? |
| Kết quả/bằng chứng | Bước sau có tạo bằng chứng, quyết định hoặc độ bảo đảm mới không? |
| Thời điểm | Dữ liệu có thể thay đổi sau bước đầu nên phải kiểm tra lại không? |
| Cách sử dụng | Người nhận có cần cả hai kết quả vì mục đích khác nhau không? |

Ví dụ, kiểm tra cùng số tiền trên cùng bản gửi lần hai mà không có mục đích kiểm soát riêng là ứng viên trùng. Nhưng khi người gửi sửa tiền từ 19.999.999 lên 20.000.000 đồng, kiểm tra lại bản mới có ý nghĩa; bỏ nó có thể chọn sai cấp.

Kiểm tra ở giao diện và ở điểm tiếp nhận có thể cùng kiểm một điều kiện nhưng phục vụ phản hồi sớm và bảo vệ dữ liệu từ các kênh khác. Không xóa kiểm tra ở điểm có thẩm quyền chỉ vì giao diện đã có thông báo. Cần thiết kế chia sẻ quy tắc để giảm mâu thuẫn, không mặc nhiên chỉ giữ một chỗ kiểm tra trong mọi kiến trúc.

### Mẫu ghi một ứng viên trùng

```text
Mã ứng viên:
Bước A/B, phạm vi và mã ca:
Đầu vào/phiên bản được dùng ở mỗi bước:
Quy tắc và đầu ra của mỗi bước:
Bằng chứng giống/khác:
Mục đích kiểm soát độc lập đã xác nhận hay còn mở:
Công sức/ảnh hưởng đã quan sát:
Phương án cần đánh giá và điều kiện không được mất:
```

Mức “nghi trùng” cho phép tiếp tục điều tra. Chỉ kết luận bỏ khi đã có căn cứ về nhu cầu, kiểm soát, ảnh hưởng và quyết định của bên có trách nhiệm.

## 5. Thu bằng chứng trước khi tính cơ hội cải tiến

### 5.1. Lập đường cơ sở có phạm vi

Cần biết đơn vị phân tích là phiếu, lần gửi, lượt chờ, giao dịch hay sự kiện. Chọn điểm bắt đầu/kết thúc và thời kỳ dữ liệu. Với hoạt động có nhiều kênh/đơn vị, ghi mẫu đã có và phần chưa quan sát.

Kết hợp quan sát người thực hiện, hồ sơ và nhật ký với hỏi bên giao/nhận. Một tài liệu quy trình cho biết cách quy định nhưng chưa chứng minh việc đang diễn ra đúng như vậy. Lời kể “lần nào cũng nhập hai lần” cần ca và dữ liệu để xác định phạm vi thật.

Nếu chọn chủ đích nhiều ca lỗi để tìm vấn đề, không dùng tỷ lệ của mẫu đó để suy ra tỷ lệ toàn hệ thống. Một ca đủ để mô tả một hiện tượng đã quan sát, chưa đủ để dự báo chi phí hằng năm.

### 5.2. Ghi riêng sự kiện, diễn giải và đề xuất

| Lớp | Ví dụ |
|---|---|
| Quy tắc | Đủ điều kiện và từ 20 triệu thì giám đốc duyệt |
| Dấu vết | PH-W01 vào hàng trưởng bộ phận lúc 09:10; sửa sang giám đốc lúc 09:31 |
| Phân tích | Có sai cấp lần đầu và công việc làm lại phát sinh |
| Giả thuyết | Có thể liên quan gợi ý cấp hoặc cách thao tác; chưa xác minh |
| Phương án | Đánh giá cách áp dụng quy tắc và ghi nhận kết quả để tránh sai; cần kiểm chứng |

Không viết “do nhân viên thiếu ý thức” thay cho nguyên nhân đã chứng minh. Cần hiểu thông tin, công cụ, phân công và hoàn cảnh dẫn tới hành vi. Cũng không coi mọi thao tác bù của nhân viên là quy trình tương lai phải giữ nguyên.

### 5.3. Xác định đầu ra mà công cụ phụ đang phục vụ

Khi thấy bảng tính hoặc kênh trao đổi riêng, hỏi ai dùng, dùng dữ liệu gì, tần suất, quyết định nào dựa trên đó và nguồn nào là hiện hành. Bảng phụ có thể đang phục vụ phân công, nhắc việc hoặc đối soát mà ứng dụng chưa có.

Nếu mục tiêu chỉ là loại nhập lại, có thể xem xét cung cấp dữ liệu theo cách khác trong khi giữ kết quả quản lý cần thiết. Xóa bảng mà không thay nhu cầu theo dõi có thể làm công việc rơi khỏi trách nhiệm; tự động chép mọi cột sang bảng cũng có thể chỉ làm thao tác thừa chạy nhanh hơn.

## 6. Ví dụ tự chứa: phiếu có nhập lại, kiểm tra lặp và sửa sai cấp

### 6.1. Quy tắc bắt buộc

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền là số nguyên dương |
| R2 | Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ, đủ chứng từ: dưới 20 triệu đồng chọn trưởng bộ phận, từ 20 triệu đồng chọn giám đốc |
| R4 | Đo thời gian chờ và tỷ lệ sai cấp |

Không đề xuất bỏ R1/R2 để giảm số bước. Không thêm một lượt duyệt trưởng bộ phận trước giám đốc cho mọi phiếu vì nghĩ như vậy “chắc hơn”, khi dữ kiện chỉ quy định một cấp theo ngưỡng. Nếu cần thay chính sách, đó phải là quyết định được xác nhận riêng, không phải cách làm cho bài tập nhanh hơn.

### 6.2. Dòng thời gian giả lập PH-W01

Dữ liệu dưới đây **được bổ sung cho bài học**, chưa phải hiện trạng của tổ chức thật:

- Phiếu PH-W01 có số tiền 20.000.000 đồng, là số nguyên dương, chứng từ đã xác định đủ.
- Phạm vi từ lúc bắt đầu tiếp nhận 08:55 tới khi giám đốc bắt đầu xử lý 10:01 cùng ngày, cùng múi giờ.
- Các khoảng không chồng lấn và bao hết phạm vi. Mỗi khoảng thao tác ghi một người làm trong thời gian đó; chưa có hoạt động phụ khác ngoài bảng. Vì vậy có thể tính phút-người theo dữ liệu đã cho.
- Bảng phụ được dùng để theo dõi việc, nhưng người dùng/nhu cầu chi tiết chưa khảo sát đầy đủ. Lần kiểm tra lặp dùng đúng cùng phiên bản đầu vào, chưa xác nhận có yêu cầu kiểm tra độc lập.
- Việc sửa cấp được đưa vào dữ liệu để phân tích lịch sử; không đặt thành chính sách chung cho mọi phiếu.

| Khoảng | Hoạt động hoặc tình trạng | Số phút | Bằng chứng giả lập |
|---|---|---:|---|
| 08:55–09:00 | Tiếp nhận, kiểm tra tiền rồi chứng từ | 5 | Nội dung phiếu và kết quả kiểm tra của phiên bản đang xét |
| 09:00–09:04 | Gõ lại các dữ liệu đã có sang bảng theo dõi | 4 | Quan sát thao tác, các trường nguồn/đích |
| 09:04–09:08 | Kiểm tra lại cùng tiền/chứng từ trên cùng phiên bản | 4 | Nội dung/quy tắc không đổi; mục đích kiểm tra độc lập chưa rõ |
| 09:08–09:10 | Chọn cấp và ghi nhận vào trưởng bộ phận | 2 | Quyết định thực tế và mốc vào hàng 09:10 |
| 09:10–09:25 | Phiếu nằm ở hàng trưởng bộ phận, chưa bắt đầu | 15 | Lượt hàng cũ và trạng thái |
| 09:25–09:31 | Kiểm tra nguyên nhân trường hợp, sửa cấp; rời hàng cũ và tạo lượt giám đốc lúc 09:31 | 6 | Lịch sử trước/sau và mã lượt mới |
| 09:31–10:01 | Phiếu chờ giám đốc; giám đốc bắt đầu lúc 10:01 | 30 | Hai mốc của lượt giám đốc |

### 6.3. Nhận diện cơ hội và kiểm soát phải giữ

| Công việc/tình trạng | Phân tích trong phạm vi ví dụ | Kết luận chưa được suy ra |
|---|---|---|
| Kiểm tra tiền và chứng từ lần đầu | Bảo vệ R1/R2; cần giữ kết quả kiểm tra, có thể cải thiện cách làm | Không bỏ vì coi mọi kiểm tra không trực tiếp tạo giá trị |
| Gõ lại bảng phụ | Ứng viên xử lý thừa/chia sẻ dữ liệu chưa hiệu quả | Chưa đủ để bỏ nhu cầu theo dõi hoặc toàn bộ bảng |
| Kiểm tra lại cùng phiên bản | Nghi trùng; cần xác nhận mục đích bảo đảm độc lập và đầu ra được dùng | Chưa chắc 4 phút được bỏ hoàn toàn |
| Chọn cấp | Chức năng cần có nhưng kết quả lần này sai R3 | Không bỏ chọn cấp; cần thực hiện đúng và tìm yếu tố dẫn đến sai |
| Nằm ở hàng sai | Khoảng chờ phát sinh trên đường định tuyến sai | Chưa đủ căn cứ quy lỗi một cá nhân hoặc cho rằng người đó rảnh |
| Sáu phút sửa | Công việc làm lại có bằng chứng cho ca hiện tại | Chưa có nguyên nhân gốc hoặc mức tái diễn toàn hệ thống |
| Chờ đúng cấp | Khoảng cần phân tích thêm về dòng việc, năng lực, thông tin và phân công | Không khẳng định toàn bộ 30 phút có thể loại ngay |

Người nhận đúng tại 20 triệu là giám đốc. Việc PH-W01 đang ở hàng trưởng bộ phận là sai cấp lần đầu, dù sau đó sửa. “Hiện tại đúng” không xóa công sức sửa và khoảng chờ đã xảy ra.

### 6.4. Tính thời gian và công sức theo dữ liệu

```text
Thời gian trôi qua trong phạm vi
= 10:01 − 08:55 = 66 phút

Tổng khoảng thao tác đã ghi
= 5 + 4 + 4 + 2 + 6 = 21 phút

Tổng khoảng phiếu nằm chờ đã ghi
= 15 + 30 = 45 phút

Đối chiếu phạm vi không chồng lấn
= 21 + 45 = 66 phút
```

Vì mỗi khoảng thao tác có một người làm và không có hoạt động chồng theo giả định, công sức đã ghi là 21 phút-người. Trong quy trình có nhiều người làm song song hoặc làm việc khác giữa chừng, không được lấy chênh hai mốc làm công sức hoặc cộng chồng để suy tổng thời gian trôi qua.

Tỷ lệ khoảng thao tác trong phạm vi là `21/66 ≈ 31,8%`. Đây **không phải tỷ lệ thời gian tạo giá trị**: 21 phút còn gồm nhập lại, kiểm tra nghi trùng và sửa lỗi. Muốn tính tỷ lệ giá trị phải có phân loại từng khoảng đã được thống nhất; dữ liệu hiện tại chưa đủ.

### 6.5. Không biến “công sức quan sát” thành lợi ích đã chứng minh

Có 8 phút thao tác thuộc hai ứng viên cần đánh giá là nhập lại 4 phút và kiểm tra lại 4 phút. Có thêm 6 phút làm lại do sai cấp trong ca. Tổng 14 phút này mô tả công sức liên quan trong ca, **chưa là 14 phút chắc chắn tiết kiệm**.

Cần xác nhận phần nào giữ kết quả quản lý/kiểm soát, công sức của phương án thay thế và mức phát sinh thực tế. Ngay cả khi giảm được một phần thao tác, mốc bắt đầu duyệt có thể còn phụ thuộc hàng chờ. Không lấy 14 trừ 66 rồi hứa thời gian hoàn tất mới là 52 phút nếu chưa thử hoặc mô hình hóa các phụ thuộc.

Tương tự, không cộng 14 phút thao tác với 45 phút chờ rồi tuyên bố 59 phút có thể tiết kiệm. Chúng có loại ảnh hưởng và điều kiện giảm khác nhau. Chuyển công sức thành tiền hoặc dự báo cả năm cần tập dữ liệu đại diện, tần suất, phương pháp và giả định rõ; bài chưa có các căn cứ đó.

## 7. Phép đo cần giữ đúng nghĩa

R4 yêu cầu đo nhưng chưa chốt định nghĩa. Hai công thức sau là **đề xuất cần nghiệp vụ xác nhận**.

### 7.1. Thời gian chờ duyệt của một lượt

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Với PH-W01, lượt giám đốc chờ 30 phút, từ 09:31 tới 10:01. Lượt trưởng bộ phận từ 09:10 tới 09:25 có 15 phút nằm chờ rồi rời hàng để sửa, chưa có mốc bắt đầu xử lý. Không lấy 09:25 làm mốc bắt đầu giả; báo riêng lượt kết thúc vì chuyển/sửa cấp theo quy ước.

Từ vào hàng đầu 09:10 tới giám đốc bắt đầu 10:01 là 51 phút, gồm 15 phút hàng sai, 6 phút sửa và 30 phút hàng đúng. Có thể theo dõi khoảng đó bằng tên/định nghĩa riêng, không đồng nhất với thời gian chờ của lượt giám đốc.

Cần chốt thời gian liên tục hay lịch làm việc, múi giờ, nhận diện lượt, lượt còn mở và dữ liệu thiếu/đảo mốc. Lượt chưa bắt đầu không có thời gian chờ hoàn tất bằng 0; có thể báo tuổi chờ tại thời điểm chốt theo cách đã xác nhận. Thời điểm phê duyệt cuối cùng không thay mốc bắt đầu.

### 7.2. Tỷ lệ sai cấp lần định tuyến đầu

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Giữ số tiền, căn cứ chứng từ, cấp thực tế lần đầu, quy tắc áp dụng và lịch sử sửa. Không lấy cấp hiện tại hoặc cấp tính lại đúng để thay dữ liệu lần đầu.

Bộ giả lập nhỏ sau dùng để luyện định nghĩa chỉ số; không phải mẫu đại diện toàn tổ chức:

| Phiếu | Số tiền, đồng | Chứng từ | Cấp thực tế lần đầu |
|---|---:|---|---|
| PH-W01 | 20.000.000 | Đủ | Trưởng bộ phận, sau đó đã sửa |
| PH-W02 | 10.000.000 | Đủ | Trưởng bộ phận |
| PH-W03 | 25.000.000 | Đủ | Giám đốc |
| PH-W04 | 19.999.999 | Đủ | Trưởng bộ phận |
| PH-W05 | 30.000.000 | Thiếu | Giám đốc |

Bốn phiếu PH-W01–PH-W04 đủ điều kiện được định tuyến lần đầu, trong đó một sai cấp: `1/4 × 100% = 25%`. PH-W05 là vi phạm điều kiện tiếp nhận vì thiếu chứng từ vẫn vào hàng; báo riêng, không thêm vào mẫu số 4 theo định nghĩa trên.

Mẫu số bằng 0 nghĩa là chưa có tập dữ liệu để đánh giá tỷ lệ, không tự ghi 0%. Giảm thời gian mà làm tăng sai cấp hoặc cho phiếu thiếu chứng từ qua không đáp ứng mục tiêu cải tiến.

## 8. Từ dấu hiệu lãng phí đến phương án có thể kiểm chứng

### 8.1. Viết cơ hội theo bằng chứng và điều kiện

| Ứng viên | Câu hỏi cần giải quyết | Phương án để đánh giá | Điều kiện phải giữ |
|---|---|---|---|
| Nhập lại bảng theo dõi | Ai dùng các cột, có thể nhận từ nguồn chính không? | Cung cấp dữ liệu/đầu ra theo dõi từ nguồn đã xác định, giảm gõ lại | Đúng mã, phiên bản và chức năng theo dõi cần có |
| Kiểm tra lại cùng nội dung | Có kiểm soát độc lập hoặc thông tin mới không? | Dùng lại kết quả có căn cứ khi điều kiện không đổi; giữ kiểm tra khi có thay đổi | Không bỏ mục tiêu bảo đảm được xác nhận |
| Chọn sai cấp | Sai ở dữ liệu, quy tắc, công cụ hay thao tác? | Chốt quy tắc dùng chung và kiểm chứng việc chọn cấp đúng | R1–R3, lịch sử cấp thực tế và ca đúng 20 triệu |
| Chờ đúng cấp | Hồ sơ có đến đúng nơi, đủ thông tin, phân công và năng lực không? | Thử cách giao việc hoặc cung cấp thông tin phù hợp sau khi biết nguyên nhân | Đúng người có quyền, không tạo việc song song ngoài ý muốn |
| Nhiều bản việc ở hai công cụ | Ai cập nhật, bản nào hiện hành và khi nào khép? | Liên kết nhận diện, đồng bộ hoặc giảm điểm duy trì theo phương án đã chọn | Không bỏ sót, không xử lý trùng, giữ bằng chứng |

Đây là các phương án cần đánh giá, chưa là kết luận phải mua công cụ hoặc tự động hóa. Một bước ít giá trị có thể được loại, gộp, đổi thứ tự khi hợp lệ hoặc làm gọn cách thực hiện; mỗi lựa chọn cần kiểm tra ảnh hưởng tới toàn luồng.

Không đổi thứ tự tiền → chứng từ → cấp duyệt để giảm thời gian theo cảm nhận. Có thể cải thiện việc hướng dẫn, chuẩn bị và truyền dữ liệu, nhưng quyết định chính thức vẫn phải giữ điều kiện đã cho.

### 8.2. Ưu tiên theo ảnh hưởng và mức chắc chắn

Xem cùng lúc tần suất, công sức, thời gian chờ, số người/đơn vị bị ảnh hưởng, rủi ro tiền/thẩm quyền và độ tin cậy bằng chứng. Cơ hội có ít phút hơn nhưng bảo vệ việc không hoàn trùng có thể quan trọng hơn một báo cáo định dạng mất nhiều thời gian.

Nếu dùng bảng chấm điểm, giải thích thang và trọng số; không để tổng điểm biến vi phạm quy tắc thành một phương án chấp nhận được. Với PH-W05, đưa phiếu thiếu chứng từ vào giám đốc không được xem là cải tiến chỉ vì nhanh tới người duyệt.

Có thể bắt đầu với thử nghiệm nhỏ, phạm vi và người quyết định rõ. Trước khi thử, chốt kết quả đúng, số đo, dữ liệu đối chiếu và cách xử lý nếu phát sinh sai lệch. Không cần đặt mục tiêu tiết kiệm chính xác khi bằng chứng chưa đủ; mục tiêu của thử có thể là xác định phần công sức thực sự giảm được.

### 8.3. Đo sau thay đổi mà không chuyển gánh nặng

So cùng phạm vi nhiệm vụ, loại hồ sơ, mức chất lượng và cách tính. Giảm việc nhập của một bộ phận nhưng buộc người gửi nhập thêm, hoặc dời hồ sơ sang hàng khác, chưa chứng minh tổng quy trình tốt hơn.

Ghi cả tác động tới người nhận: còn phải hỏi lại, sửa dữ liệu hay đối soát không? Nếu giảm 4 phút nhập lại nhưng bên sau phải mất 6 phút khôi phục thông tin, cần báo đầy đủ, không chỉ công bố phần thuận lợi.

Dùng cùng định nghĩa đường cơ sở và sau thay đổi; chú ý khác biệt về tải, cơ cấu hồ sơ, người làm và giai đoạn học cách mới. Chênh lệch quan sát là bằng chứng trong phạm vi, chưa tự chứng minh toàn bộ do phương án cải tiến.

## 9. Hai ví dụ về “lặp” cần phân tích đúng nghĩa

### 9.1. Hoàn tiền: bỏ tác động trùng, giữ nhận diện và đối soát

Tình huống được cung cấp: đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai được gửi trùng. Cần phân biệt yêu cầu nghiệp vụ, lần tiếp nhận và giao dịch tiền.

Nếu hai khoản hợp lệ đã hoàn thành và bản trùng không có tác động mới:

```text
Tổng đã hoàn = 300.000 + 200.000 = 500.000 đồng
Số còn lại sau hoàn = 900.000 − 500.000 = 400.000 đồng
```

Bản gửi lại có thể tạo thêm dấu vết tiếp nhận, nhưng không được tạo thêm khoản hoàn 200.000 đồng. Số còn lại không phải lợi nhuận; nhận yêu cầu chưa chứng minh tiền đã hoàn thành.

Không coi kiểm tra nhận diện yêu cầu trùng là bước thừa chỉ vì “đã nhận cùng dữ liệu trước đó”. Nó bảo vệ kết quả một lần. Nếu mất phản hồi, trước khi thực hiện lại cần đối chiếu mã yêu cầu, nội dung, kết quả đã ghi và giao dịch thực tế. Tạo mã mới để xử lý lại cho nhanh có thể gây tác động tiền lần hai.

Có thể giảm công sức tra cứu bằng cách cung cấp kết quả đã ghi rõ hơn, nhưng phải giữ bằng chứng chỉ một lần tiền ra cho yêu cầu thứ hai. Chỉ nhìn số dư thuần không đủ nếu có ghi tiền hai lần rồi bù ở nơi khác. Thay đổi phải loại sai lệch, không chỉ làm thao tác sửa sau sai lệch nhanh hơn.

### 9.2. API giao hàng: thông điệp trùng khác nhật ký thừa

Tình huống yêu cầu đối soát sự kiện sai thứ tự, gửi trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Ví dụ bổ sung: nhận `(VD-01, E-02)`, rồi `(VD-01, E-01)`, rồi bản cùng nội dung E-02.

Có ba lần nhận và hai cặp mã sự kiện phân biệt. Dấu vết ba lần nhận có thể cần để giải thích truyền lại; không tự xóa mọi dòng giống mã vì gọi đó là “dữ liệu thừa”. Điều cần ngăn là tác động nghiệp vụ lần hai, chẳng hạn thêm một thông báo giao hàng cho cùng sự kiện.

Không tự lấy sự kiện nhận sau làm trạng thái mới nhất. Cần căn cứ thời điểm/phiên bản/thứ tự nguồn và quy tắc vòng đời đã xác nhận; mã E-01, E-02 trong ví dụ chỉ là nhãn. Cùng cặp mã nhưng khác nội dung là xung đột, cần xử lý theo hợp đồng, không mặc nhiên là bản trùng giống hệt.

Không thấy sự kiện chưa đủ kết luận thất lạc. Muốn đối soát thiếu, cần biết nguồn nào phải cung cấp sự kiện nào và điều kiện chờ đã thỏa thuận. Cũng không ghép hai vận đơn khác nhau vì cùng khách hoặc cùng trạng thái để giảm số việc theo dõi.

Đối soát có thể là kiểm soát cần thiết trong điều kiện hiện tại. Cơ hội cải tiến có thể nằm ở chất lượng dữ liệu, hợp đồng sự kiện, công cụ tra cứu hoặc tự động hóa đối soát sau khi xác nhận quy tắc; không phải bỏ kiểm soát để báo số phút thấp hơn.

## 10. Bài tập thực hành

Làm trước khi đọc tự đối chiếu. Dùng dữ liệu giả lập của bài; không cần chạy phần mềm, giao dịch hoặc quy trình thật.

### Bài 1. Phân loại có căn cứ

Đánh giá các công việc sau, nêu nhóm phân tích ban đầu và câu hỏi cần xác nhận:

1. Kiểm tra số tiền nguyên dương trước khi chọn cấp.
2. Chép lại cùng thông tin sang bảng chưa rõ người dùng.
3. Kiểm tra lại cùng tiền/chứng từ trên cùng phiên bản, chưa rõ mục tiêu kiểm soát độc lập.
4. Kiểm tra lại bản gửi mới sau khi người gửi sửa số tiền.
5. Sửa cấp cho PH-W01 do lần đầu sai.
6. Giữ nhận diện yêu cầu hoàn để không ghi tiền lần hai khi nhận bản gửi trùng.

Vì sao nhãn “không trực tiếp tạo giá trị” chưa đủ để bỏ một bước? Vì sao “làm thủ công” chưa đồng nghĩa lãng phí?

### Bài 2. Tính và gọi đúng tên đại lượng

Dùng PH-W01:

- Tính thời gian trôi qua, tổng khoảng thao tác, tổng khoảng nằm chờ và công sức đã ghi.
- Tính tỷ lệ khoảng thao tác trên thời gian trôi qua. Có được gọi là tỷ lệ giá trị không?
- Nêu thời gian chờ lượt giám đốc, khoảng ở hàng trưởng bộ phận và khoảng từ lần vào hàng đầu đến lúc giám đốc bắt đầu.
- Có được gán 09:25 là mốc bắt đầu xử lý của hàng trưởng bộ phận không?

### Bài 3. Kiểm tra lời hứa tiết kiệm

Một đề xuất viết: “Nhập lại 4 phút, kiểm tra lặp 4 phút và sửa sai 6 phút đều bỏ được; thời gian toàn ca chắc chắn giảm 14 phút. Nếu bỏ thêm 45 phút chờ, quy trình chỉ còn 7 phút.”

Chỉ ra các giả định chưa được chứng minh, loại đại lượng bị trộn và dữ liệu cần thêm trước khi ước lượng lợi ích. Không chỉ sửa phép trừ; giải thích vấn đề của kết luận.

### Bài 4. Bảo vệ quy tắc khi giảm bước

Xác định kết quả đúng của các đầu vào độc lập:

| Ca | Số tiền, đồng | Chứng từ |
|---|---:|---|
| D1 | 0 | Thiếu |
| D2 | 19.999.999 | Thiếu |
| D3 | 19.999.999 | Đủ |
| D4 | 20.000.000 | Đủ |
| D5 | 20.000.000,5 | Đủ |

D5 có phần thập phân. Một nhóm đề xuất chọn cấp ngay khi nhận số tiền, rồi yêu cầu chứng từ trong lúc chờ duyệt để “chạy song song”. Cách này có phù hợp dữ kiện không? Một nhóm khác đề xuất làm tròn tiền trước kiểm tra, có chấp nhận được không?

### Bài 5. Tỷ lệ sai cấp và giới hạn tập mẫu

Tính tỷ lệ sai cấp lần đầu với PH-W01–PH-W05 theo mục 7. Nêu cách báo PH-W05. Nếu sau sửa mọi cấp hiện tại đều đúng, có được báo tỷ lệ sai cấp lần đầu bằng 0 không? Nếu chỉ chọn các ca có vấn đề để khảo sát, tỷ lệ đó có đại diện toàn hệ thống không?

### Bài 6. Kiểm tra trùng lặp và dữ liệu đối soát

Với đơn 900.000 đồng đã có hai khoản hợp lệ hoàn thành 300.000 và 200.000 đồng, yêu cầu thứ hai truyền lại mà không có tác động mới, tính số đã hoàn và còn lại. Vì sao không bỏ kiểm tra trùng để giảm công sức?

Với ba lần nhận sự kiện VD-01 ở mục 9, đếm hai mức thông tin và nêu điều cần giữ để tránh thông báo trùng. Có thể xóa bản nhận thứ ba mà không hỏi nhu cầu dấu vết không? Có thể kết luận E-03 mất không?

### Bài 7. Viết một cơ hội cải tiến hoàn chỉnh

Chọn nhập lại bảng phụ hoặc kiểm tra lặp ở PH-W01. Viết hồ sơ ngắn gồm dấu vết, ảnh hưởng đã quan sát, câu hỏi về mục đích, giả thuyết, phương án cần đánh giá, kiểm soát phải giữ và cách đo. Đừng gán trước toàn bộ thời gian quan sát là lợi ích chắc chắn.

## 11. Tự đối chiếu

### Bài 1

Kiểm tra tiền là kiểm soát cần giữ theo R1; có thể cải thiện cách thực hiện nhưng chưa bỏ kết quả. Chép bảng và kiểm tra lại cùng phiên bản là ứng viên cần xác nhận nhu cầu/mục đích; chưa đủ căn cứ bỏ hoàn toàn. Kiểm tra bản mới có lý do vì dữ liệu đã thay đổi, không đồng nhất với kiểm tra lặp cùng phiên bản.

Sửa sai cấp là làm lại có ảnh hưởng đã ghi; cần ngăn sai và xử lý ca hiện tại, chưa có nguyên nhân gốc. Nhận diện yêu cầu hoàn trùng bảo vệ tác động tiền một lần, không thể gọi thừa chỉ vì nhận lại cùng nội dung.

Một bước có thể cần để bảo vệ điều kiện hoặc yêu cầu đã xác nhận dù không trực tiếp tạo giá trị theo cách phân loại đang dùng. Việc thủ công có thể đang tạo kết quả người nhận cần; cần xem nhu cầu và cách làm trước khi kết luận lãng phí.

### Bài 2

Thời gian trôi qua là 66 phút; thao tác 21 phút, các khoảng nằm chờ 45 phút. Theo giả định một người cho mỗi khoảng thao tác và không chồng, công sức đã ghi là 21 phút-người.

Tỷ lệ khoảng thao tác là khoảng 31,8%, không phải tỷ lệ tạo giá trị vì thao tác còn gồm nhập lại, nghi trùng và sửa. Lượt giám đốc chờ 30 phút. Hàng trưởng bộ phận có 15 phút nằm chờ rồi rời để sửa, chưa có mốc bắt đầu. Khoảng từ vào hàng đầu tới giám đốc bắt đầu là 51 phút, gồm cả sửa/chuyển và hai hàng.

Không dùng 09:25 như lúc trưởng bộ phận bắt đầu xử lý. Báo lý do kết thúc lượt và giữ hai mốc đúng nghĩa thay vì điền để đủ dữ liệu.

### Bài 3

Chưa chứng minh cả 4 phút nhập lại có thể bỏ mà vẫn giữ nhu cầu theo dõi, hoặc 4 phút kiểm tra lại không có mục tiêu kiểm soát độc lập. Sáu phút sửa là công sức đã phát sinh, chưa chứng minh lỗi sẽ được loại ở mọi ca hay phương án thay thế không có công sức.

Giảm thao tác không bảo đảm mốc bắt đầu duyệt dịch sớm tương ứng vì còn hàng chờ và phụ thuộc. Bốn mươi lăm phút chờ cũng chưa được chứng minh có thể bỏ toàn bộ. Phép cộng/trừ số học không thay bằng chứng về quan hệ giữa công sức và thời gian trôi qua.

Cần nhu cầu đầu ra, quy tắc kiểm soát, nguyên nhân, tần suất/phạm vi dữ liệu, phương án thay thế và thử nghiệm đo cùng định nghĩa. Không suy lợi ích hằng năm hay tiền tiết kiệm từ một ca được chọn chủ đích.

### Bài 4

| Ca | Kết quả đúng |
|---|---|
| D1 | Không qua tiền nguyên dương; trả sửa, chưa chọn cấp |
| D2 | Tiền hợp lệ nhưng thiếu chứng từ; trả bổ sung, chưa chọn cấp |
| D3 | Đủ điều kiện; chọn trưởng bộ phận |
| D4 | Đủ điều kiện, đúng 20 triệu; chọn giám đốc |
| D5 | Không là số nguyên; chưa chọn cấp, không làm tròn |

Chọn cấp trước khi đủ chứng từ trái thứ tự bắt buộc của đề. “Chạy song song” không là căn cứ thay quy tắc. Làm tròn trước kiểm tra có thể biến đầu vào sai thành số có vẻ hợp lệ, nên không chấp nhận để qua R1.

Có thể cải thiện hướng dẫn, tiếp nhận và khả năng dùng dữ liệu để giảm sửa/bổ sung, nhưng phải giữ R1–R3 và chứng minh bằng các ca tương ứng.

### Bài 5

Mẫu số gồm PH-W01–PH-W04, có PH-W01 sai cấp lần đầu: tỷ lệ là 25%. PH-W05 thiếu chứng từ vào hàng là vi phạm điều kiện tiếp nhận, báo riêng, không thêm vào mẫu số đủ điều kiện.

Sửa cấp không xóa lỗi đầu tiên. Cấp hiện tại đúng chưa chứng minh lịch sử đúng. Một mẫu chủ đích có vấn đề không cho phép suy cùng tỷ lệ cho toàn hệ thống. Mẫu số bằng 0 thì chưa có tập phiếu để đánh giá, không tự báo 0%.

### Bài 6

Tổng đã hoàn là 500.000 đồng, số còn lại sau hoàn là 400.000 đồng. Kiểm tra trùng và kết quả gốc bảo vệ việc không ghi tiền lần hai; bỏ nó có thể làm số tiền ra sai dù quy trình bớt một bước. Cần bằng chứng chỉ một lần tiền ra cho yêu cầu thứ hai, không chỉ tổng cuối hoặc thông báo.

VD-01 có ba lần nhận, hai cặp mã sự kiện khác nhau. Dấu vết lần nhận có thể phục vụ đối soát và giải thích gửi lại, nên không tự xóa chỉ vì cùng mã. Ngăn thông báo trùng cần nhận diện/cùng nội dung và lịch sử tác động, không chỉ đếm số message.

Chưa có căn cứ E-03 phải tồn tại; cần nguồn kỳ vọng và điều kiện chờ/đối soát đã xác nhận. Mã và thứ tự nhận không tự quyết định trạng thái nghiệp vụ mới nhất.

### Bài 7

Một hồ sơ tốt nêu đúng ca và 4 phút quan sát, giữ phần chưa rõ về người dùng bảng hoặc mục tiêu kiểm tra độc lập. Giả thuyết và phương án không được trình bày thành nguyên nhân/kết quả đã chứng minh.

Với bảng phụ, có thể thử cung cấp đầu ra theo dõi từ nguồn đã có, bảo vệ nhận diện, nội dung và cập nhật khép việc. Đo công sức hai phía, lỗi nhập, thời gian truy cập và khả năng dùng đầu ra; chưa hứa giảm 4 phút cho mọi ca. Với kiểm tra lặp, cần xác nhận tính độc lập, thay đổi dữ liệu và bằng chứng trước khi dùng lại kết quả hoặc giảm bước.

## 12. Sản phẩm bàn giao của BA

Bộ phân tích có thể gồm phạm vi/khách hàng, bản đồ công việc, bảng thời gian-công sức, danh mục ứng viên lãng phí, đối chiếu bước trùng và hồ sơ cơ hội cải tiến. Giữ liên kết từ kết luận tới ca/bằng chứng, quy tắc phải bảo vệ và câu hỏi còn mở.

Trong hồ sơ năng lực, có thể trình bày PH-W01 để cho thấy cách tìm nhập lại, nghi trùng, làm lại và chờ mà không bỏ kiểm soát. Nêu dữ liệu là giả lập; phân biệt ảnh hưởng đã tính được với lợi ích còn cần thử. Cách phân tích đó giúp người ra quyết định đánh giá cơ hội thực tế và hiểu điều kiện để kết quả cải tiến vẫn đúng.