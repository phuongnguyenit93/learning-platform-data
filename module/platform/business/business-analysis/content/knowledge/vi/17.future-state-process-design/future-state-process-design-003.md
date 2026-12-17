# Đơn giản hóa, loại bỏ, gộp và sắp xếp lại các bước xử lý

Thiết kế To-Be không bắt đầu bằng việc tự động hóa toàn bộ As-Is. Trước hết, BA cần xem mỗi bước đang tạo ra kết quả gì, kiểm soát rủi ro nào và vì sao phải nằm ở vị trí hiện tại. Một số thao tác có thể được bỏ, một số có thể gộp, một số cần đổi thứ tự; nhưng những điều kiện nghiệp vụ quan trọng vẫn phải được bảo đảm.

Giảm số ô trên sơ đồ không tự chứng minh giảm công việc. Một subprocess có thể giấu nguyên lượng thao tác bên trong. Ngược lại, một mô hình có nhiều ô hơn có thể làm rõ điều kiện và giúp tránh phân sai. Thiết kế tốt cần được đánh giá bằng kết quả, thời gian, tải công việc và khả năng kiểm soát có thể kiểm chứng.

Bài học dùng tình huống phân luồng phiếu giả lập để luyện bốn thao tác thiết kế: đơn giản hóa, loại bỏ, gộp và sắp xếp lại. Thời lượng, công cụ và khả năng tham chiếu dữ liệu được bổ sung trong ví dụ là giả định học tập, không phải mô tả hệ thống hoặc chính sách thực tế.

## 1. Xác định chức năng của từng bước trước khi thay đổi

Một bước có thể tạo giá trị trực tiếp, bảo đảm điều kiện cần thiết, phát hiện sai lệch hoặc chỉ bù cho một hạn chế của cách làm hiện tại. Tên giống nhau chưa có nghĩa chức năng giống nhau.

Ví dụ hai bước đều ghi “kiểm tra số tiền” có thể khác mục đích:

- Một bước xác thực số nguyên dương ở đầu vào.
- Một bước xác nhận dữ liệu chưa thay đổi trước một quyết định quan trọng.
- Một bước đối chiếu để phát hiện sai do nhập lại.
- Một bước kiểm tra kỹ thuật ở giao diện, còn bước khác bảo vệ mọi đường tiếp nhận tại dịch vụ.

Không xóa một bước chỉ vì có vẻ trùng tên. Cần biết rủi ro nào còn tồn tại sau khi bỏ, kiểm soát nào còn bao phủ và điều kiện nào khiến hai bước thực sự tương đương.

Có thể lập bảng phân tích hoạt động:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Đầu vào/đầu ra | Bước dùng gì và tạo ra kết quả nào? |
| Điều kiện | Phải đúng điều gì trước khi bước được thực hiện? |
| Mục đích | Tạo kết quả nghiệp vụ, kiểm soát hay bù cho thao tác khác? |
| Trách nhiệm | Ai thực hiện và ai có thẩm quyền quyết định? Đã xác nhận chưa? |
| Dữ liệu | Có nguồn đáng tin cậy hay đang nhập lại từ một nơi khác? |
| Thời gian | Bao nhiêu phút làm việc, bao nhiêu phút chờ, bằng chứng ở đâu? |
| Phụ thuộc | Bước sau có cần kết quả này không? Có thể bỏ hoặc đổi thứ tự không? |
| Rủi ro thay đổi | Điều gì có thể sai nếu bước bị bỏ, gộp hoặc di chuyển? |

Nếu chưa biết một bước có phải hồ sơ bắt buộc hoặc kiểm soát độc lập không, đánh dấu cần xác nhận. Không tự coi là lãng phí chỉ vì người phân tích chưa hiểu mục đích.

## 2. Giữ các điều kiện bất biến của bài toán

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, điều kiện duyệt cuối cùng hoặc cách xử lý cụ thể cho tiền sai.

Các thao tác thiết kế phải giữ được thứ tự logic:

```text
Kiểm tra số tiền
  → Nếu hợp lệ: kiểm tra chứng từ
      → Nếu đủ: chọn cấp theo ngưỡng
      → Nếu thiếu: trả bổ sung trước chọn cấp
  → Nếu không hợp lệ: không đi tới chọn cấp
```

