# Dùng wireframe và nguyên mẫu để kiểm chứng luồng tương tác

## 1. Mục tiêu: học từ việc người dùng thực hiện nhiệm vụ

Một màn hình nhập phiếu có thể trông gọn nhưng không giúp người nộp biết tại sao bị trả bổ sung, dữ liệu có được giữ hay họ cần nộp lại bằng một mã mới. Nếu chỉ hỏi “anh/chị có thích thiết kế này không?”, nhóm chưa biết người dùng có hoàn thành được công việc hay hiểu trạng thái đúng không.

Wireframe và nguyên mẫu giúp đưa những giả thuyết tương tác ra thành thứ có thể nhìn, thao tác và quan sát. BA dùng chúng cùng người thiết kế, nghiệp vụ, kỹ thuật và QA để làm rõ hành trình, kiểm tra cách hiểu và tìm điểm cần sửa trước khi đầu tư sâu hơn.

Sau bài này, bạn có thể:

- chọn hình thức/mức chi tiết phù hợp câu hỏi cần học;
- nối màn hình với trạng thái, dữ liệu, quy tắc và hành động;
- dựng luồng có nhánh lỗi, bổ sung, gửi lại, đang xử lý và chưa rõ;
- viết nhiệm vụ thử trung lập, quan sát hành vi và mức trợ giúp;
- phân biệt quan sát, diễn giải, giả thuyết và quyết định;
- ghi kết luận theo phiên bản/phạm vi, cập nhật yêu cầu và ca kiểm tra;
- nhận diện điều nguyên mẫu chưa chứng minh về backend, quyền, tích hợp và giá trị thực.

**Quy ước:** mọi màn hình chữ, mã, phiên bản, nhiệm vụ, quan sát, số liệu và cơ chế bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Chúng không là nguyên mẫu đã triển khai hoặc kết quả nghiên cứu thật. Dữ kiện bắt buộc của luồng phiếu nằm ở mục 4. Các tình huống hoàn tiền, CRM, nhà cung cấp và API là độc lập, không cộng số liệu hoặc ghép hồ sơ.

## 2. Wireframe, nguyên mẫu và điều cần chứng minh

### 2.1. Phân biệt theo công dụng

| Dạng | Trọng tâm thường dùng | Có thể giúp học | Chưa tự chứng minh |
|---|---|---|---|
| Wireframe | cấu trúc thông tin, vị trí và thứ bậc nội dung/thao tác | người dùng thấy gì, hiểu nhóm thông tin và hành động tiếp ra sao | tương tác thực, logic hoặc chất lượng vận hành |
| Nguyên mẫu giấy | các màn hình/thẻ được người điều phối thay theo thao tác | trình tự, ngôn ngữ, cách hiểu nhanh với chi phí sửa nhỏ | thời gian hệ thống, lưu dữ liệu hay xử lý đồng thời |
| Nguyên mẫu bấm nối màn hình | đường đi, phản hồi và trạng thái được dựng trong công cụ | người dùng có tìm được đường và hiểu phản hồi không | nhánh số liệu thật nếu chỉ gắn hotspot, dữ liệu đã được kiểm tra |
| Nguyên mẫu có logic/mã | biểu mẫu, nhánh, lưu tạm hoặc tương tác thực hơn trong môi trường thử | sửa dữ liệu, điều hướng, một số hành vi thiết bị/đầu vào phù hợp cách dựng | hệ thống thật đã đủ quyền, khả năng chịu tải, tích hợp và tác động |
| Bản sản phẩm trong môi trường kiểm tra | hành vi thực thi đã xây trong phạm vi xác định | tích hợp, dữ liệu, tác vụ và bằng chứng sản phẩm | mọi nhu cầu/giá trị hoặc mọi môi trường đều đã đạt |

Các tên gọi có thể khác giữa nhóm. Ghi rõ phần nào là hình, phần nào bấm được, phần nào có logic và phần nào đang giả lập. Một hình rất đẹp vẫn có thể là mô phỏng tĩnh; một wireframe đơn giản có thể trả lời đúng câu hỏi hiện tại.

