# Đối chiếu chuyển khoản với sao kê và khoản chưa định danh

> **Trọng tâm bài học:** Phân biệt quan sát nguồn, xác nhận liên hệ và quyết định được duyệt khi phân loại thẻ trên bảng học tập nội bộ. **Nguyên tắc cốt lõi:** Chỉ dùng liên hệ do giảng viên công bố, dừng khi thiếu căn cứ hoặc khác phiên bản, đồng thời giữ ngoại lệ và lịch sử thay vì ép mọi thẻ thành kết quả được chấp nhận.

> **Phạm vi học tập:** Tiêu đề giữ theo tên bài trong chương Đối soát thu ngân. Toàn bộ nội dung dưới đây là bài tập phân tích quy trình nội bộ trên **thẻ quan sát do giảng viên tạo** và **điểm học tập không thể quy đổi**. Không sử dụng giao dịch, sao kê của tổ chức tài chính, danh tính bên chi trả hay dữ liệu thanh toán thật. Bài không hướng dẫn đối chiếu tài chính, hạch toán, xử lý tiền, nghĩa vụ pháp lý, chẩn đoán hoặc điều trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả các đối tượng và nguồn gốc của một quyết định liên hệ.
2. Phân biệt một quan sát chưa định danh với một quan sát có liên hệ nhưng đang bị chặn.
3. Xác định điểm dừng khi dữ kiện thiếu, đối tượng bị hủy hoặc phiên bản đã đổi.
4. Viết yêu cầu quyền truy cập và lịch sử thay đổi đủ để giải thích một quyết định trong lớp.
5. Kiểm tra số lượng thẻ và điểm học tập mà không biến chúng thành kết luận tài chính.

## 1. Vấn đề cần phân tích trong mô hình lớp học

Trong mô hình vận hành cơ sở y tế giả lập, một màn hình tổng hợp có thể đồng thời chứa:

- Phiếu bài tập gắn với một lượt khám mô phỏng.
- Quan sát do giảng viên cung cấp về phiếu đó.
- Ghi nhận chưa đủ thông tin để gắn với phiếu nào.
- Quan sát đã bị rút lại nhưng vẫn cần nhìn thấy lịch sử.
- Một liên hệ đang chờ người có quyền xem xét.

Nếu giao diện chỉ hiển thị một nhãn “đã khớp”, người học không biết liên hệ đó được ai xác nhận, dựa trên phiên bản nào, còn hiệu lực hay không và có đang bị tranh chấp không. Một nhãn quá sớm cũng dễ bị hiểu nhầm là đã xác nhận trạng thái của dịch vụ hoặc phần trách nhiệm của một bên.

Bài này dùng tình huống trên để tập phân biệt **quan sát**, **đề xuất liên hệ**, **quyết định chấp nhận** và **trạng thái nghiệp vụ liên quan**. Kết quả của bài tập chỉ thay đổi bảng học tập. Không có tác động đến bất kỳ hồ sơ, dịch vụ hoặc số dư thực tế nào.

## 2. Giữ riêng các đối tượng của vận hành y tế

Một quan sát trên bảng bài tập không được dùng làm khóa thay thế cho toàn bộ hành trình của người bệnh. Các mã dưới đây chỉ là mã giả, không chứa thông tin cá nhân.

| Đối tượng mô phỏng | Vai trò trong bài | Không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh, ví dụ HS-Q | Đại diện một hồ sơ giả lập | Hồ sơ đã có lịch hẹn hoặc đã được phép xem mọi dữ liệu |
| Lịch hẹn, ví dụ LH-Q | Đại diện một chỗ hẹn giả lập | Một lượt khám đã diễn ra |
| Lượt khám, ví dụ LK-Q | Ngữ cảnh vận hành của một lần tiếp nhận giả lập | Mọi chỉ định trong lượt đều còn hiệu lực |
| Chỉ định dịch vụ, ví dụ CD-Q | Đối tượng công việc dịch vụ giả lập | Dịch vụ đã được thực hiện hoặc kết quả đã được công bố |
| Kết quả, ví dụ KQ-Q phiên bản 1 | Sản phẩm thông tin mô phỏng có phiên bản | Phiên bản đó luôn là bản hiện hành |
| Phiếu học tập, ví dụ P-Q | Đối tượng đích trên bảng lớp, có điểm và phiên bản | Một yêu cầu thu, hoàn hoặc xác nhận tài chính |
| Quan sát, ví dụ O-Q | Thẻ thông tin do giảng viên phát hành | Bằng chứng của giao dịch hoặc bên chi trả thật |

Một phiếu học tập có thể tham chiếu một lượt khám và một chỉ định để đặt tình huống. Liên hệ giữa phiếu và quan sát là một đối tượng riêng. Thay đổi quan sát không tự động đổi lịch hẹn, lượt khám, chỉ định hoặc kết quả.

### 2.1. Ba sự khác nhau cần giữ trên giao diện

**Có mặt trên bảng** chỉ cho biết một thẻ đã được đưa vào bài tập.

**Được giảng viên xác nhận liên hệ** cho biết một cặp mã trong bài tập đã được chứng thực theo phiên bản xác định.

**Được người duyệt chấp nhận vào kết quả lớp** cho biết quyết định nội bộ đã qua điều kiện của bài.

Ba trạng thái này cần các nhãn riêng. Không dùng biểu tượng “hoàn tất” chung cho tất cả, vì người xem dễ hiểu thành dịch vụ đã xong hoặc trách nhiệm đã được xác nhận.

### 2.2. “Chưa định danh” trong bài nghĩa là gì?

Một quan sát được đưa vào hàng chờ chưa định danh khi chưa có xác nhận của giảng viên về phiếu đích. Đây là trạng thái **thiếu liên hệ đã xác nhận**, không phải lỗi của một người hoặc một tổ chức.