Ví dụ “chọn sẵn giám đốc cho phiếu 25 triệu rồi mới xem có thiếu chứng từ không” không phù hợp, dù có vẻ giảm thao tác phân loại về sau. Ví dụ chuyển phiếu 20 triệu sang trưởng bộ phận để giảm tải giám đốc cũng trái quy tắc.

Một To-Be có thể thay cách thực hiện nhưng không tự thay quyền hạn. Nếu cần thay quy tắc, phải có căn cứ và quyết định riêng được xác nhận; điểm số lợi ích hoặc sơ đồ đẹp không tạo ra quyền đó.

## 3. Loại bỏ: bỏ công việc không còn cần, giữ kết quả cần thiết

Loại bỏ phù hợp khi một hoạt động không còn tạo ra kết quả cần hoặc chỉ tồn tại do một nguyên nhân đã được giải quyết.

Ví dụ có thể xem xét bỏ nhập lại mã phiếu và số tiền nếu nguồn dữ liệu ban đầu đã có, có thể tham chiếu đúng và phần nhập lại không phải một hồ sơ độc lập cần duy trì. Khi loại việc nhập lại, bước so sánh chỉ để bắt lỗi nhập lại cũng có thể không còn cần, nếu không mang mục đích khác.

Cần kiểm tra:

- Bước có tạo một bằng chứng bắt buộc hoặc quyết định riêng không?
- Ai dùng đầu ra của nó và họ sẽ lấy dữ liệu ở đâu sau thay đổi?
- Có rủi ro nào trước đây chỉ bước này phát hiện được không?
- Dữ liệu có còn truy được về nguồn và phiên bản được sử dụng không?
- Có đang xóa công việc ở hệ thống này nhưng chuyển sang người gửi hoặc bộ phận khác không?

Không bỏ kiểm tra số nguyên dương vì “giao diện đã kiểm tra”, nếu còn đường nhập khác chưa được bảo vệ. Không bỏ chứng từ vì “hầu hết phiếu đều đủ”. Tần suất ít không làm điều kiện trở nên không cần thiết.

Nếu chưa đủ bằng chứng, đề xuất thử nghiệm hoặc khảo sát thêm thay vì đánh dấu bước đã được loại trong thiết kế chốt.

## 4. Gộp: giảm bàn giao hoặc thao tác, không làm mất trách nhiệm

Gộp có thể có hai ý nghĩa khác nhau:

- **Gộp cách trình bày:** đóng các hoạt động vào subprocess để hình tổng quan dễ đọc. Công việc bên trong chưa chắc giảm.
- **Gộp cách thực hiện:** dùng chung dữ liệu, một lần thao tác hoặc một điểm bàn giao để thực hiện các việc liên quan hiệu quả hơn.

Ví dụ “Xác định cấp” và “Phân công theo cấp” có thể nằm trong một subprocess “Xác định và phân công người duyệt”. Bên trong vẫn phải dùng kết quả tiền/chứng từ và áp dụng đúng ngưỡng. Nếu tổng thời gian hai bước không đổi, việc gộp hình không được ghi thành tiết kiệm thời gian.

Một giao diện chung cũng có thể giúp người thực hiện không phải chuyển màn hình, nhưng không tự làm hai trách nhiệm nghiệp vụ trở thành một. Nếu có yêu cầu xác nhận độc lập, không gộp người hoặc quyền chỉ vì muốn ít lane hơn. Cần xác nhận trách nhiệm thực tế thay vì suy ra từ bố cục.

Gộp cần làm rõ:

| Nội dung | Câu hỏi |
|---|---|
| Đầu vào | Các công việc có dùng cùng nguồn dữ liệu đã xác nhận không? |
| Thứ tự bên trong | Điều kiện nào vẫn phải xảy ra trước? |
| Trách nhiệm | Có vô tình chuyển quyền quyết định không? |
| Kết quả | Sau gộp còn phân biệt được từng kết quả cần kiểm chứng không? |
| Nhật ký | Có còn đủ mốc để biết điều gì đã được kiểm tra và phân công ra sao không? |

Không gộp mọi thứ thành một task “Xử lý phiếu” nếu mục đích đặc tả và nghiệm thu cần nhìn rõ kiểm tra tiền, chứng từ và ngưỡng. Có thể có hình tổng quan gọn và hình chi tiết liên kết cùng phiên bản.

## 5. Sắp xếp lại: đổi vị trí theo phụ thuộc và điều kiện

Một bước nên được đưa sớm hơn khi kết quả của nó cần để tránh thực hiện công việc không cần thiết ở phía sau, với điều kiện không vi phạm phụ thuộc.