GOV.UK hướng dẫn chọn dạng nguyên mẫu theo điều cần tìm hiểu, từ phác thảo tới dạng có mã, và phân biệt nguyên mẫu với dịch vụ dùng thật. Bài tham khảo nguyên tắc thử/sửa thiết kế, không áp các mốc hoặc công cụ bắt buộc của chính phủ Anh cho tình huống nội bộ. Xem [GOV.UK — Making prototypes](https://www.gov.uk/service-manual/design/making-prototypes).

### 2.2. Độ giống thật có nhiều chiều

Không chỉ hỏi nguyên mẫu đẹp đến mức nào. Cần xem:

- **nội dung:** từ vựng, dữ liệu, hướng dẫn và thông báo có đủ thật cho nhiệm vụ không;
- **tương tác:** nhập/sửa/quay lại/gửi lại và phản hồi nào hoạt động;
- **quy tắc/dữ liệu:** được tính từ đầu vào hay do người điều phối chọn màn hình;
- **bối cảnh:** thiết bị, người dùng, mức hỗ trợ và công việc có gần mục tiêu thử không;
- **hệ thống:** có nguồn/tác vụ thật hay chỉ kết quả được gán sẵn.

Chọn mức đủ để người tham gia thể hiện hành vi cần quan sát. Nếu hỏi có hiểu thông báo bổ sung không, một luồng bấm với nội dung phù hợp có thể đủ. Nếu hỏi nhập tiền lẻ có dẫn đến đúng phản hồi không, hotspot luôn đi một trang thành công không kiểm tra được sự phụ thuộc vào dữ liệu. Cần logic thử phù hợp hoặc kịch bản mô phỏng được điều phối nhất quán, đồng thời giữ giới hạn kết luận.

### 2.3. Một câu hỏi cho mỗi phần thử

Ví dụ **giả thuyết đề xuất**:

> Người nộp hiểu rằng phiếu cần bổ sung chưa tới cấp duyệt, tìm được việc cần làm và gửi lại từ đúng hồ sơ mà không tạo một phiếu khác ngoài ý muốn.

Điều cần quan sát là hiểu trạng thái, tìm hành động, sửa/bổ sung và nhận biết kết quả. Chưa cần xây mọi dashboard, trang quản trị hoặc tích hợp. Nếu luồng xác minh chưa có nguồn rõ, ghi đó là câu hỏi nghiệp vụ/kỹ thuật, không dùng prototype để tự quyết FULL.

## 3. Bắt đầu từ nhiệm vụ và bản đồ trạng thái

### 3.1. Thẻ thử nguyên mẫu

Mẫu **đề xuất**:

```text
questionId / giả thuyết và quyết định cần hỗ trợ:
người dùng/nhóm công việc, tình huống và mục tiêu:
phạm vi màn hình/luồng/thiết bị và phần loại trừ:
nguồn quy tắc, thuật ngữ và phần chưa rõ:
prototypeId@version, dữ liệu và trạng thái ban đầu:
phần thật / có logic thử / gán sẵn / người điều phối mô phỏng:
nhiệm vụ trung lập, dấu hiệu hoàn thành và điều cần quan sát:
cách ghi mức trợ giúp, lỗi nguyên mẫu và câu hỏi:
người tham gia/quan sát/điều phối theo vai trò:
giới hạn kết luận và bước tiếp dự kiến:
```

Chọn một người dùng cụ thể cho từng nhiệm vụ. Người nộp sửa phiếu khác người xác minh kết luận danh mục, người duyệt bắt đầu xử lý hoặc vận hành đối soát. Nếu thử nhiều vai trò, ghi lúc nào đổi vai và trạng thái nào được chuẩn bị; đừng giả định một người vừa hiểu mọi vai trò là đại diện cho tất cả.

### 3.2. Liên kết màn hình với trạng thái

Một luồng tương tác cần biết:

| Thành phần | Câu hỏi |
|---|---|
| Trạng thái trước | người dùng đang ở hồ sơ/lần nộp nào, dữ kiện nào đã có? |
| Hành động | họ có thể nhập, lưu, gửi, sửa, quay lại hoặc yêu cầu hỗ trợ gì? |
| Phản hồi | hệ thống hiển thị điều gì ngay và điều gì phải chờ? |
| Trạng thái sau | phiếu là nháp, sai tiền, cần xác minh, bổ sung hay đã vào cấp? |
| Dữ liệu giữ/đổi | quay lại hoặc bổ sung có giữ giá trị/định danh/lịch sử không? |
| Quyền và vai trò | ai được làm hành động và ai tiếp nhận công việc? |
| Điều không được xảy ra | có tự tạo tác vụ, mất dữ liệu hoặc khiến hiểu đã duyệt xong không? |

Wireframe đơn lẻ không cho đủ những câu trả lời này. Có thể thêm chú thích trạng thái, bảng chuyển hoặc sơ đồ; không cần một mô hình lớn nếu phạm vi nhỏ đã rõ. Nếu dùng BPMN/DMN cho quy trình/quy tắc, nối màn hình tới chúng thay vì để hai bộ mô tả khác nghĩa.

### 3.3. Đừng mô phỏng chỉ đường thuận lợi

Các nhánh nên cân nhắc theo câu hỏi/rủi ro gồm dữ kiện sai, thiếu, chưa rõ; bổ sung/gửi lại; đang gửi; chưa biết kết quả; quay lại; lỗi phụ thuộc; không có việc; đã có kết quả và khác vai trò. Không bắt mọi vòng thử dựng đủ mọi lỗi tương lai, nhưng ghi phần chưa dựng để không gọi toàn hành trình đã được kiểm tra.

Một nút chưa bấm được vì chưa dựng là giới hạn nguyên mẫu. Người dùng không tìm nút đang có là quan sát có thể về thiết kế. Hai tình huống cần ghi khác nhau; không tính mọi lỗi nguyên mẫu thành người dùng không hoàn thành, cũng không bỏ quan sát thiết kế chỉ vì nhóm đã biết đường đúng.

## 4. Dữ kiện luồng phiếu và giới hạn mô phỏng

### 4.1. Quy tắc bắt buộc

Dữ kiện giả lập được giao:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp khác cá nhân được giao, phê duyệt xong hoặc thanh toán.

Trong bài FULL nghĩa đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp; MISSING là thiếu. UNKNOWN/rỗng/lỗi nguồn chưa được dữ kiện gốc quy định đầy đủ. Bài **đề xuất** giữ để xác minh, chưa chọn cấp; cách cụ thể cần người có trách nhiệm xác nhận khi áp dụng.

### 4.2. Phạm vi nguyên mẫu P-FLOW giả lập

Giả lập thử một loại phiếu tại A với vai trò người nộp. Nội dung danh mục, mã hồ sơ, nhãn trạng thái và thao tác dưới đây là **đề xuất thiết kế**, chưa là quy định có thật. Kết quả xác minh do dữ liệu tình huống/người điều phối mô phỏng, không có dịch vụ đọc/xác thực tệp thật. Không gửi thông báo, tạo tác vụ, duyệt hoặc thanh toán thật.

Một nhãn trong nguyên mẫu nói “đã chuyển cấp” nghĩa là đang minh họa trạng thái đó. Nhóm phải biết đây không là bằng chứng một tác vụ đã đến đúng người. Không dùng nguyên mẫu trông giống thật làm luồng xử lý công việc thật.

Có thể hiển thị hướng dẫn chuẩn bị chứng từ ngay từ màn hình đầu. Điều này khác việc thực thi đánh giá/chọn cấp: tại lần gửi, kiểm tra tiền vẫn trước, thiếu chứng từ vẫn bổ sung trước chọn cấp. Hướng dẫn trên giao diện không tự đổi thứ tự nghiệp vụ.
## 5. Bộ wireframe và trạng thái đề xuất

### 5.1. Màn hình nhập và xem lại dữ kiện

Wireframe chữ `WF-01` **giả lập**:

```text
Tạo phiếu — loại minh họa tại A

Số tiền (đồng)
[ 20000000                                  ]
Nhập số nguyên dương. Không nhập phần lẻ của đồng.

Chứng từ
[ Chọn tệp minh họa ]
Tệp đã tải lên: tài liệu A
Đủ chứng từ được xác định theo kết quả kiểm tra danh mục.

[ Lưu nháp ]                 [ Xem lại để gửi ]
```

Các nút/lời giải thích là đề xuất cần thử. Tên “tài liệu A” không phải danh mục bắt buộc thực tế. Danh mục áp dụng và người xác minh vẫn cần nguồn xác nhận. Tải tệp chỉ thay trạng thái tệp, chưa tự đặt chứng từ FULL hoặc hiển thị đã vào cấp duyệt.

Trang xem lại cần giúp người nộp đọc lại số tiền và nội dung trước gửi, có đường sửa. Nếu người dùng sửa tiền/tệp khi quay lại, nguyên mẫu phải thể hiện dữ kiện sau sửa, không lặng lẽ dùng bộ dữ kiện cũ rồi vẫn đi trang thành công. Chọn có trang xem lại hay cách xác nhận khác theo rủi ro/câu hỏi cần học; bài không bắt mọi biểu mẫu đều có cùng số màn hình.

### 5.2. Phản hồi tiền không hợp lệ

`WF-02` **đề xuất** cho ca nhập `12500000.50`:

```text
Chưa thể gửi phiếu

Số tiền phải là số nguyên dương theo đồng.
Giá trị đang nhập: 12500000.50
[ Sửa số tiền ]

Các nội dung khác bạn đã nhập vẫn được giữ trong bản nháp.
Chưa chọn cấp duyệt.
```

Đây là nội dung để thử khả năng hiểu/sửa lỗi, không tự là kết quả của một hàm kiểm tra thật. Không hướng dẫn làm tròn thành `12500001` hoặc tự đổi giá trị để hợp thức dữ liệu. Nếu nguồn tiền thực có đơn vị khác, cần hợp đồng riêng; trong bài dùng đồng và nguyên dương như dữ kiện đã cho.

Đề xuất giữ dữ liệu người dùng đã nhập để họ sửa đúng chỗ. Khả năng lưu thật, thời hạn lưu, phiên làm việc và quyền phải được thiết kế/kiểm chứng ở hệ thống phù hợp trước dùng thật; màn hình này chưa chứng minh các điều đó. Với số âm và thiếu chứng từ, phản hồi xử lý tiền trước, chưa dùng nhánh chứng từ để che lỗi tiền.

### 5.3. Đã nhận và đang xác minh khác đủ điều kiện

Nếu tiền hợp lệ nhưng chưa có kết quả chứng từ, một trạng thái **đề xuất** có thể là:

```text
Phiếu P01 — đã nhận, đang xác minh chứng từ
Số tiền: 20000000 đồng

Chưa chọn cấp duyệt.
Bạn có thể theo dõi kết quả tại phiếu này.
[ Xem phiếu ]
```

“Đang xác minh” là cách đề xuất biểu diễn phần chưa có kết quả, cần xác nhận nghiệp vụ/trách nhiệm. Không tự tính nó là hàng đợi cấp duyệt. Trong nguyên mẫu, người điều phối chuẩn bị kết quả thiếu/đủ của ca để chuyển trạng thái; không dùng thời gian chờ do người điều phối bấm làm dữ liệu hiệu năng hệ thống.

### 5.4. Trả bổ sung với hành động rõ

`WF-03` **giả lập** khi P01 tiền hợp lệ nhưng MISSING:

```text
Phiếu P01 — cần bổ sung chứng từ
Số tiền: 20000000 đồng

Cần bổ sung: tài liệu minh họa B
Lý do/hướng dẫn: [nội dung theo kết quả kiểm tra danh mục]
Chưa chọn cấp duyệt.

[ Bổ sung cho phiếu này ]         [ Xem lịch sử ]
```

Tên tài liệu B và nút lịch sử là bổ sung thiết kế học tập. Chọn nội dung hướng dẫn thật dựa danh mục và phản hồi của người xác minh. “Bổ sung cho phiếu này” là giả thuyết giúp nhận ra cùng hồ sơ, không một quy tắc định danh đã được quyết định cho mọi hệ thống.

Nguyên mẫu cần cho thử việc tìm đường, bổ sung, xem lại dữ kiện và gửi lại. Sau gửi lại, nếu kết quả chưa được xác minh, quay về trạng thái chờ xác minh thích hợp; không đổi sang FULL chỉ vì đã thêm tệp. Nếu tiền đổi, luồng vẫn đánh giá tiền trước rồi chứng từ rồi cấp theo dữ kiện/bản áp dụng được xác nhận.

### 5.5. Đủ điều kiện và đã vào cấp

`WF-04` **giả lập** cho P01 sau khi dữ kiện của ca đã xác nhận hợp lệ và FULL:

```text
Phiếu P01 — đã chuyển tới cấp giám đốc
Số tiền: 20000000 đồng
Chứng từ: đã được xác minh đủ theo danh mục áp dụng

Đang chờ người được phân công bắt đầu xử lý.
Đây chưa phải kết quả phê duyệt cuối cùng hoặc thanh toán.
[ Theo dõi phiếu ]
```

Nội dung này thử cách người dùng hiểu trạng thái. Có thể rút gọn lời giải thích nếu người dùng vẫn hiểu đúng; không đưa chi tiết kỹ thuật không giúp họ quyết định. Nếu danh sách người nhận/phạm vi quyền chưa được xác nhận, không tự đặt tên giám đốc vào prototype như đã phân công thật.

Cùng tiền `19999999` và FULL phải thể hiện trưởng bộ phận; đúng `20000000` và từ đó phải là giám đốc. Người nộp không tự chọn cấp để né quy tắc. Nguyên mẫu có thể minh họa kết quả tự chọn theo ca, nhưng chưa chứng minh engine/adapter/tác vụ thật làm đúng.

### 5.6. Đang gửi, chưa rõ kết quả và gửi lại

Một luồng thử cần cân nhắc người dùng bấm gửi khi mất phản hồi. Có thể dựng các màn hình **đề xuất**:

- “Đang gửi” với phản hồi cho biết thao tác đang diễn ra;
- “Chưa xác định được kết quả gửi” với đường kiểm tra phiếu theo định danh;
- kết quả đã nhận từ trước, giúp người dùng theo cùng hồ sơ;
- lỗi nguồn xác minh, chưa chọn cấp, có đầu mối hoặc việc tiếp theo theo cơ chế được xác nhận.

Vô hiệu nút trong lúc gửi có thể giảm một thao tác lặp, chưa chứng minh chống trùng khi mạng/thiết bị gửi lại. Nếu dựng nút gửi lại, phải ghi nó giả lập điều gì, dùng cùng ý định nào và hợp đồng thực còn cần làm rõ. Không dùng thông báo “thất bại” cho trạng thái chưa rõ nếu chưa biết hệ thống đã nhận hay chưa.

Không bắt người dùng tạo một phiếu mới chỉ để thoát màn hình kẹt. Cách tra/tái gửi/định danh thực là câu hỏi nghiệp vụ–kỹ thuật cần xác nhận; nguyên mẫu giúp học phản hồi/hành động có dễ hiểu, chưa thay bằng chứng không tạo tác vụ trùng.

### 5.7. Bản đồ luồng tương tác

```mermaid
flowchart TD
    A[Nhập hoặc sửa phiếu] --> B[Gửi theo ca thử]
    B --> C{Tiền nguyên dương?}
    C -->|Không| D[Lỗi tiền, chưa chọn cấp]
    D --> A
    C -->|Có| E[Kết quả xác minh được mô phỏng]
    E -->|Thiếu| F[Cần bổ sung, chưa chọn cấp]
    F --> G[Bổ sung và gửi lại cùng hồ sơ theo đề xuất]
    G --> B
    E -->|Đủ| H[Chọn cấp theo ngưỡng và minh họa trạng thái chờ]
    E -->|Chưa rõ hoặc lỗi| I[Trạng thái chưa rõ, chưa chọn cấp theo đề xuất]
    I --> J[Theo dõi hoặc hỗ trợ theo cơ chế cần xác nhận]
```

Sơ đồ là luồng khái niệm của nguyên mẫu, không phải BPMN/DMN thực thi hay bằng chứng tích hợp. Điểm E được mô phỏng; H không tạo việc thật. Điều đó phải nằm trong thẻ thử và chú thích bàn giao, không nhất thiết nhồi mọi thuật ngữ mô phỏng vào nhiệm vụ người dùng.

## 6. Chuẩn bị thử theo nhiệm vụ

### 6.1. Chọn người và câu hỏi phù hợp

Người tham gia nên là người dùng thực hoặc có khả năng sẽ làm công việc cần học, với các mức kinh nghiệm/điều kiện liên quan. Nếu chỉ có thành viên dự án để diễn tập, ghi đó là rà soát nội bộ, chưa là bằng chứng người dùng mục tiêu.

Đề xuất xem nhóm người nộp mới/đã quen, người trực tiếp xác minh và người xử lý theo vai nếu phạm vi câu hỏi cần. Không bắt mọi người thử mọi vai. Với thiết bị, cách nhập, bàn phím hoặc công nghệ hỗ trợ có ảnh hưởng tới nhiệm vụ, chọn dạng nguyên mẫu và điều kiện phù hợp; một tập hotspot không mô phỏng nhập liệu/focus thật thì chưa chứng minh thao tác đó dùng được.

Không có số người hoặc số vòng thử đảm bảo mọi vấn đề sẽ được tìm thấy. Chọn theo câu hỏi và mức khác biệt cần xem, ghi giới hạn mẫu, rồi bổ sung vòng phù hợp khi có câu hỏi mới. Không tự biến ví dụ sáu người trong bài thành chuẩn cỡ mẫu.

### 6.2. Viết nhiệm vụ có mục tiêu nhưng không chỉ đường

| Câu hỏi | Nhiệm vụ trung lập đề xuất | Tránh |
|---|---|---|
| Sửa tiền sai | “Bạn đang nộp một phiếu với dữ liệu tình huống này. Hãy thực hiện tới khi biết kết quả và việc cần làm tiếp.” Dữ liệu ca có tiền lẻ/âm được chuẩn bị rõ. | “Hãy bấm Sửa số tiền, bỏ phần lẻ rồi gửi.” |
| Hiểu bổ sung | “Phiếu P01 của bạn vừa có kết quả như trên. Hãy tiếp tục công việc với các tài liệu minh họa đã được chuẩn bị.” | “Bấm Bổ sung cho phiếu này, đừng tạo phiếu mới.” |
| Hiểu đủ điều kiện | “Bạn đã gửi phiếu và thấy trạng thái này. Bạn hiểu việc gì đã xảy ra và mình cần làm gì tiếp?” | “Đây là đang chờ, bạn thấy rõ là chưa duyệt xong đúng không?” |
| Chưa rõ kết quả gửi | “Sau thao tác gửi, bạn chưa nhận được kết quả rõ. Hãy làm điều bạn sẽ làm trong tình huống đó.” | “Bấm Theo dõi để tránh gửi trùng.” |
| Quay lại sửa | “Bạn nhận ra số tiền cần thay đổi trước khi hoàn tất. Hãy xử lý theo cách bạn chọn.” | hướng dẫn sẵn đường đúng hoặc tự làm thay |

Dữ liệu của nhiệm vụ có thể bao gồm kết quả xác minh giả lập cho người điều phối. Không cần người nộp biết trước nhánh nào đang được đánh giá hoặc tự đóng vai nguồn xác minh. Nếu cần chuyển cảnh do chức năng chưa dựng, nói/ghi rõ theo kịch bản để tránh người tham gia tưởng thao tác của họ đã tạo hiệu ứng thật.

GOV.UK mô tả thử usability có điều phối là quan sát người tham gia thực hiện nhiệm vụ, với mục tiêu rõ và chỉ dẫn không gợi sẵn đường giải. Bài tham khảo cách chuẩn bị/quan sát; thời lượng và quy trình cụ thể cần chọn theo bối cảnh. Xem [GOV.UK — Using moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing).

### 6.3. Dấu hiệu hoàn thành gắn câu hỏi

Đề xuất quan sát:

- người dùng tìm được nơi sửa dữ kiện sai và hiểu lý do, không nghĩ hệ thống đã tự làm tròn;
- hiểu tải tệp khác được xác minh đủ;
- nhận ra cần bổ sung/chưa vào cấp và tìm hành động cho cùng hồ sơ;
- gửi lại không phải tự tạo một ý định mới trong cách diễn đạt của thiết kế;
- hiểu trạng thái vào cấp khác duyệt xong/thanh toán;
- nhận biết đang gửi/chưa rõ kết quả và chọn đường phù hợp mà không phải người điều phối chỉ;
- dữ kiện sau sửa/quay lại được thể hiện nhất quán trong phạm vi nguyên mẫu.

Đây là tiêu chí quan sát tương tác đề xuất, không là chứng nhận backend đã thực thi đúng. Một người chọn đường khác dự kiến có thể vẫn đạt mục tiêu hoặc làm lộ lựa chọn tốt hơn; phân tích theo câu hỏi, không chấm người dùng bằng thuộc lòng đường tác giả nghĩ.

### 6.4. Diễn tập bộ thử trước phiên

Đề xuất kiểm tra nội bộ rằng phiên bản nguyên mẫu, dữ liệu, nút/nhánh và trạng thái đã đủ cho nhiệm vụ. Đảm bảo mỗi ca có điểm bắt đầu/kết thúc, có cách đặt lại và ghi phần người điều phối phải mô phỏng. Đây là chuẩn bị nghiên cứu, không phải báo đã test sản phẩm.

Nếu có hai phương án, giữ khác biệt và thứ tự trình bày rõ. Người đã học đường ở bản trước có thể làm nhanh ở bản sau; cần xem hiệu ứng đó khi diễn giải. Một thử nhỏ không được gọi là A/B có ý nghĩa thống kê nếu thiết kế và dữ liệu chưa hỗ trợ kết luận đó.

Không để thành viên chỉ xem nguyên mẫu trong phòng rồi báo “người dùng đã xác nhận”. Giữ vai trò của mỗi nguồn bằng chứng và mục tiêu buổi thử.
## 7. Quan sát, diễn giải và chọn việc sửa

### 7.1. Người điều phối không làm thay nhiệm vụ

Giới thiệu mục đích thử thiết kế, không đánh giá người tham gia, và phần nào được mô phỏng. Với ghi hình/ghi âm hoặc thông tin nhận diện, dùng cách thông tin/đồng ý và lưu theo phạm vi thực tế của hoạt động; ví dụ học tập này chỉ dùng dữ liệu giả lập. Không cần dữ liệu khách hàng hoặc giao dịch thật để đi qua các ca minh họa.

Đưa nhiệm vụ bằng lời trung lập, để người tham gia tự thao tác và có thể nói điều họ đang hiểu. Nếu hỏi thêm, hỏi về quan sát cụ thể: “Anh/chị đang mong thấy điều gì ở đây?”, “Điều gì khiến anh/chị chọn cách đó?”. Đừng biến câu hỏi thành lời gợi ý “bấm nút bên phải”.

Có thể trợ giúp khi cần để tiếp tục học các phần sau, nhưng ghi thời điểm/nội dung và nhiệm vụ từ đó là có hỗ trợ. Nếu nguyên mẫu thiếu nhánh, ghi giới hạn nguyên mẫu và cách chuyển cảnh. Người quan sát không chen hướng dẫn khiến mỗi người được thử theo một điều kiện khác mà không có dấu vết.

### 7.2. Nhật ký quan sát đề xuất

```text
sessionId, taskId, prototypeId@version:
nhóm/kinh nghiệm liên quan và điều kiện thử:
trạng thái/dữ liệu ban đầu và phần mô phỏng:
thao tác, lời nói hoặc dấu hiệu cụ thể:
kết quả nhiệm vụ và mức hỗ trợ:
lỗi nguyên mẫu hoặc khác kịch bản:
diễn giải có thể, mức chắc chắn và câu hỏi:
ảnh hưởng tới nhiệm vụ/quy tắc:
đề xuất sửa/thử thêm, liên kết yêu cầu/ca và người nhận:
```

Ghi “bấm Tạo phiếu mới sau khi đọc Cần bổ sung” cụ thể hơn “người dùng lúng túng”. Ghi “nói tưởng đã được duyệt” khác với tự suy họ hiểu sai chỉ vì dừng thao tác. Có thể hỏi lại sau quan sát để biết cách hiểu, đồng thời giữ nguyên dữ kiện ban đầu.

Một trường hợp tìm đúng nút nhưng hiểu sai trạng thái chưa chắc đạt mục tiêu. Một đường khác tác giả dự đoán nhưng vẫn hoàn thành đúng nhiệm vụ có thể là thông tin cần xem, không tự là thất bại. Tách hành vi quan sát khỏi nhận xét thẩm mỹ/ý thích.

### 7.3. Ví dụ kết quả hoàn toàn giả lập

Giả lập sáu người làm cùng một nhiệm vụ bổ sung trên P-FLOW@1: bốn tự tìm đúng hồ sơ và gửi lại; hai cần gợi ý. Đây **không phải nghiên cứu đã diễn ra**, không là cỡ mẫu chuẩn và không cung cấp tỷ lệ thành công cho toàn bộ người dùng.

Bảng phát hiện minh họa:

| Quan sát giả lập | Diễn giải cần xem | Hướng sửa/thử đề xuất | Giới hạn |
|---|---|---|---|
| một người chọn tạo phiếu khác vì không thấy hành động gắn P01 | vị trí/nhãn hành động có thể không giúp nhận ra cùng hồ sơ | làm rõ quan hệ P01/lần nộp và thử lại nhiệm vụ | chưa chứng minh hệ thống thật đã tạo trùng |
| một người hỏi đã được duyệt chưa sau khi thấy đã chuyển cấp | nhãn kết quả có thể bị hiểu là kết thúc phê duyệt | thử nội dung trạng thái và việc tiếp theo | không đổi quy tắc cấp để giải quyết câu chữ |
| khi quay lại, prototype hiện số tiền cũ do chưa lưu trạng thái thử | lỗi/giới hạn của nguyên mẫu | sửa nguyên mẫu hoặc điều chỉnh cách mô phỏng, giữ ghi nhận phiên | không tính như bằng chứng backend mất dữ liệu |
| có người muốn biết thiếu chính xác tài liệu nào | nội dung minh họa còn quá chung cho nhiệm vụ | dùng phản hồi/danh mục đủ nghĩa đã được xác nhận hoặc dữ liệu giả lập rõ | chưa tự đặt danh mục chứng từ thật |

Không báo “hệ thống tuân thủ 100%” từ bốn người tự hoàn thành, cũng không gọi hai người cần gợi ý là “không biết dùng”. Kết quả mô tả thiết kế/nhiệm vụ/điều kiện và phần cần học. Nếu không có đủ dữ kiện để giải thích, giữ giả thuyết và chọn cách kiểm tra thay vì sửa theo trực giác duy nhất.

### 7.4. Ưu tiên sửa theo tác động tới nhiệm vụ và điều kiện

Đề xuất xem vấn đề khiến người dùng không hoàn thành, hiểu sai trạng thái hoặc tạo ý định mới ngoài mong muốn trước các khác biệt thẩm mỹ ít ảnh hưởng. Mức độ phổ biến trong mẫu là một dữ kiện, chưa là tần suất toàn tập. Một quan sát ít gặp vẫn có thể quan trọng nếu khiến hành vi trái quy tắc.

Các lỗi quy tắc rõ như đúng 20 triệu đưa trưởng bộ phận, tiền lẻ được làm tròn hoặc thiếu chứng từ đi cấp phải sửa theo nguồn. Không cho người dùng biểu quyết một ngưỡng khác qua mức thích thiết kế. Nếu muốn đổi chính sách, cần nguồn/quyền tương ứng; bài không cung cấp quyền đó.

Mỗi sửa đổi cần ghi giả thuyết tại sao nó giúp nhiệm vụ và cách xem lại. Có thể không xây một tính năng nếu nguyên nhân là dữ kiện hoặc trách nhiệm chưa rõ; không phải mọi phát hiện đều giải bằng thêm màn hình/nút.

## 8. Nối nguyên mẫu với yêu cầu, thiết kế và kiểm chứng

### 8.1. Ma trận liên kết đề xuất

| Quy tắc/giả thuyết | Màn hình/trạng thái | Điều học qua thử tương tác | Bằng chứng còn cần ở sản phẩm |
|---|---|---|---|
| Tiền nguyên dương trước | WF-01/WF-02 | người dùng nhận biết lỗi và sửa đúng chỗ | hợp đồng/logic qua kênh, không làm tròn hoặc chọn cấp từ tiền sai |
| Thiếu chứng từ trước cấp | WF-03 và trạng thái xác minh | hiểu cần bổ sung/chưa tới cấp, gửi lại đúng hồ sơ | nguồn đủ nghĩa, thứ tự, cấp/tác vụ không được tạo khi thiếu |
| Đúng ngưỡng khi đủ | WF-04 | hiểu đang chờ cấp nào, chưa duyệt xong | 19999999/20000000/20000001 với FULL, tác vụ/người nhận phù hợp |
| Upload khác FULL | WF-01/trạng thái xác minh | người dùng không hiểu tải lên là đã được chấp nhận đủ | cơ chế xác minh, danh mục, lỗi/UNKNOWN và nguồn/trách nhiệm |
| Gửi lại cùng ý định | trạng thái đang gửi/chưa rõ/kết quả đã có | hiểu lựa chọn tiếp theo, không bị buộc tạo mới | định danh/hợp đồng, lưu kết quả, tác động không lặp, đối soát |
| Mốc/trạng thái rõ | theo dõi phiếu | người dùng hiểu việc còn chờ và việc mình phải làm | log/mốc/tập/cấp lần đầu và phép tính đối soát được |

Mã/nhãn là đề xuất, không bắt mọi thiết kế có đúng bốn màn hình. Giữ nguồn quy tắc và tiêu chí độc lập với prototype. Nếu prototype làm sai nguồn, sửa prototype và các phần liên quan; đừng sửa expected theo đường bấm đang có để mọi ca đạt.

### 8.2. Bộ ca chức năng nền để cùng đối chiếu

Dù đang học tương tác, BA/thiết kế/QA có thể cùng giữ bảng expected:

| Dữ kiện | Expected theo dữ kiện bài hoặc đề xuất gắn nhãn |
|---|---|
| 0/FULL hoặc -100/MISSING | sai tiền, chưa cấp; tiền được xử lý trước |
| 12500000.50/FULL | tiền không nguyên đồng, không làm tròn, chưa cấp |
| thiếu giá trị tiền | xử lý thiếu/không hợp lệ theo hợp đồng, chưa cấp; mã/kiểu cần xác nhận |
| 12000000/MISSING hoặc 20000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt |
| 19999999/FULL | trưởng bộ phận |
| 20000000/FULL hoặc 20000001/FULL | giám đốc |
| 12000000/UNKNOWN | theo đề xuất giữ để xác minh, chưa cấp; chuẩn cụ thể cần xác nhận |

Đây là ca thiết kế, chưa là báo cáo đã chạy. Một prototype gán sẵn trang đúng chỉ minh họa được expected; nó chưa chứng minh phần mềm tự tính từ dữ liệu. Nếu thử logic của nguyên mẫu, ghi đó là logic nguyên mẫu, chưa tự mở rộng thành logic production.

### 8.3. Bàn giao kết quả có giới hạn

Một bộ bàn giao **đề xuất** gồm:

- câu hỏi và nhu cầu, nguồn/ràng buộc, phần chưa rõ;
- prototype@version, luồng/trạng thái/dữ liệu và phần mô phỏng;
- nhiệm vụ, nhóm/điều kiện thử, quan sát và mức hỗ trợ;
- phát hiện, giả thuyết, quyết định sửa/giữ/thử thêm và người nhận;
- liên kết yêu cầu, mô hình, hợp đồng, nội dung và ca bị ảnh hưởng;
- phần sản phẩm còn phải chứng minh trước dùng thật.

Không bàn giao chỉ một liên kết nguyên mẫu “mới nhất” không có phiên bản. Giữ bản đã thử để hiểu quan sát, nêu khác biệt của bản sửa. Một prototype có người dùng làm được có thể cần viết lại/chọn thiết kế kỹ thuật khác để đáp ứng chất lượng của sử dụng thật; không sao chép thành luồng thật chỉ vì nó bấm được.

Kết luận chọn thiết kế trong quyền khác việc cho phép áp dụng. Sửa nội dung/liên kết thường lệ trong quyền đã giao có thể tiếp tục, không tự tạo vòng xin phép từng chữ; đổi chính sách/phạm vi ngoài quyền phải có người quyết định tương ứng. Ngưỡng 20 triệu của phiếu không tự là ngưỡng quyền quyết định thay đổi sản phẩm.

## 9. Phân biệt số đo thử tương tác với số đo vận hành

### 9.1. Thời gian nhiệm vụ trên prototype không là chờ cấp duyệt

Có thể ghi thời gian người tham gia tìm hành động hoặc hoàn thành nhiệm vụ, nếu điều kiện/định nghĩa đủ rõ và giúp trả lời câu hỏi. Nhưng thời gian chờ màn hình do người điều phối chuyển cảnh không là độ trễ nguồn, thời gian hàng đợi hay thời gian phê duyệt thực.

Với công việc thật, định nghĩa **đề xuất**:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu sau tiền/chứng từ đạt; bắt đầu xử lý khác phê duyệt xong. Nếu đo tiếp nhận/xác minh/bổ sung cần mốc/chỉ số riêng, được chủ sở hữu xác nhận.

Ví dụ độc lập **giả lập**, cùng ngày/múi giờ: W1 vào 08:00/bắt đầu 08:30 có chờ đã kết thúc 30 phút. W2 vào 08:10/còn mở đã xác nhận tại 11:00 có tuổi mở 170 phút, chưa có chờ đã kết thúc. Thiếu mốc và trạng thái chưa rõ cần xác minh, không tự coi còn mở hoặc chờ 0.

Không trộn 170 với 30 như cùng đại lượng. Prototype có thể thử cách người dùng hiểu cách trình bày các trạng thái này; dữ liệu gán sẵn chưa chứng minh hệ thống giữ/tính mốc đúng.

### 9.2. Sai cấp lần đầu cần dữ kiện và log thực

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp ngay lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Sửa sau không xóa lần đầu. Đổi dữ kiện hợp lệ cần lịch sử để phân biệt với lỗi. Phiếu sai tiền/thiếu chứng từ vẫn chọn cấp là vi phạm tiếp nhận riêng phải báo nếu có dù ngoài mẫu số này. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự 0%.

Tập **hoàn toàn giả lập**, độc lập với sáu người thử prototype: 30 phiếu đủ điều kiện, 28 có log cấp lần đầu, trong đó 27 đúng/1 sai; 2 thiếu log chưa biết cấp thực.

```text
Sai cấp quan sát được = 1/28 × 100% ≈ 3.57%
Bao phủ log = 28/30 × 100% ≈ 93.33%
Tỷ lệ sai cấp toàn 30 = chưa xác định từ dữ liệu này
```

Không dùng 1/30 như hai phiếu thiếu đều đúng. 93.33% là kết quả phép tính, không là ngưỡng chấp nhận. Một ca sai và hai log thiếu cần đối soát, xác định nguyên nhân/phần ảnh hưởng và xử lý; nhiều ca khác đúng không bù vi phạm bắt buộc. Không lấy nhãn giám đốc được gán sẵn trong prototype làm log cấp thực.

### 9.3. Kết luận cải thiện và phạm vi suy rộng

Sáu người thử với bốn tự hoàn thành chưa là tỷ lệ cho toàn tổ chức. Một bản sau làm nhanh hơn có thể do người tham gia đã học, nhiệm vụ khác hoặc người điều phối hỗ trợ khác. Muốn kết luận cải thiện cần thiết kế/đường cơ sở phù hợp và định nghĩa nhất quán; muốn nói giảm chờ/sai cấp thật còn phải xem lưu lượng, loại phiếu, nhân sự, hỗ trợ cùng dữ liệu vận hành.

Trước khi đủ, báo điều quan sát trong phạm vi, mức hỗ trợ, phần mô phỏng, giới hạn và bước tiếp. Không dùng một con số đẹp để nói backend đúng, mọi người dùng đều hiểu hoặc được mở mọi kênh/đơn vị.

## 10. Chọn luồng thử trong các ca độc lập

Các ca dưới đây độc lập với P-FLOW và với nhau. Các cách dựng màn hình/nhiệm vụ là **đề xuất giả lập**, không thực hiện giao dịch hoặc lựa chọn thật.

### 10.1. Hoàn tiền: người dùng hiểu gửi lại nhưng tiền vẫn cần kiểm chứng riêng

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Expected là tổng hoàn `500000`, còn `400000`; gửi lại không tạo lần hoàn thứ ba.

Nguyên mẫu có thể thử người dùng hiểu đã hoàn, đang chưa rõ kết quả và lấy lại kết quả của cùng ý định ra sao. Dùng kịch bản mất phản hồi để quan sát họ có bị đẩy tới tạo một yêu cầu mới không. Làm rõ mã/nội dung/phạm vi nhận diện; cùng số tiền chưa đủ chứng minh trùng, cùng mã khác nội dung cần hành vi được xác nhận.

Màn hình giữ số dư 400000 không chứng minh nguồn tiền chỉ ghi một lần. Trước mở kênh có gửi lại, cần bằng chứng giao dịch/kết quả/số dư và chống tác động lặp. Có thể hoãn tra cứu/cảnh báo nâng cao nếu vận hành tối thiểu đủ; không để chống hoàn trùng sang sau. Đây là phân tích học tập, không hoàn tiền thật.

### 10.2. Fit-Gap: hai CRM, prototype trả lời một phần câu hỏi

So sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Có thể thử cùng nhiệm vụ/tiêu chí và nội dung để học cách người dùng thực hiện một hành trình, giữ khác biệt/phiên bản và thứ tự thử. Một prototype do nhóm dựng chưa chứng minh sản phẩm đó thực sự hỗ trợ chức năng/tích hợp.

Cần nguồn nhu cầu, bằng chứng fit/gap, cấu hình/mở rộng/chi phí tương ứng. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một hành trình chưa chứng minh toàn bộ CRM. Hai phương án này độc lập với ba hồ sơ nhà cung cấp bên dưới.

### 10.3. Nhà cung cấp: màn hình điểm không bỏ điều kiện

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Nguyên mẫu có thể thử người xét hiểu lý do chưa đủ, nhìn được nguồn và tập được chấm hay không. Chỉ NCC-1/NCC-3 vào chấm của lần xét này; điểm/giá không bù điều kiện. Chưa có điểm/trọng số nên chưa xếp hai bên đó.

Màn hình “đủ” được gán sẵn không chứng minh hồ sơ thực đã đủ. Cần bằng chứng/nguồn/người xác nhận/lần xét; nếu cho phép bổ sung/xét lại, giữ lịch sử. Chưa chứng minh một lần không nghĩa mãi mãi không thể đáp ứng.

### 10.4. API giao hàng: thử cách hiểu lịch sử khác kiểm chứng luồng sự kiện

Đối soát theo mã vận đơn và mã sự kiện khi sự kiện sai thứ tự, trùng hoặc thất lạc. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`; đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Nguyên mẫu có thể thử người vận hành phân biệt lịch sử nhận, trạng thái hiện tại, trùng và điều đang chờ đối soát; không tự cập nhật lùi vì E2 cũ nhận sau E3. Cần nguồn/ngữ nghĩa/thứ tự từ hợp đồng, không suy từ tên mã hoặc mạng nhận.

Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần tập kỳ vọng và thời hạn đối soát được thỏa thuận. Sau chuỗi E2 đã đến; mã rỗng trong bản nhận khác sự kiện không đến. Cùng khóa khác nội dung cần xử lý xung đột. Một màn hình timeline đúng hoặc người vận hành hiểu nhãn chưa chứng minh API ngăn tác động lặp hoặc mọi nguồn đã được kiểm tra.
## 11. Bài tập thực hành

Làm các đề trước khi đọc mục 12. Các cấu hình, nhiệm vụ và quan sát bổ sung tiếp tục là giả lập. Không có yêu cầu tạo giao dịch thật, mở một luồng sản xuất hoặc thu dữ liệu khách hàng.

### Bài 1 — Chọn nguyên mẫu theo câu hỏi

Dùng ba câu hỏi độc lập:

1. Người nộp có hiểu phiếu cần bổ sung chưa được chọn cấp không?
2. Khi nhập tiền lẻ, người nộp có tìm được nơi sửa và hiểu hệ thống không làm tròn không?
3. API có thực sự không tạo tác vụ duyệt cho 20000000/MISSING không?

Với từng câu, chọn wireframe/nguyên mẫu giấy/bấm/logic thử hoặc kiểm chứng sản phẩm phù hợp và giải thích. Ghi phần nào thật/mô phỏng, dữ liệu cần và kết luận chưa được phép. Nêu vì sao cùng một bản rất đẹp không tự trả lời được cả ba.

### Bài 2 — Dựng luồng gồm cả trạng thái không thuận lợi

Dùng dữ kiện mục 4.1, thiết kế tối thiểu các trạng thái/màn hình cho nhập, sai tiền, đang xác minh, bổ sung/gửi lại, đủ điều kiện vào cấp và chưa rõ kết quả gửi. Có thể dùng khung chữ, bảng hoặc sơ đồ trong bài làm, không bắt dùng một công cụ cụ thể.

Với mỗi trạng thái, ghi dữ kiện vào, thông tin người dùng thấy, hành động được làm, dữ liệu/định danh giữ hoặc đổi, trạng thái sau và phần cần nguồn xác nhận. Bắt buộc phân biệt upload với FULL và vào cấp với duyệt xong. Nêu cách luồng giữ tiền → chứng từ → cấp khi gửi lại có dữ kiện mới.

### Bài 3 — Viết nhiệm vụ không chỉ đường

Nhóm đang định đưa hướng dẫn:

> “Hãy bấm Bổ sung cho phiếu này, tải tài liệu B rồi quay lại xem trạng thái để không tạo phiếu mới. Sau khi thấy giám đốc, hãy nói rằng phiếu chỉ mới chờ duyệt.”

Viết lại thành hai nhiệm vụ trung lập theo mục tiêu người dùng. Nêu câu hỏi nghiên cứu, dữ liệu/trạng thái ban đầu, điều quan sát và dấu hiệu hoàn thành. Ghi cách xử lý khi người tham gia mắc kẹt hoặc nguyên mẫu chưa dựng một nhánh mà không biến hướng dẫn thành thành công tự phục vụ.

### Bài 4 — Phân tích một vòng thử giả lập

Có sáu người làm cùng nhiệm vụ trên P-FLOW@1: bốn tự tìm đúng hồ sơ/gửi lại, hai cần gợi ý. Ngoài ra:

- một người tạo phiếu mới vì không thấy hành động gắn P01;
- một người hỏi đã duyệt xong chưa khi thấy đã chuyển cấp;
- khi quay lại, prototype hiện tiền cũ do chưa dựng lưu trạng thái;
- không có backend hoặc tác vụ thật.

Hãy tách quan sát, diễn giải/giả thuyết, giới hạn nguyên mẫu và quyết định sửa/thử tiếp. Viết kết luận có giới hạn; phản bác câu “đã xác nhận hệ thống không tạo trùng và mọi người dùng đều hiểu”. Nêu cách giữ prototype@version/nhiệm vụ/mức hỗ trợ và lý do không biến sáu người thành chuẩn cỡ mẫu hoặc tỷ lệ toàn tập.

### Bài 5 — Nối thiết kế với chuẩn và phép đo

Lập ma trận ngắn cho các ca `-100/MISSING`, `12500000.50/FULL`, `20000000/MISSING`, `20000000/FULL`, `12000000/UNKNOWN`. Mỗi dòng có nguồn/expected hoặc phần cần xác nhận, trạng thái prototype, điều học về tương tác và bằng chứng sản phẩm còn cần.

Ví dụ vận hành riêng cùng ngày/múi giờ: W1 vào 08:00/bắt đầu 08:30, W2 vào 08:10/còn chờ đã xác nhận tại 11:00, W3 thiếu cả mốc bắt đầu lẫn trạng thái. Tập độc lập khác có 30 phiếu đủ điều kiện, 28 đủ log cấp lần đầu, 27 đúng/1 sai, 2 thiếu log chưa biết cấp thực.

Tính các đại lượng phù hợp, nêu phần chưa biết và giải thích vì sao không lấy thời gian điều phối prototype hoặc trạng thái gán sẵn làm log vận hành. Không dùng phần trăm thấp hoặc nhiều ca khác đúng để chấp nhận vi phạm bắt buộc.

### Bài 6 — Chọn nhiệm vụ và giới hạn ở bốn ca độc lập

| Ca | Dữ kiện | Nhiệm vụ |
|---|---|---|
| Hoàn tiền | đơn 900000, hoàn 300000/200000, yêu cầu thứ hai gửi trùng | chọn một câu hỏi tương tác về mất phản hồi/gửi lại, giữ kết quả và nêu bằng chứng tiền còn cần |
| Fit-Gap | hai CRM, chưa có dữ liệu đáp ứng/chi phí | chọn cùng hành trình/tiêu chí để học một phần cách sử dụng, nêu điều prototype không chứng minh |
| Nhà cung cấp | ba hồ sơ riêng, giả lập hai đủ bằng chứng/một chưa chứng minh | thử cách người xét hiểu điều kiện/lý do/tập chấm, nêu phần không được điểm bù |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | thử cách hiểu timeline/trùng/muộn, nêu dữ kiện/đối soát cần trước báo mất |

Với từng ca, viết một nhiệm vụ trung lập, trạng thái được mô phỏng, quan sát, giới hạn kết luận và bước tiếp. Giữ hai CRM độc lập với ba hồ sơ nhà cung cấp.

## 12. Tự đối chiếu

### Bài 1

Câu 1 có thể bắt đầu bằng wireframe/giấy/bấm với nội dung và trạng thái đủ nghĩa; cho người dùng thực hiện nhiệm vụ, không chỉ đọc nhãn rồi hỏi có hiểu. Nó hỗ trợ kết luận về cách hiểu/đường đi trong điều kiện thử, chưa chứng minh backend.

Câu 2 cần thao tác sửa dữ liệu và phản hồi phù hợp: nguyên mẫu có logic thử hoặc kịch bản giấy được điều phối nhất quán có thể giúp học; ghi rõ phản hồi do mô phỏng hay tính từ đầu vào. Hotspot luôn tới trang thành công không kiểm tra được quan hệ dữ liệu–phản hồi. Số tiền phải được sửa về giá trị đúng của tình huống, không tự làm tròn để hợp thức.

Câu 3 cần kiểm chứng sản phẩm/tích hợp qua API, dữ kiện, kết quả, tác vụ và log theo khóa/điều kiện quan sát. Một nguyên mẫu minh họa “không tạo việc” chỉ mô tả expected. Nếu bất đồng bộ, cần điều kiện/thời hạn đối soát theo hợp đồng, không tự nhìn ngay rồi kết luận. Bản đẹp hoặc có người bấm được không thay bằng chứng đó.

### Bài 2

Một lời giải phù hợp có thể dùng WF-01–WF-04 và trạng thái đang gửi/chưa rõ ở mục 5, hoặc ít/nhiều màn hình khác. Cần giữ:

- tiền nguyên dương trước; sai tiền chưa tới cấp, không làm tròn;
- tải tệp khác đã xác minh đủ, danh mục/nguồn và người xác minh chưa tự có từ nút upload;
- tiền hợp lệ thiếu chứng từ có hướng bổ sung, chưa cấp/tác vụ duyệt;
- gửi lại có liên kết/lịch sử theo cơ chế cần xác nhận, đánh giá tiền mới rồi chứng từ rồi cấp;
- đủ điều kiện dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc; trạng thái này chưa là duyệt xong/thanh toán;
- chưa rõ kết quả gửi/lỗi nguồn có thông tin và bước tiếp thích hợp, chưa tự gọi thất bại/đủ;
- thao tác quay lại/sửa không dùng dữ kiện cũ một cách ngầm định.

Tên trạng thái, nút, mã hồ sơ, trách nhiệm, cơ chế định danh và nhánh UNKNOWN/lỗi là đề xuất cần nguồn xác nhận. Một mô hình khái niệm không tự là BPMN/DMN thực thi. Có thể minh họa một phần bằng dữ liệu gán sẵn, nhưng phải nói rõ phần không được kiểm tra tự động/thực.

### Bài 3

Hai nhiệm vụ có thể là:

> “Phiếu P01 của bạn vừa có kết quả như trên. Với các tài liệu minh họa được cung cấp, hãy tiếp tục công việc như bạn sẽ làm.”
>
> “Bạn đã gửi phiếu và thấy trạng thái hiện tại. Bạn hiểu việc gì đã xảy ra, ai/việc gì đang chờ và bạn cần làm gì tiếp?”

Câu thứ nhất quan sát nhận ra cần bổ sung, tìm đúng hồ sơ, hành động và gửi lại; câu thứ hai quan sát cách hiểu vào cấp khác hoàn tất. Dữ liệu/kết quả xác minh giả lập chuẩn bị cho điều phối, không chỉ đường bấm hoặc yêu cầu người dùng lặp lại đáp án đúng.

Nếu mắc kẹt, có thể hỏi trung lập hoặc trợ giúp để học phần tiếp theo nhưng ghi nội dung/thời điểm và kết quả có hỗ trợ. Nếu nhánh chưa dựng, ghi giới hạn nguyên mẫu/chuyển cảnh theo kịch bản, không tính như bằng chứng backend lỗi hoặc tự phục vụ đã thành công. Cần trạng thái bắt đầu, phiên bản, nhóm/điều kiện và mục tiêu quan sát rõ.

### Bài 4

Bốn tự hoàn thành/hai cần gợi ý mô tả tập nhiệm vụ của vòng giả lập này, chưa là tỷ lệ cho toàn bộ người dùng. Ghi người tạo mới/hiểu đã duyệt như hành vi/lời nói cụ thể, rồi đặt giả thuyết về nhãn/vị trí/nội dung; chưa tự kết luận nguyên nhân duy nhất. Tiền cũ khi quay lại là giới hạn/lỗi nguyên mẫu đã biết trong dữ kiện, cần sửa cách dựng và giữ ghi nhận, không thành bằng chứng backend mất dữ liệu.

Có thể ưu tiên làm rõ quan hệ cùng P01 và trạng thái chưa duyệt xong, thử lại nhiệm vụ, đồng thời sửa nguyên mẫu lưu trạng thái để tránh gây nhiễu. Không đổi ngưỡng hoặc bỏ chứng từ theo mức thích. Lưu bản đã thử, khác biệt bản sửa, nhiệm vụ, dữ liệu, mức hỗ trợ và phần mô phỏng.

Kết luận phù hợp nêu phạm vi/nhóm/nhiệm vụ, hai người còn cần hỗ trợ và các câu hỏi/sửa tiếp. Không có backend/tác vụ thật nên chưa chứng minh chống trùng, nguồn FULL, quyền/người nhận hoặc thời gian chờ. Sáu người là con số giả lập, không bảo đảm đủ mọi nhóm hoặc cỡ mẫu thống kê; bản sau nhanh hơn còn có thể do đã học hoặc điều phối khác.

### Bài 5

| Ca | Chuẩn/trạng thái và điều còn cần |
|---|---|
| -100/MISSING | sai tiền trước, chưa cấp; prototype thử hiểu/sửa phản hồi, sản phẩm cần thứ tự/loại kết quả và tác động không đi cấp |
| 12500000.50/FULL | không nguyên đồng, không làm tròn, chưa cấp; thử nhận biết/sửa, sản phẩm kiểm hợp đồng/logic qua kênh |
| 20000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt; thử hiểu trạng thái/gửi lại, sản phẩm cần nguồn và quan sát tác vụ |
| 20000000/FULL | giám đốc khi đủ nghĩa; thử hiểu đang chờ chưa kết thúc, sản phẩm cần biên/adapter/tác vụ/người nhận/log |
| 12000000/UNKNOWN | theo đề xuất giữ để xác minh, chưa cấp; chuẩn cụ thể cần xác nhận, không tự FULL; thử phản hồi/việc tiếp khác với chứng minh cơ chế thật |

W1 chờ đã kết thúc 30 phút; W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc; W3 chưa rõ, cần xác minh. Không điền 0 hoặc trộn tuổi mở với chờ đã kết thúc. Mốc cấp duyệt bắt đầu sau tiền/chứng từ đạt, bắt đầu xử lý khác phê duyệt xong, đoạn chờ khác cần chỉ số riêng.

Sai cấp quan sát được `1/28×100%≈3.57%`; bao phủ log `28/30×100%≈93.33%`. Tỷ lệ toàn 30 chưa xác định vì hai phiếu thiếu log; không dùng 1/30 như đều đúng. Mẫu số 0 là chưa có dữ liệu phù hợp. Sửa sau không xóa sai đầu, đổi dữ kiện hợp lệ cần lịch sử; vi phạm tiếp nhận nếu có báo riêng. 93.33% là kết quả phép tính, không là ngưỡng chấp nhận.

Dữ liệu gán sẵn/time người điều phối chuyển màn hình không là mốc/cấp thực. Cần log nguồn, dữ kiện/bản/kênh, khóa/truy vấn và actual đối soát. Một ca sai/hai log thiếu cần xác minh phần ảnh hưởng và xử lý, không tự cho phép sai hoặc kết luận nguyên nhân. Prototype/thử nhỏ chưa chứng minh giảm chờ hoặc mọi phạm vi sẵn sàng.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | nhiệm vụ có thể đặt cảnh chưa nhận phản hồi và để người dùng chọn việc tiếp, quan sát hiểu cùng ý định/kết quả. Mô phỏng số dư 400000 sau tổng hoàn 500000; gửi lại không thêm lần ba. Cần định danh/nội dung/nguồn giao dịch và bằng chứng một lần ghi tiền, không chỉ màn hình. Có thể hoãn tra cứu nâng cao nếu tối thiểu đủ, không bỏ chống hoàn trùng khi mở kênh có replay. |
| Fit-Gap | nhiệm vụ cùng nhu cầu/hành trình và tiêu chí trên hai CRM, giữ phiên bản/cấu hình/thứ tự thử. Prototype do nhóm dựng chưa chứng minh sản phẩm thực đáp ứng hoặc chi phí gap. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng, một hành trình chưa là toàn bộ CRM. |
| Nhà cung cấp | nhiệm vụ để người xét nhận ra hồ sơ nào được vào chấm và lý do; giả lập hai đủ/một chưa chứng minh. Trạng thái gán sẵn chưa chứng minh hồ sơ thực; cần nguồn/bằng chứng/lần xét/người xác nhận. Điểm/giá không bù điều kiện, chưa có điểm/trọng số thì chưa xếp hai bên còn lại. |
| API giao hàng | nhiệm vụ đọc WB001 và nêu việc cần theo dõi/đối soát, không gợi sẵn trùng/muộn. 4 lần nhận/3 khóa, E3 trùng/E2 muộn theo giả định nguồn. Chưa thấy E2 ngay chưa đủ gọi mất; cần kỳ vọng/thời hạn, sau chuỗi E2 đã đến. Timeline gán sẵn chưa chứng minh API/tác động hoặc mọi nguồn; không suy thứ tự từ mạng, cùng khóa khác nội dung cần xử lý xung đột. |

## 13. Những lỗi làm nguyên mẫu cho kết luận quá mức

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Dựng đẹp trước khi biết câu hỏi | chọn mục tiêu/nhiệm vụ và độ chi tiết đủ để học |
| Một màn hình thay cho luồng/trạng thái | nối dữ kiện, hành động, phản hồi, bước sau và lịch sử |
| Hotspot thành công được coi logic đúng | ghi phần gán sẵn/mô phỏng, dùng kiểm chứng sản phẩm cho kết luận thực thi |
| Upload tự chuyển FULL | giữ nguồn/danh mục/xác minh, chưa chọn cấp trước đủ |
| Hướng dẫn chuẩn bị tệp bị hiểu đổi thứ tự nghiệp vụ | phân biệt nội dung trước gửi với đánh giá tiền → chứng từ → cấp khi tiếp nhận |
| Nhiệm vụ nói sẵn nút/đáp án | đặt mục tiêu trung lập, để người dùng thể hiện cách hiểu |
| Trợ giúp được tính như tự hoàn thành | ghi mức/thời điểm hỗ trợ và giới hạn kết quả |
| Lỗi nguyên mẫu thành lỗi người dùng/backend | tách quan sát thiết kế với nhánh chưa dựng hoặc mô phỏng sai |
| Hỏi thích thay quan sát làm việc | xem thao tác, cách hiểu, khó khăn và việc tiếp theo |
| Vào cấp được hiểu duyệt xong | thử nội dung/trạng thái, giữ nghĩa quy tắc và trách nhiệm |
| Nút bị khóa được coi đủ chống gửi trùng | xác minh định danh/kết quả/tác động ở backend/hợp đồng trước dùng thật |
| Mẫu nhỏ thành tỷ lệ toàn tập/A-B thống kê | ghi phạm vi, điều kiện, thứ tự học và mức chắc chắn |
| Thời gian chuyển cảnh thành chờ hệ thống | giữ số đo thử nhiệm vụ riêng với mốc vận hành |
| Prototype@latest thay lịch sử kết quả | giữ bản đã thử, nhiệm vụ, quan sát, quyết định và liên kết bản sửa |

Wireframe và nguyên mẫu hữu ích khi giúp nhóm quan sát người dùng hiểu và thực hiện một nhiệm vụ trong luồng cụ thể. BA nối điều học được với nguồn, trạng thái, yêu cầu và ca, đồng thời giữ rõ phần mô phỏng và bằng chứng sản phẩm còn cần để thiết kế không bị hiểu thành một kết quả vận hành đã được chứng minh.