Cần tách khỏi các trường hợp:

- Đã biết phiếu đích nhưng phiếu đang bị dừng.
- Có hai phiên bản quan sát, trong đó một bản đã bị rút.
- Có hai đề xuất trái nhau đang chờ người duyệt.
- Đã được chấp nhận nhưng sau đó xuất hiện thông tin làm quyết định phải xem lại.

Các trường hợp này cần hàng chờ khác nhau. Gộp tất cả vào “chưa định danh” làm mất lý do và người chịu trách nhiệm xử lý bước tiếp theo.

## 3. Dữ liệu tối thiểu của bảng học tập

Chỉ lưu dữ kiện cần thiết cho bài tập. Không thêm tên người bệnh, số tài khoản, thông tin tổ chức tài chính, thông tin phương tiện thanh toán hoặc tài liệu thanh toán thật.

### 3.1. Thẻ quan sát

| Trường | Ý nghĩa trong lớp | Quy tắc |
|---|---|---|
| Mã quan sát | Mã bất biến do giảng viên cấp | Không sửa để khiến quan sát giống một phiếu khác |
| Mã bộ bài và phiên bản | Nguồn gốc của quan sát | Giữ nguyên khi hiển thị lịch sử |
| Điểm học tập | Đại lượng giả lập, không có giá trị quy đổi | Chỉ dùng để kiểm tra bảng lớp |
| Trạng thái nguồn | Còn hiệu lực hoặc đã rút | Bản đã rút không được tính như bản đang hoạt động |
| Xác nhận của giảng viên | Mã xác nhận và cặp liên hệ, nếu có | Thiếu xác nhận thì giữ ở hàng chờ |
| Mã bản thay thế | Liên kết lịch sử do giảng viên công bố | Không xóa bản cũ để che sự thay đổi |

Quan sát là dữ liệu nguồn của bài tập, không phải vùng để người học tự sửa. Nếu thấy sai, người học tạo yêu cầu xem xét. Giảng viên quyết định có phát hành bản mới hay không.

### 3.2. Đề xuất liên hệ và quyết định

Một đề xuất chỉ cần lưu:

- Mã quan sát và phiên bản đã xem.
- Mã phiếu học tập và phiên bản đã xem.
- Mã xác nhận liên quan do giảng viên cung cấp.
- Người lập đề xuất, trạng thái, lý do và người đang phụ trách.
- Mã quyết định, người duyệt và thứ tự sự kiện trong lịch sử.

Không sao chép toàn bộ hồ sơ mô phỏng sang đề xuất. Màn hình tổng hợp chỉ cần cho biết có tham chiếu hợp lệ và người dùng có được phép mở phần chi tiết hay không.

Quyết định chấp nhận phải tham chiếu đúng cặp phiên bản đã được xem xét. Nếu phiên bản thay đổi trước lúc duyệt, đề xuất quay về trạng thái cần xem lại. Không âm thầm thay phiên bản đích trong một quyết định cũ.

### 3.3. Hai bất biến của bài tập

1. Một quan sát còn hiệu lực chỉ thuộc một nhóm kết quả hiện hành: được chấp nhận, chưa định danh, đang bị chặn hoặc đang tranh chấp.
2. Lịch sử phải cho biết bản nào đã rút và quyết định nào đã bị thay thế; các bản này không tham gia tổng điểm hiện hành.

Nhãn **cần xem lại** mô tả bước xử lý, không tạo nhóm tổng thứ năm. Trong tình huống đổi phiên bản mà chưa có xác nhận mới, quan sát còn hiệu lực được đưa vào nhóm bị chặn với lý do cần xem lại; chỉ vào nhóm tranh chấp khi bộ bài nêu rõ có các đề xuất đối lập. Không giữ cùng một thẻ ở cả nhóm được chấp nhận và nhóm bị chặn.

Các bất biến trên là quy ước của bộ bài này. Chúng không mô tả quy tắc tài chính hay quy tắc xử lý giao dịch bên ngoài.

## 4. Luồng xem xét có điểm dừng rõ ràng

```mermaid
flowchart TD
    A["Nhận bộ quan sát của giảng viên"] --> B{"Quan sát còn hiệu lực?"}
    B -- Không --> C["Giữ ở lịch sử, không đưa vào tập hiện hành"]
    B -- Có --> D{"Có xác nhận về phiếu đích?"}
    D -- Chưa --> E["Hàng chờ chưa định danh"]
    D -- Có --> F{"Phiếu và phiên bản còn phù hợp?"}
    F -- Chưa rõ hoặc đã dừng --> G["Hàng chờ bị chặn, ghi lý do"]
    F -- Có --> H["Lập đề xuất, chưa đổi trạng thái đối tượng liên quan"]
    H --> I["Người duyệt xem lại dữ kiện và quyền"]
    I --> J{"Chấp nhận?"}
    J -- Có --> K["Ghi quyết định vào bảng học tập"]
    J -- Không hoặc cần bổ sung --> L["Giữ lịch sử và trả về hàng chờ phù hợp"]
```

### Bước 1. Xác định tập dữ liệu đang xem

Người học chọn đúng bộ bài và phiên bản do giảng viên phát hành. Màn hình phải hiện rõ mã bộ bài, số quan sát hiện hành, số quan sát đã rút và số phiếu đang dừng.

Bộ lọc chỉ thay đổi cách xem. Nó không được làm biến mất một ngoại lệ khỏi thống kê chung mà không có nhãn cảnh báo.

### Bước 2. Kiểm tra nguồn và hiệu lực

Một thẻ thiếu mã nguồn hoặc không xác định được phiên bản cần dừng để giảng viên kiểm tra. Không dùng trí nhớ hoặc dữ kiện ở bộ bài khác để bù vào.