Trong bài toán, kiểm tra tiền phải trước. Sau khi tiền hợp lệ, kiểm tra chứng từ trước các thao tác chỉ phục vụ nhánh đủ điều kiện có thể tránh làm những thao tác ấy cho phiếu phải trả bổ sung.

Ví dụ nếu hiện tại người xử lý nhập lại dữ liệu vào một bảng phân luồng trước khi kiểm tra chứng từ, có thể đưa kiểm tra chứng từ lên trước phần nhập lại trong một phương án chuyển tiếp. Phiếu thiếu được trả sớm; chưa cần tạo các bản sao chỉ phục vụ phân công.

Nhưng không chuyển chọn cấp lên trước chứng từ. Cũng không thực hiện kiểm tra tiền và chứng từ song song trong ví dụ này rồi gọi là nhanh hơn, vì quy tắc đã yêu cầu kiểm tra tiền trước và chỉ đi tiếp khi hợp lệ.

Trước khi đổi vị trí, hãy ghi quan hệ:

> Bước B cần kết quả nào của A? Nếu B làm trước, dữ liệu, quyền hoặc điều kiện nào chưa được bảo đảm?

Chỉ xem xét song song hóa những công việc thật sự độc lập trong miền điều kiện đã được xác nhận. Không mặc định mọi phần có thể chạy đồng thời hoặc phải thêm parallel gateway để sơ đồ trông hiện đại.

Sắp xếp lại bước xử lý cũng khác sắp xếp log cho đẹp. Nếu nhật ký nhận sai thứ tự, cần xác định thứ tự nghiệp vụ bằng bằng chứng nguồn; không đổi timestamp để ép hiện trạng khớp To-Be.

## 6. Đơn giản hóa: giảm độ khó thực hiện mà giữ ý nghĩa

Đơn giản hóa có thể là làm rõ tên trường, đơn vị, thông tin cần dùng và kết quả mong đợi; giảm cách nhập khác nhau; hoặc cung cấp dữ liệu tại đúng điểm làm việc. Không nhất thiết phải bỏ một quy tắc.

Ví dụ phù hợp để thảo luận:

- Hiển thị rõ đơn vị đồng để giảm cách hiểu khác nhau về số tiền.
- Dùng cùng thuật ngữ cho trưởng bộ phận và giám đốc trên các phần liên quan.
- Cho người xử lý xem dữ liệu nguồn thay vì tự tìm lại ở nhiều nơi, nếu hệ thống hỗ trợ.
- Tách trạng thái đủ, thiếu và chưa xác minh được chứng từ để tránh mặc định nhầm.
- Đưa ngưỡng vào bảng quy tắc hoặc DMN có phiên bản khi phù hợp, rồi liên kết với bước quyết định trong BPMN.

Các đề xuất này cần xác nhận cách nhập, khả năng hệ thống và trách nhiệm cập nhật. Bài tập chưa cung cấp danh mục chứng từ hoặc cách đọc chuỗi “20 triệu”, nên không tự quyết định các quy tắc đó.

Đơn giản hóa cũng phải xét trường hợp không thuận lợi. Một thiết kế chỉ dễ khi dữ liệu đầy đủ nhưng không cho biết làm gì lúc chưa xác minh được có thể làm mất kiểm soát.

## 7. Ví dụ As-Is giả lập có công việc nhập lại

### 7.1. Giả định để có thể đánh giá

Toàn bộ As-Is sau là ví dụ học tập, không phải kết quả khảo sát một tổ chức. Các giả định được cung cấp cho bài này:

- Một lượt gửi là đơn vị xử lý. Lượt bổ sung có liên kết cùng phiếu nhưng được phân biệt khi đo tải.
- Nguồn tiếp nhận có dữ liệu có thể tham chiếu; To-Be dự kiến dùng khả năng đó thay cho nhập lại.
- Hai bản nhập lại chỉ phục vụ theo dõi và phân luồng, không phải hồ sơ bắt buộc độc lập.
- Bước so sánh bản nhập chỉ nhằm phát hiện sai do nhập lại; không phải phê duyệt, xác minh chứng từ hoặc một kiểm soát độc lập khác.
- Khi áp dụng thực tế, các giả định này phải được xác nhận bằng dữ liệu và trách nhiệm tương ứng.