Quan sát đã bị rút vẫn mở được trong lịch sử. Nhãn rút phải xuất hiện trên cả màn hình danh sách lẫn chi tiết.

### Bước 3. Đọc xác nhận có sẵn

Người học chỉ sử dụng cặp liên hệ đã được giảng viên chứng thực trong bộ bài. Không suy ra liên hệ bằng tên, giá trị điểm giống nhau hay mô tả có vẻ tương tự.

Khi chưa có xác nhận, thao tác đúng là ghi nhận thiếu dữ kiện và chuyển về hàng chờ chưa định danh. Bài học không cung cấp cách tạo, sửa hoặc lựa chọn dữ liệu để khiến một liên hệ được hệ thống chấp nhận.

### Bước 4. Kiểm tra trạng thái phiếu đích

Ngay cả khi đã có xác nhận về cặp mã, phiếu đích có thể đang dừng hoặc đã đổi phiên bản. Người học phải ghi đúng lý do bị chặn thay vì bỏ qua điều kiện.

Một quan sát đang bị chặn vẫn là quan sát hiện hành nếu giảng viên chưa rút nó. Vì vậy, không loại nó khỏi báo cáo chỉ để tổng điểm trông gọn hơn.

### Bước 5. Tách lập đề xuất khỏi chấp nhận

Người lập đề xuất không tự chấp nhận đề xuất của mình trong mô hình lớp. Người duyệt phải nhìn thấy nguồn xác nhận, trạng thái hai đối tượng và các sự kiện thay thế liên quan.

Nếu người duyệt không được phép xem dữ kiện cần thiết, hệ thống yêu cầu chuyển cho vai trò phù hợp. Không mở rộng quyền bằng cách sao chép chi tiết vào ô ghi chú.

### Bước 6. Lưu quyết định và giữ khả năng giải thích

Một quyết định chấp nhận chỉ cập nhật bảng kết quả của bài tập. Các nhãn “đã thu”, “đã hoàn”, “đã thanh toán”, “đã hoàn thành dịch vụ” không thuộc đầu ra của luồng này.

Khi có dữ kiện mới, tạo quyết định xem lại liên kết tới quyết định trước. Người đọc lịch sử cần phân biệt được:

- Điều gì đã được biết lúc quyết định cũ được đưa ra.
- Dữ kiện nào xuất hiện sau đó.
- Ai thay đổi quyết định và vì sao.
- Kết quả hiện hành là kết quả nào.

## 5. Ví dụ hoàn chỉnh: bộ bài có quan sát chưa định danh

### 5.1. Dữ kiện ban đầu

Bộ bài **BT-Q**, phiên bản **1**, dùng ba phiếu giả lập. Tất cả điểm đều là điểm học tập không thể đổi ra tiền, hàng hóa, dịch vụ hoặc quyền lợi.

| Phiếu | Ngữ cảnh mô phỏng | Phiên bản | Điểm | Điều kiện xem xét |
|---|---|---:|---:|---|
| P-01 | LK-01, CD-01 | 1 | 30 | Đủ điều kiện xem xét trong lớp |
| P-02 | LK-02, CD-02 | 2 | 20 | Đã dừng theo tình huống hủy dịch vụ |
| P-03 | LK-03, CD-03 | 1 | 25 | Đủ điều kiện xem xét trong lớp |

Giảng viên phát hành năm quan sát:

| Quan sát | Điểm | Hiệu lực | Xác nhận do giảng viên cung cấp |
|---|---:|---|---|
| O-01 | 30 | Hiện hành | XN-01 xác nhận liên hệ với P-01 phiên bản 1 |
| O-02 | 12 | Hiện hành | Chưa có xác nhận về phiếu đích |
| O-03 | 20 | Hiện hành | XN-03 xác nhận liên hệ với P-02 phiên bản 2 |
| O-04 | 25 | Đã rút | Giảng viên công bố O-05 thay thế O-04 |
| O-05 | 25 | Hiện hành | XN-05 xác nhận liên hệ với P-03 phiên bản 1 |

O-04 và O-05 là hai bản trong chuỗi sửa dữ liệu của giảng viên, không phải hai hiện tượng độc lập. Không coi việc hai bản có cùng điểm là căn cứ nhận diện; căn cứ duy nhất ở đây là công bố thay thế đã có sẵn.

### 5.2. Kết quả xem xét cần đạt

| Quan sát | Kết quả trong bảng lớp | Giải thích |
|---|---|---|
| O-01 | Được chấp nhận liên hệ P-01 sau khi người duyệt kiểm tra | Có xác nhận và phiếu đích đủ điều kiện |
| O-02 | Chưa định danh | Thiếu xác nhận, không tự chọn phiếu đích |
| O-03 | Bị chặn | Biết phiếu đích nhưng P-02 đã dừng |
| O-04 | Chỉ nằm trong lịch sử | Bản đã rút, có liên kết đến O-05 |
| O-05 | Được chấp nhận liên hệ P-03 sau khi người duyệt kiểm tra | Có xác nhận hiện hành và phiếu đích đủ điều kiện |

O-03 không chuyển sang “chưa định danh” vì đã biết phiếu đích. Điều còn thiếu là quyết định tiếp theo cho một phiếu đã dừng, không phải thông tin để nhận diện phiếu. Bài này dừng ở việc ghi nhận ngoại lệ, không đưa ra hướng dẫn xử lý tiền hoặc quyền lợi ngoài đời.

### 5.3. Kiểm tra bảng lớp bằng hai góc nhìn

**Theo số thẻ:**

- Có 5 quan sát được hiển thị nếu mở cả lịch sử.
- Có 4 quan sát hiện hành.
- Trong 4 quan sát hiện hành: 2 được chấp nhận, 1 chưa định danh, 1 bị chặn.
- Quan sát đã rút có 1 thẻ và không nằm trong ba nhóm hiện hành trên.

**Theo điểm học tập:**

- Điểm của các quan sát hiện hành: 30 + 12 + 20 + 25 = **87 điểm**.
- Điểm ở nhóm được chấp nhận: 30 + 25 = **55 điểm**.
- Điểm ở hàng chờ chưa định danh: **12 điểm**.
- Điểm ở hàng chờ bị chặn: **20 điểm**.
- Kiểm tra phân nhóm: 55 + 12 + 20 = **87 điểm**.

Tổng 112 điểm khi cộng cả năm thẻ chỉ mô tả các giá trị từng được hiển thị trong lịch sử. Nó không phải tổng hiện hành, vì đã cộng thêm 25 điểm của bản rút O-04. Giao diện phải gắn nhãn rõ để người xem không nhầm hai tập dữ liệu.

Không cần và không được làm cho mọi quan sát đều được chấp nhận. Bảng đúng vẫn có thể chứa ngoại lệ chưa giải quyết, miễn là nguồn gốc, trạng thái và trách nhiệm xem xét đều rõ.

### 5.4. Minh họa tách phần phân bổ khỏi liên hệ

Để tập đọc cột phân bổ, giảng viên đặt hai nhãn nội bộ **Nhãn-A** và **Nhãn-B**. Chúng không đại diện cho người bệnh, đơn vị bảo hiểm hay bất kỳ bên chi trả thật nào.

| Phiếu đủ điều kiện | Điểm Nhãn-A | Điểm Nhãn-B | Tổng điểm |
|---|---:|---:|---:|
| P-01 | 18 | 12 | 30 |
| P-03 | 10 | 15 | 25 |
| Tổng của hai phiếu trên | 28 | 27 | 55 |

Bảng này chỉ kiểm tra phép phân nhóm của bộ bài. Nó không xác lập phần viện phí của một bên. Việc liên hệ O-01 với P-01 cũng không tự đổi 18/12 thành một phân bổ khác.

Trong yêu cầu nghiệp vụ, cần giữ riêng nơi ghi nhận liên hệ, nơi lưu phân bổ được phép xem và nơi chứa quyết định của người có thẩm quyền. Phạm vi bài này không xác định chính sách tính viện phí hoặc trách nhiệm thanh toán.

### 5.5. Hành trình đầu-cuối và bộ đầu ra bàn giao

Người lập mở BT-Q phiên bản 1, kiểm tra nguồn và phân loại cả năm thẻ theo các bảng ở trên. Người lập chỉ tạo đề xuất cho O-01 và O-05 từ XN-01, XN-05; ghi rõ O-02 thiếu xác nhận, O-03 có phiếu dừng và O-04 đã rút. Người duyệt độc lập kiểm tra phiên bản và quyền trước khi chấp nhận hai đề xuất đủ điều kiện. Sau cùng, người kiểm tra mở bảng hiện hành cùng chuỗi lịch sử trong phạm vi quyền để xác nhận không có thẻ bị bỏ sót.

Bộ đầu ra hoàn chỉnh của ca gồm bảng kết quả ở mục 5.2, bảng kiểm số thẻ và điểm ở mục 5.3, bảng phân nhóm nội bộ ở mục 5.4 và các bản ghi sau:

| Bản ghi trong lớp | Tham chiếu và căn cứ | Kết quả bàn giao |
|---|---|---|
| QD-01, do người duyệt tạo sau đề xuất | O-01 trong BT-Q phiên bản 1; P-01 phiên bản 1; XN-01 | Chấp nhận liên hệ trong bảng lớp, không đổi đối tượng y tế mô phỏng |
| QD-05, do người duyệt tạo sau đề xuất | O-05 trong BT-Q phiên bản 1; P-03 phiên bản 1; XN-05 | Chấp nhận liên hệ trong bảng lớp |
| Hàng chờ của O-02 | BT-Q phiên bản 1; lý do thiếu xác nhận; giảng viên là vai trò bổ sung dữ kiện | Không có phiếu đích tự gán; vẫn nằm trong tập hiện hành |
| Hàng chờ của O-03 | XN-03; P-02 phiên bản 2 đã dừng; người duyệt phụ trách xem xét ngoại lệ | Bị chặn; không có quyết định chấp nhận mới |
| Chuỗi nguồn đã rút | O-04, công bố thay thế liên kết tới O-05 | Mở được lịch sử theo quyền, không cộng O-04 vào tổng hiện hành |

Mỗi bản ghi quyết định lưu vai trò người lập, vai trò người duyệt, thứ tự sự kiện và căn cứ; mỗi hàng chờ lưu lý do cùng vai trò phụ trách. Tên người thật và dữ liệu ngoài bộ bài không thuộc sản phẩm này. Ca kết thúc với **2 thẻ được chấp nhận, 1 chưa định danh, 1 bị chặn, 1 chỉ ở lịch sử**; không kết thúc bằng yêu cầu xóa sạch hàng chờ.

### 5.6. Điểm phân tích thiết kế và nhánh ngoại lệ

1. **Tách quan sát khỏi quyết định:** O-01 là dữ kiện nguồn còn QD-01 là kết luận của người duyệt. Nhờ vậy, có thể xem lại kết luận mà không sửa nguồn để làm mất căn cứ cũ.
2. **Ràng buộc phiên bản cụ thể:** QD-01 giữ P-01 phiên bản 1 để người kiểm tra biết người duyệt đã nhìn thấy dữ kiện nào. Nếu phiếu đổi phiên bản trước khi duyệt, dừng đề xuất để xem lại thay vì tự chuyển đích.
3. **Tách lý do hàng chờ:** O-02 thiếu xác nhận, O-03 biết đích nhưng phiếu đã dừng. Giữ hai nhóm giúp giao đúng vai trò bổ sung dữ kiện hoặc xem xét ngoại lệ, không nhầm việc cần làm.
4. **Tách lịch sử khỏi tập hiện hành:** Liên kết O-04 tới O-05 giải thích nguồn gốc thay đổi, còn nhãn tập dữ liệu ngăn việc cộng bản rút vào 87 điểm hiện hành. Giữ lịch sử không có nghĩa tính hai bản như hai thẻ hiện hành.