Thời lượng dưới đây là phút thao tác tham chiếu giả lập, chưa có thời gian chờ giữa bước. Không phải cam kết thực tế sau triển khai.

### 7.2. Các bước của bản hiện trạng minh họa

| Mã | Hoạt động | Phút thao tác | Điều kiện/đường đi |
|---|---|---:|---|
| A1 | Ghi nhận lượt gửi | 2 | Sang A2 |
| A2 | Kiểm tra số tiền | 1 | Không hợp lệ: dừng trước đi tiếp, cách xử lý cụ thể còn cần xác nhận; hợp lệ: A3 |
| A3 | Nhập lại mã phiếu và số tiền vào bảng theo dõi | 3 | Sang A4 |
| A4 | Nhập lại cùng dữ liệu vào danh sách phân luồng | 2 | Sang A5 |
| A5 | Kiểm tra chứng từ | 4 | Thiếu: A9; đủ: A6 |
| A6 | So sánh hai bản nhập lại với nguồn | 2 | Trong giả định bài tập, chỉ kiểm soát sai do nhập lại |
| A7 | Xác định cấp theo ngưỡng | 1 | Chỉ sau tiền hợp lệ và đủ chứng từ |
| A8 | Phân công theo cấp | 1 | Kết thúc đoạn phân luồng |
| A9 | Trả yêu cầu bổ sung | 1 | Chưa chọn cấp; kết thúc lượt theo phạm vi minh họa |

Đường đủ điều kiện dùng A1–A8, tổng 2+1+3+2+4+2+1+1 = 16 phút. Đường tiền hợp lệ nhưng thiếu chứng từ dùng A1–A5 rồi A9, tổng 2+1+3+2+4+1 = 13 phút.

Việc A3/A4 nằm trước kiểm tra chứng từ tạo công việc nhập lại ngay cả cho lượt sau đó phải trả bổ sung. Tuy nhiên, bản này vẫn chưa chọn cấp cho lượt thiếu; không được mô tả nó là vi phạm thứ tự chọn cấp chỉ vì có thao tác chuẩn bị sớm.

## 8. Đề xuất To-Be và truy vết bốn thao tác

### 8.1. Luồng dự thảo

```text
Ghi nhận lượt gửi từ nguồn có thể tham chiếu
  → Kiểm tra số tiền là số nguyên dương
      Không hợp lệ: không đi tới chọn cấp; hành vi cụ thể cần xác nhận
      Hợp lệ: Kiểm tra chứng từ
          Thiếu: Trả bổ sung, chưa chọn cấp
          Đủ: Xác định và phân công theo cấp
              Dưới 20 triệu: trưởng bộ phận
              Từ 20 triệu: giám đốc
```

Đây là mô tả logic để chuẩn bị mô hình BPMN. Subprocess “Xác định và phân công theo cấp” có thể chứa quyết định ngưỡng và hoạt động phân công. Không coi các dòng văn bản là sơ đồ thực thi đã hoàn chỉnh.

### 8.2. Bảng thay đổi

| Thay đổi | Loại thao tác | Lý do/căn cứ trong giả định | Điều phải giữ hoặc kiểm chứng |
|---|---|---|---|
| Bỏ A3/A4, tham chiếu dữ liệu nguồn | Loại bỏ nhập lại; đơn giản hóa sử dụng dữ liệu | Bản sao không có mục đích độc lập, nguồn có thể dùng được | Đúng phiếu/lượt, quyền truy cập và phiên bản dữ liệu |
| Bỏ A6 nếu không còn nhập lại | Loại bỏ kiểm soát bù không còn nguyên nhân | A6 chỉ bắt lỗi do A3/A4 trong giả định | Xác nhận không mang kiểm soát độc lập khác |
| Đưa kiểm tra chứng từ ngay sau kiểm tra tiền | Sắp xếp lại trong phương án chuyển tiếp, rồi giữ trong To-Be | Tránh làm chuẩn bị phân luồng cho lượt thiếu | Không đổi thứ tự tiền trước, chứng từ trước chọn cấp |
| Gộp A7/A8 thành subprocess | Gộp trình bày và điểm thao tác nếu khả thi | Cùng mục tiêu xác định và giao đúng cấp | Bên trong vẫn có điều kiện, kết quả và dấu vết cần thiết |
| Làm rõ đơn vị, trạng thái, nguồn tham chiếu | Đơn giản hóa | Giảm tìm kiếm và cách hiểu khác nhau | Không tự thay kiểu dữ liệu hoặc danh mục chứng từ |