**Nhánh ngoại lệ đầu-cuối:** Nếu P-01 chuyển sang phiên bản 2 trước lúc người duyệt xử lý đề xuất, đề xuất gắn phiên bản 1 phải dừng ở trạng thái cần xem lại. Màn hình không hiển thị nó như quyết định chấp nhận; giữ nguyên xác nhận đã đọc, phiên bản cũ và lý do đổi trạng thái, giao người duyệt xem dữ kiện phiên bản mới. Khi chưa có kết luận mới, không tự suy ra O-01 được chấp nhận theo phiên bản 2 và không công bố lại bảng tổng ở mục 5.3 như kết quả mới đã duyệt.

## 6. Các biến thể của hành trình y tế giả lập

### 6.1. Hai lịch hẹn có vẻ trùng

Giảng viên đưa thêm LH-01 và LH-02 cùng tham chiếu hồ sơ HS-01. Chưa có công bố rằng hai lịch là một.

- Giữ hai mã lịch riêng.
- Ghi nhận nghi vấn vào hàng chờ kiểm tra lịch.
- Không gộp phiếu học tập hoặc quan sát chỉ vì hai lịch cùng hồ sơ.
- Quyết định về lịch hẹn không tự trở thành quyết định về liên hệ quan sát.

Đầu ra cần mô tả đối tượng nào bị nghi trùng và ai được phép xác nhận. Không kết luận hồ sơ người bệnh trùng chỉ từ lịch hẹn.

### 6.2. Hai hồ sơ giả lập đã được duyệt gộp

Giảng viên cung cấp một quyết định gộp HS-OLD vào HS-NEW có người phê duyệt và lịch sử. Phiếu cũ vẫn tham chiếu HS-OLD trong phiên bản tại thời điểm tạo.

Yêu cầu cần thể hiện cả tham chiếu lịch sử và hồ sơ hiện hành, theo quyền truy cập. Không xóa mã cũ trong nhật ký, không viết lại lịch sử để giả như HS-OLD chưa tồn tại.

Việc gộp hồ sơ không tự xác nhận bất kỳ quan sát nào còn ở hàng chờ chưa định danh. Liên hệ giữa quan sát và phiếu vẫn cần dữ kiện riêng của bộ bài.

### 6.3. Dịch vụ bị hủy sau một quyết định lớp

Giả sử P-01 đã được chấp nhận ở quyết định QD-01. Sau đó, giảng viên đổi P-01 sang phiên bản 2 với trạng thái dừng.

Kết quả mong đợi:

1. Giữ QD-01 cùng tham chiếu P-01 phiên bản 1 trong lịch sử.
2. Tạo yêu cầu xem lại do phiên bản phiếu thay đổi.
3. Hiển thị rõ quyết định đang chờ xem xét, không tiếp tục quảng bá như kết quả đã được xác nhận hiện hành.
4. Người có quyền đưa ra quyết định mới của bảng lớp.

Không tự tạo thao tác thu, hoàn hoặc điều chỉnh số dư. Trong phạm vi học tập này chỉ có thay đổi trạng thái và lịch sử quyết định.

### 6.4. Kết quả được sửa phiên bản

KQ-01 phiên bản 2 thay thế phiên bản 1 theo tình huống do giảng viên phát hành. Đây là đối tượng khác với quan sát O-01.

Không đổi mã quan sát, không suy ra phải đổi phân bổ điểm và không tự hủy quyết định liên hệ chỉ vì kết quả có phiên bản mới. Nếu giảng viên xác định thay đổi này ảnh hưởng một phiếu, tạo yêu cầu xem lại đúng phiếu đó và giữ chuỗi tham chiếu.

Không đọc hoặc mô tả ý nghĩa chuyên môn của kết quả. Bài chỉ quan tâm phiên bản, quyền mở và khả năng truy vết.

## 7. Quyền truy cập và trách nhiệm trong bảng lớp

| Vai trò giả lập | Được làm | Không được làm |
|---|---|---|
| Người chuẩn bị bộ bài | Tạo dữ kiện tổng hợp và công bố phiên bản theo vai trò giảng viên | Gắn dữ liệu thật vào bộ bài |
| Người lập đề xuất | Xem dữ kiện đã được phân quyền, lập đề xuất hoặc báo thiếu dữ kiện | Sửa quan sát nguồn, tự chấp nhận đề xuất của mình |
| Người duyệt | Xem dữ kiện cần thiết, chấp nhận, từ chối hoặc trả lại đề xuất | Bỏ qua trạng thái dừng mà không có quyết định thích hợp của bài |
| Người kiểm tra lịch sử | Xem các quyết định và phiên bản trong phạm vi được giao | Sửa quyết định hoặc mở rộng quyền truy cập |
| Người học chỉ xem tổng hợp | Xem số thẻ, điểm và lý do nhóm ở mức cho phép | Mở chi tiết mô phỏng bị hạn chế |

Quyền xem thống kê không đồng nghĩa quyền xem chi tiết. Nếu một hàng bị ẩn chi tiết, tổng hợp vẫn cần biểu thị số ngoại lệ phù hợp với quyền, tránh khiến người đọc tưởng không có ngoại lệ.