Gộp A7/A8 trong phép tính vẫn dùng tổng hai phút. Chưa có bằng chứng giảm thời gian hai bước đó nên không tính thêm tiết kiệm. Đơn giản hóa nhãn và dữ liệu cũng chưa được gán một số phút mới trong ví dụ.

Nếu A6 thực tế còn xác nhận độc lập về một rủi ro khác, không áp dụng quyết định bỏ như bài giả lập. Cần giữ hoặc thay bằng kiểm soát tương đương có căn cứ.

### 8.3. Thời gian thao tác theo kịch bản

| Đường đi | As-Is giả lập | To-Be dự kiến theo cùng thời lượng giữ lại | Chênh lệch |
|---|---:|---:|---:|
| Tiền hợp lệ, đủ chứng từ | 16 phút | 2+1+4+1+1 = 9 phút | Giảm 7 phút |
| Tiền hợp lệ, thiếu chứng từ | 13 phút | 2+1+4+1 = 8 phút | Giảm 5 phút |

Đối với đường đủ, 7/16 = 43,75% thời gian thao tác tham chiếu được loại theo giả định. Đối với đường thiếu, bỏ nhập lại trước kiểm tra chứng từ giảm 5 phút. Không cộng “sắp xếp lại tiết kiệm 5” với “loại bỏ A3/A4 tiết kiệm 5” trên cùng một lượt; đó là hai cách tránh cùng phần công việc.

Các số này chưa gồm chờ, công sức thiết kế/triển khai, chi phí vận hành hoặc tác động tới nguồn lực khác. Chưa thể nói lead time toàn quy trình giảm cùng tỷ lệ hoặc đầu ra tăng tương ứng.

## 9. Tính tác động theo cơ cấu lượt, không chỉ một đường đẹp

Giả sử một mẫu dùng để ước lượng tải có 16 lượt tiền hợp lệ: 12 lượt đủ chứng từ và 4 lượt thiếu. Những lượt tiền không hợp lệ không nằm trong mẫu tính này; điều đó không có nghĩa thiết kế được bỏ kiểm tra tiền.

Theo thời lượng tham chiếu:

- As-Is: 12×16 + 4×13 = 244 phút thao tác.
- To-Be: 12×9 + 4×8 = 140 phút thao tác dự kiến.
- Chênh lệch: 104 phút, tương ứng khoảng 42,62% của 244 phút.

Đây là kịch bản khối lượng công việc với giả định cơ cấu và thời lượng giữ nguyên, không phải kết quả đã đo sau thay đổi. Nếu lượt bổ sung tạo tải mới, phải tính nhất quán trong mẫu hoặc kỳ tiếp theo, không cộng hai lần hoặc bỏ sót.

104 phút được giải phóng ở các hoạt động nhập lại/đối chiếu trong phạm vi này không tự thành 104 phút năng lực của giám đốc. Nếu đúng cấp duyệt là điểm giới hạn, tăng tốc khâu trước còn có thể đưa việc tới hàng đợi sớm hơn. Cần theo dõi cả quá trình.

## 10. Kiểm tra thiết kế bằng trường hợp biên và ngoại lệ

| Trường hợp | Kết quả tối thiểu To-Be phải giữ |
|---|---|
| Số tiền 0 hoặc âm | Không đi tiếp như phiếu tiền hợp lệ; không chọn cấp |
| Số tiền dương nhưng không nguyên | Không chọn cấp |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả bổ sung trước chọn cấp |
| Tiền hợp lệ, chưa xác minh được chứng từ | Không tự coi là đủ; cách xử lý cần được xác nhận |
| Bản bổ sung thay đổi số tiền | Kiểm tra tiền trước rồi chứng từ theo lượt mới/điểm nhận đã chọn |

Nếu To-Be kết thúc lượt ngay khi trả bổ sung, lần gửi lại bắt đầu một lượt có liên kết. Nếu giữ instance để chờ, không đặt end rồi nối tiếp ra hoạt động nhận. Phải chọn phạm vi nhất quán và giữ định danh để đo.

Một kết quả tra cứu lỗi không đồng nghĩa thiếu chứng từ và cũng không đồng nghĩa đủ. Không dùng giá trị mặc định để vượt qua điều kiện trong lúc làm quy trình gọn hơn.

Ví dụ độc lập về loại bỏ gửi trùng: đơn hàng 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng, yêu cầu thứ hai được gửi lại. Nếu hai yêu cầu duy nhất đã hoàn thành thành công, tổng hoàn là 500.000 đồng và còn 400.000 đồng theo giả định không có giao dịch khác. Giảm xử lý trùng phải loại tác động lặp của cùng yêu cầu, không xóa yêu cầu hoàn 200.000 đồng hợp lệ chỉ vì nó là lần hoàn thứ hai. Hai yêu cầu riêng và hai lần nhận cùng yêu cầu là hai khái niệm khác nhau.

## 11. Theo dõi chờ và sai cấp cùng với phút thao tác

Định nghĩa dùng trong bài:

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

Không dùng tên tác vụ “Phân công đúng cấp” trên hình To-Be để kết luận tỷ lệ thực tế bằng 0. Cần cấp thực tế, số tiền và chứng từ tại lúc quyết định. Lịch sử sai rồi sửa phải được giữ khi đo lần đầu.

Giả sử dữ liệu vận hành nền giả lập cho 16 lượt tiền hợp lệ nói trên cho biết:

- 4 lượt thiếu đều trả trước chọn cấp.
- 12 lượt đủ chứng từ có phân công đầu tiên; 2 lượt sai cấp.
- Trong 12 lượt đó, 9 lượt đã bắt đầu xử lý ở người nhận lần đầu, tổng thời gian chờ là 180 phút.
- 3 lượt còn chưa bắt đầu tại mốc chốt 10:30, tuổi chờ mở là 15, 30 và 50 phút.

Tỷ lệ sai cấp là 2/12, xấp xỉ 16,67%. Trung bình chờ đã hoàn tất là 180/9 = 20 phút. Ba tuổi chờ mở phải báo riêng, không điền bằng 0 và không nhập vào trung bình như đã bắt đầu.

Các số đo vận hành nền này khác thời lượng thao tác tham chiếu dùng để tính 244 và 140 phút. Không lấy 104 phút dự kiến giảm thao tác trừ thẳng vào 180 phút chờ. Chúng thuộc các loại thời gian và ranh giới khác nhau.

Nếu có phân công sai rồi chuyển lại, dấu thời gian người nhận lần đầu bắt đầu không cho biết lúc đúng cấp bắt đầu. Muốn đo chỉ số đó cần dữ liệu bổ sung. Chưa có SLA để tự kết luận tuổi chờ 50 phút là vi phạm thời hạn.

## 12. Bài thực hành

### Đề bài

Sử dụng As-Is, giả định và dữ liệu trong bài. Không thay quy tắc tiền, chứng từ và cấp duyệt. Thực hiện:

1. Phân loại mục đích A2, A3/A4, A5, A6 và A7/A8. Vì sao chưa được bỏ A6 nếu không biết mục đích kiểm soát thực tế?
2. Chọn bước có thể loại, gộp, sắp xếp lại hoặc đơn giản hóa; ghi căn cứ và rủi ro cho từng thay đổi.
3. Giải thích vì sao đưa kiểm tra chứng từ trước A3/A4 là phương án chuyển tiếp hợp lý nhưng đưa chọn cấp trước chứng từ thì không.
4. Tính thời gian tham chiếu hai đường trước/sau và tổng mẫu 12 lượt đủ, 4 lượt thiếu.
5. Một người tính thêm 5 phút tiết kiệm do sắp xếp lại trên từng lượt thiếu sau khi đã bỏ A3/A4. Chỉ ra lỗi tính.
6. Một người gộp A7/A8 thành một ô rồi tuyên bố tiết kiệm 50% thời gian hai bước. Có đủ bằng chứng không?
7. Vẽ hoặc mô tả To-Be và lần theo ca 0 đồng, 19.999.999 đồng đủ, 20 triệu đủ, 25 triệu thiếu.
8. Tính sai cấp và chờ nền, báo ba trường hợp còn mở. Nêu chỉ số cần giữ khi thử nghiệm To-Be.
9. Chọn ít nhất ba giả định cần xác nhận trước khi triển khai ngoài môi trường học tập.

### Gợi ý tự đối chiếu

**Mục đích hoạt động.** A2 là kiểm tra điều kiện tiền bắt buộc; A5 xác định điều kiện chứng từ; A7/A8 thực hiện phân luồng sau khi đủ điều kiện. A3/A4 là nhập lại và A6 là kiểm soát bù cho nhập lại chỉ theo giả định riêng của bài. Trong thực tế, nếu A6 còn là xác nhận độc lập khác, không được tự bỏ.