Nhật ký của quyết định nên trả lời được sáu câu hỏi:

1. Ai thực hiện thao tác trong lớp?
2. Tác động tới quan sát, phiếu hoặc quyết định nào?
3. Phiên bản trước và sau là gì?
4. Căn cứ xác nhận nào đã có lúc đó?
5. Vì sao trạng thái thay đổi?
6. Quyết định hiện hành có thay thế quyết định nào không?

Không đưa thông tin nhạy cảm vào ô lý do tự do. Dùng mã lý do và mô tả tối thiểu đủ hiểu tình huống giả lập.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả trong bài tập | Cách sửa yêu cầu |
|---|---|---|
| Thấy cùng điểm thì coi là cùng phiếu | Có liên hệ không được chứng thực | Chỉ nhận xác nhận của giảng viên, thiếu thì giữ hàng chờ |
| Dùng một nhãn “đã khớp” cho mọi bước | Không biết mới đề xuất hay đã được duyệt | Tách nhãn nguồn, đề xuất và quyết định |
| Đưa O-03 vào nhóm chưa định danh | Che mất việc phiếu đã dừng | Giữ nhóm bị chặn và lý do dừng |
| Xóa O-04 sau khi có O-05 | Không giải thích được lịch sử | Giữ bản rút và liên kết thay thế |
| Cộng cả bản rút vào tổng hiện hành | Tổng điểm không phản ánh đúng tập đang xem | Phân biệt rõ tập hiện hành và lịch sử |
| Cho người lập tự duyệt | Thiếu bước kiểm tra độc lập của lớp | Tách quyền và chặn thao tác tự duyệt |
| Coi gộp hồ sơ là chấp nhận mọi liên hệ | Trộn quyết định về hồ sơ với quyết định về quan sát | Giữ đối tượng và căn cứ riêng |
| Đổi nội dung ghi chú để tránh trạng thái bị chặn | Mất dấu vết và hiểu sai nguyên nhân | Khóa dữ kiện nguồn, tạo yêu cầu xem xét có lịch sử |
| Dùng nhãn điểm như số tiền hoặc quyền lợi | Vượt phạm vi bộ bài | Gắn nhãn điểm không quy đổi ở mọi bảng tổng hợp |

## 8. Tiêu chí chấp nhận cho bài tập

Các tiêu chí sau kiểm tra hành vi của mô hình lớp, không phải tiêu chuẩn cho một hệ thống thanh toán thực tế.

| Tình huống | Kết quả cần quan sát |
|---|---|
| Mở bộ BT-Q phiên bản 1 | Nhìn thấy 5 thẻ khi có lịch sử và 4 thẻ hiện hành |
| Xem O-02 | Có lý do thiếu xác nhận, không có phiếu đích được tự gán |
| Xem O-03 | Có tham chiếu P-02 phiên bản 2, trạng thái bị chặn vì phiếu dừng |
| Xem O-04 | Có nhãn đã rút và liên kết O-05, không tham gia tổng hiện hành |
| Người lập thử tự chấp nhận | Thao tác không được phép, đề xuất chưa thành quyết định được duyệt |
| Phiếu đổi phiên bản trước khi duyệt | Phải xem lại; không âm thầm duyệt theo dữ kiện mới |
| Mở chi tiết khi thiếu quyền | Không lộ dữ liệu bị hạn chế và không khuyến khích sao chép để né quyền |
| Xem tổng điểm hiện hành | Hiện 87 điểm, chia thành 55 được chấp nhận, 12 chưa định danh, 20 bị chặn |
| Xem lịch sử thay thế quyết định | Phân biệt được quyết định cũ và kết quả hiện hành |

## Bài thực hành

Mỗi bài là một tình huống độc lập. Bài A, B và C cùng bắt đầu lại từ BT-Q phiên bản 1 ở mục 5; không cộng dồn thay đổi giữa các bài. Bài D dùng bộ riêng BT-R. Chỉ dùng điểm học tập không quy đổi.

### Bài A: thêm một quan sát thiếu xác nhận

Giảng viên thêm O-06, hiện hành, 8 điểm học tập, chưa công bố liên hệ với phiếu nào. Các dữ kiện BT-Q khác giữ nguyên.

Hãy viết:

- Nhóm trạng thái của O-06.
- Tổng số quan sát hiện hành mới.
- Tổng điểm hiện hành mới.
- Số điểm chưa định danh mới.
- Dữ kiện còn thiếu và vai trò cần cung cấp dữ kiện đó.

Không tự tạo phiếu đích cho O-06. Không phân bổ 8 điểm cho các phiếu có sẵn.

### Bài B: kiểm tra hai màn hình

Màn hình thứ nhất ghi “Tất cả: 5 quan sát, 112 điểm”. Màn hình thứ hai ghi “Hiện hành: 4 quan sát, 87 điểm”, nhưng không giải thích sự khác biệt.

Hãy viết yêu cầu sửa nhãn, cách thể hiện thẻ đã rút và đường mở lịch sử để người học hiểu đúng cả hai màn hình. Không sửa dữ kiện nguồn để làm hai tổng bằng nhau.

### Bài C: thay đổi sau khi duyệt

P-03 đổi sang phiên bản 2 trong bộ bài mới do giảng viên công bố. Quyết định cũ vẫn tham chiếu phiên bản 1. Chưa có chỉ dẫn về ảnh hưởng của thay đổi.

Hãy mô tả trạng thái chờ xem lại, người có quyền xem xét và thông tin cần giữ trong lịch sử. Không suy ra nội dung thay đổi hoặc tự thay quyết định cũ.

### Bài D: thiết kế bảng ngoại lệ và quyền xem