**Bốn thao tác.** Có thể bỏ A3/A4 khi tham chiếu nguồn đáp ứng yêu cầu; bỏ A6 khi nguyên nhân tạo sai do nhập lại đã mất và không còn mục đích khác. Có thể đưa A5 lên trước thao tác chuẩn bị không cần cho lượt thiếu. Có thể gộp A7/A8 để trình bày/giảm bàn giao nếu khả thi, nhưng vẫn giữ quyết định đúng ngưỡng. Đơn giản hóa nhãn, đơn vị và dữ liệu cần dùng mà không tự tạo quy tắc nhập mới.

**Thứ tự.** Kiểm tra chứng từ sau kiểm tra tiền nhưng trước thao tác chỉ dùng cho phân luồng giúp dừng sớm công việc không cần cho lượt thiếu. Chọn cấp trước chứng từ lại trái điều kiện được cung cấp. Song song hóa tiền/chứng từ cũng không giữ yêu cầu kiểm tra tiền trước trong bài này.

**Phép tính.** Đường đủ từ 16 xuống 9 phút; đường thiếu từ 13 xuống 8 phút. Mẫu 16 lượt: từ 244 xuống 140 phút, chênh 104 phút dự kiến theo giả định. Không cộng thêm 5 phút tránh nhập lại lần nữa trên các lượt thiếu; cùng công việc đã được loại. Một ô gộp không chứng minh công việc bên trong ít hơn; chưa có cơ sở giảm 50% A7/A8.

**Ca kiểm tra.** 0 đồng không đi tới chọn cấp; 19.999.999 đồng đủ tới trưởng bộ phận; đúng 20 triệu đủ tới giám đốc; 25 triệu thiếu được trả bổ sung trước chọn cấp. Hành vi cụ thể cho tiền sai và trạng thái chưa xác minh phải được xác nhận, không tự coi như đã đủ.

**Chỉ số nền.** Sai cấp 2/12 ≈ 16,67%; chờ trung bình của 9 lần đã bắt đầu là 20 phút. Ba lượt mở có tuổi chờ 15, 30, 50 phút tại 10:30, báo riêng. Khi thử nghiệm, giữ định nghĩa lượt/lần phân công, dữ liệu tiền/chứng từ/cấp thực tế, phút thao tác, chờ, tuổi chờ mở và tải làm lại. Không chỉ đếm số bước giảm.

**Giả định cần xác nhận.** Có thể chọn khả năng tham chiếu nguồn, mục đích thật của bản sao/A6, trách nhiệm và quyền truy cập, lịch sử dữ liệu cần giữ, cách quản lý lượt bổ sung hoặc thời lượng thực tế. Danh mục chứng từ, cơ chế ngoại lệ và quyền duyệt thay vẫn chưa được cung cấp; không tự tạo trong To-Be.

## 13. Ghi thiết kế để có thể đặc tả và nghiệm thu

Một hồ sơ thay đổi nên nối được:

> Vấn đề As-Is → bước bị thay đổi → lý do/giả định → điều kiện nghiệp vụ phải giữ → mô hình To-Be → ca kiểm chứng → chỉ số sau thay đổi.

Ví dụ A3/A4 được loại vì nhập lại không có mục đích độc lập trong tình huống giả lập. Điều cần kiểm chứng là dữ liệu nguồn được tham chiếu đúng, không mất lịch sử cần thiết và không tạo tác động trùng. Lợi ích kỳ vọng là giảm thao tác; tác động tới chờ và đầu ra phải được đo riêng.

Có thể triển khai thử trên phạm vi phù hợp, ghi mọi trường hợp không áp dụng được và xác nhận cùng người thực hiện. So sánh trước/sau cần nêu cơ cấu hồ sơ, lượng việc, nguồn lực và chất lượng dữ liệu; không lấy một nhóm dễ xử lý làm đại diện cho toàn quy trình.

Đơn giản hóa, loại bỏ, gộp và sắp xếp lại có ích khi làm công việc dễ thực hiện hơn mà vẫn đạt đúng kết quả và giữ kiểm soát cần thiết. BA cần chứng minh phần việc nào thực sự mất đi, phần nào chỉ đổi cách trình bày và điều kiện nào vẫn được bảo đảm ở từng đường đi.