Bộ BT-R phiên bản 1 có đúng hai quan sát hiện hành, không có bản rút. R-O1 có 9 điểm, được giảng viên xác nhận liên hệ R-P1 phiên bản 3, nhưng phiếu đã dừng. R-O2 có 6 điểm, chưa có xác nhận phiếu đích. Vai trò người học tổng hợp chỉ được xem số thẻ, điểm và nhóm lý do; không được mở tham chiếu chi tiết. Người lập đề xuất và người duyệt là hai vai trò khác nhau.

Hãy bàn giao:

- Bảng phân loại hai quan sát cùng lý do và vai trò phụ trách bước tiếp theo.
- Tổng số thẻ và điểm cho ba nhóm: được chấp nhận, chưa định danh, bị chặn.
- Bốn tiêu chí Given–When–Then bao phủ trạng thái dừng, thiếu xác nhận, quyền chỉ xem tổng hợp và việc không cho người lập tự duyệt.
- Danh sách trường nhật ký tối thiểu, không dùng danh tính thật hoặc dữ liệu ngoài bộ bài.

Không tự tạo liên hệ cho R-O2, không thay trạng thái R-P1 và không cấp thêm quyền để hoàn tất bài.

<details>
<summary>Đáp án gợi ý cho Bài A–D</summary>

**Bài A.** O-06 thuộc nhóm chưa định danh vì không có xác nhận về phiếu đích. Có 5 quan sát hiện hành và 87 + 8 = **95 điểm**; nhóm chưa định danh tăng từ 12 lên **20 điểm**. Nhóm được chấp nhận vẫn 2 thẻ, 55 điểm; nhóm bị chặn vẫn 1 thẻ, 20 điểm. Cần giảng viên công bố xác nhận thuộc bộ bài nếu có; người học không được tự tạo phiếu đích hoặc phân bổ 8 điểm.

**Bài B.** Đổi nhãn màn hình thứ nhất thành “Bao gồm lịch sử: 5 quan sát, tổng giá trị từng hiển thị 112 điểm; có 1 bản đã rút, không phải tổng hiện hành”. Màn hình thứ hai giữ “Hiện hành: 4 quan sát, 87 điểm”. Gắn nhãn đã rút cho O-04 ở cả danh sách lẫn chi tiết; đặt đường mở chuỗi O-04 → O-05 chỉ cho vai trò có quyền. Chênh 25 điểm đến từ bản rút O-04, nên không sửa nguồn để làm hai tổng bằng nhau và không hiển thị lịch sử cho người thiếu quyền.

**Bài C.** Giữ quyết định cũ tham chiếu P-03 phiên bản 1, tạo yêu cầu xem lại có tham chiếu phiên bản 2 và giao người duyệt được phép xem dữ kiện. Lưu mã quyết định cũ, phiên bản trước/sau, nguồn công bố của giảng viên, thứ tự sự kiện, lý do cần xem lại và vai trò đang phụ trách. Hiển thị nhãn cần xem lại thay vì quảng bá quyết định cũ như đã xác nhận cho phiên bản 2. Chưa đủ dữ kiện để đưa ra kết luận mới hoặc một tổng mới đã được duyệt.

**Bài D.** Bảng kết quả:

| Quan sát | Nhóm và lý do | Vai trò phụ trách |
|---|---|---|
| R-O1 | Bị chặn; đã biết đích nhưng R-P1 phiên bản 3 dừng | Người duyệt xem xét ngoại lệ, không tự mở lại phiếu |
| R-O2 | Chưa định danh; chưa có xác nhận | Giảng viên cung cấp dữ kiện nếu có |

Nhóm được chấp nhận có **0 thẻ, 0 điểm**; chưa định danh **1 thẻ, 6 điểm**; bị chặn **1 thẻ, 9 điểm**. Tổng **2 thẻ, 15 điểm** vẫn hợp lệ dù không có thẻ nào được chấp nhận, vì cả hai đều là ngoại lệ còn hiệu lực.

Bốn tiêu chí chấp nhận mẫu:

1. **Given** R-O1 có xác nhận và R-P1 phiên bản 3 đã dừng, **When** phân loại, **Then** kết quả là bị chặn với lý do dừng, không có quyết định chấp nhận mới.
2. **Given** R-O2 chưa có xác nhận, **When** mở bảng hiện hành, **Then** R-O2 ở nhóm chưa định danh, không có phiếu đích tự gán.
3. **Given** vai trò chỉ xem tổng hợp, **When** xem BT-R hoặc yêu cầu mở chi tiết, **Then** chỉ thấy số thẻ, điểm, nhóm lý do được phép; không lộ mã tham chiếu chi tiết qua màn hình hoặc thông báo từ chối.
4. **Given** người lập đề xuất không có quyền tự duyệt, **When** họ yêu cầu chấp nhận đề xuất của mình, **Then** thao tác bị từ chối, không đổi kết quả và có sự kiện kiểm tra theo quyền.

Nhật ký tối thiểu giữ mã bộ bài/phiên bản, mã quan sát, mã phiếu/phiên bản nếu được xác nhận, mã căn cứ nếu có, loại sự kiện, vai trò thực hiện, thứ tự sự kiện, trạng thái trước/sau, lý do, vai trò phụ trách và quyết định bị thay thế nếu có. Lưu tham chiếu trong vùng được phân quyền không đồng nghĩa công khai tham chiếu cho người chỉ xem tổng hợp.

</details>

## Câu hỏi tự kiểm tra

1. Một thẻ xuất hiện trên bảng, có xác nhận của giảng viên và được người duyệt chấp nhận khác nhau thế nào?
2. Vì sao một quan sát đã biết phiếu đích nhưng phiếu dừng không thuộc nhóm chưa định danh?
3. Quyết định gộp HS-OLD vào HS-NEW có đủ để đưa O-02 ra khỏi hàng chờ chưa định danh không? Vì sao?
4. KQ-01 có phiên bản mới có tự làm thay đổi quyết định liên hệ của O-01 không?
5. Quyền xem tổng số ngoại lệ có đồng nghĩa quyền xem chi tiết và nhật ký đầy đủ không?
6. Tổng điểm phân nhóm đúng với tổng hiện hành có chứng minh mọi quyết định đều đáng tin cậy không? Cần kiểm tra thêm gì?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. **Có mặt** là sự hiện diện của nguồn; **có xác nhận** là cặp mã đã được giảng viên chứng thực theo phiên bản; **được chấp nhận** là quyết định qua bước người duyệt. Tách ba nhãn để không nhầm đề xuất với kết quả hoặc trạng thái dịch vụ.
2. Phiếu đích đã rõ nên không thiếu liên hệ định danh. Điều kiện chưa đạt là trạng thái phiếu; nhóm bị chặn giữ được lý do và vai trò xem xét phù hợp.
3. Không. Gộp hồ sơ là quyết định về hồ sơ; O-02 vẫn thiếu xác nhận liên hệ với phiếu. Hai đối tượng có căn cứ và lịch sử riêng.
4. Không tự thay đổi. Kết quả và quan sát là hai đối tượng khác nhau; chỉ tạo yêu cầu xem lại đúng phiếu khi giảng viên xác định thay đổi có ảnh hưởng, đồng thời giữ phiên bản cũ.
5. Không. Quyền tổng hợp, quyền chi tiết và quyền nhật ký cần xác định riêng theo vai trò; việc hiển thị số ngoại lệ không cấp thêm quyền truy cập.
6. Không. Phép cộng chỉ kiểm tra tập thẻ và phân nhóm. Vẫn phải kiểm tra nguồn xác nhận, hiệu lực, phiên bản, quyền lập/duyệt và chuỗi thay thế để giải thích được quyết định.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đây là quan sát tổng hợp và điểm không quy đổi; không có danh tính, dữ liệu tài chính hoặc dữ liệu thanh toán thật.
- [ ] Phân biệt hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả, phiếu và quan sát; không suy trạng thái của đối tượng này từ đối tượng khác.
- [ ] Mỗi liên hệ được đề xuất đều có mã xác nhận do giảng viên cung cấp; quan sát thiếu xác nhận không bị tự gán phiếu.
- [ ] Bảng thể hiện riêng chưa định danh, bị chặn, tranh chấp và bản đã rút khi có dữ kiện tương ứng; không che ngoại lệ bằng bộ lọc không nhãn.
- [ ] Bản đã rút có liên kết thay thế, mở được theo quyền và không tham gia tổng hiện hành.
- [ ] Ca BT-Q giữ đúng 4 thẻ hiện hành, 87 điểm, gồm 55 được chấp nhận, 12 chưa định danh và 20 bị chặn.
- [ ] Quyết định lưu đúng phiên bản đã xem; thay phiên bản trước hoặc sau duyệt đều có điểm dừng và đường xem lại rõ ràng.
- [ ] Người lập không tự duyệt; vai trò tổng hợp không mở được dữ kiện chi tiết hoặc nhật ký ngoài quyền.
- [ ] Nhật ký giữ nguồn căn cứ, vai trò, lý do, thứ tự sự kiện và liên kết quyết định thay thế; không ghi đè quyết định cũ.
- [ ] Các tình huống lịch hẹn trùng, gộp hồ sơ, phiếu dừng và sửa phiên bản kết quả không tự kích hoạt kết luận ở đối tượng khác.
- [ ] Bài A–D là các nhánh độc lập, đáp án và câu hỏi 1–6 khớp số thứ tự, đáp án được ẩn trong khối mở rộng.
- [ ] Không có thao tác bên ngoài bảng lớp, hướng dẫn xử lý tiền, hạch toán, nghĩa vụ pháp lý, chẩn đoán hoặc điều trị.

## 9. Điểm cần nhớ

Một bảng xem xét đáng tin cậy phải chấp nhận việc còn ngoại lệ. Quan sát thiếu xác nhận được giữ nguyên ở hàng chờ, quan sát có phiếu đã dừng được ghi lý do riêng, và bản rút vẫn có chỗ trong lịch sử.

Trong bối cảnh vận hành y tế giả lập, lịch hẹn, hồ sơ, lượt khám, chỉ định, kết quả và phiếu học tập luôn có ranh giới riêng. Một quyết định về liên hệ quan sát không thay thế quyết định về các đối tượng đó.

Mọi số liệu trong bài đều là điểm học tập không quy đổi do giảng viên đặt ra. Không dùng bài này để suy ra cách xác nhận giao dịch, phân bổ viện phí, thực hiện nghĩa vụ tài chính hoặc xử lý dữ liệu thanh toán thật.

## Tài liệu tham khảo

Các nguồn chính thống sau dùng để tra cứu nguồn gốc dữ liệu, lịch sử và quyền truy cập trong hệ thống thông tin y tế. Quy tắc phân loại BT-Q/BT-R và các mã trong bài là quy ước sư phạm, không phải mô hình thanh toán hoặc yêu cầu phải triển khai FHIR.

1. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu cách mô tả hoạt động tạo/sửa, chủ thể tham gia và tham chiếu đến một phiên bản dữ liệu; hữu ích khi giải thích căn cứ của quyết định và chuỗi thay thế.
2. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu sự kiện nhật ký, vai trò tham gia, đối tượng chịu tác động và kết quả thao tác; dùng để phân biệt lịch sử truy cập với nguồn gốc nội dung.
3. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html): Tra cứu phân biệt xác thực, kiểm soát truy cập và nhật ký; nguồn nhấn mạnh FHIR không tự cung cấp một cơ chế bảo mật hoàn chỉnh.
