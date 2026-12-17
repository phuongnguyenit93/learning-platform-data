# Chốt yêu cầu và tiêu chí nghiệm thu ứng dụng quản lý công việc desktop

> **Trọng tâm bài học:** Chuyển nhu cầu quản lý công việc desktop thành phạm vi, quy tắc dữ liệu và tiêu chí có kết quả mong đợi xác định được từ cùng một bộ dữ kiện. **Nguyên tắc cốt lõi:** Truy vết mỗi hành vi đến quy tắc và bằng chứng phù hợp; duyệt đúng đặc tả trên giấy không đồng nghĩa với phần mềm đã lưu đúng, phản hồi nhanh hay sẵn sàng phát hành.

## Mục tiêu học tập

Sau khi học, người học có thể:

- Viết mục tiêu sản phẩm và phân biệt phần bắt buộc với phần ngoài phạm vi.
- Chốt từ điển dữ liệu, quy tắc chuyển trạng thái và định nghĩa quá hạn mà không phụ thuộc một widget cụ thể.
- Đổi các câu như “dễ dùng”, “lưu tốt”, “tìm nhanh” thành điều kiện có đầu vào và kết quả quan sát được.
- Lập bảng truy vết từ yêu cầu đến ca nghiệm thu, kể cả đầu vào sai và lỗi lưu.
- Phân biệt **đặc tả đã được duyệt bằng tài liệu** với **ứng dụng đã vượt qua kiểm thử thực thi**.

## 1. Bối cảnh và kiến thức đầu vào

Một màn hình có ô nhập và nút “Thêm” chưa phải là một yêu cầu đủ rõ. Người viết ứng dụng còn phải biết có cho phép hai công việc trùng tên không, “quá hạn” được tính theo ngày nào, đóng cửa sổ khi chưa lưu thì sao và điều gì chứng minh dữ liệu đã được lưu. Nếu các quyết định này chỉ xuất hiện lúc lập trình, người làm giao diện, người làm lưu trữ và người kiểm thử rất dễ xây dựng ba cách hiểu khác nhau.

Bài học thuộc chương **Dự án quản lý công việc desktop** của học phần phát triển ứng dụng Python. Trọng tâm là biến một nhu cầu nhỏ thành phạm vi, quy tắc dữ liệu và tiêu chí nghiệm thu có thể đối chiếu. Kiến thức về môi trường, phụ thuộc, cơ sở dữ liệu, kiểm thử và đóng gói sẽ phục vụ dự án về sau; không phải vì học phần có API, tác vụ nền, WSGI hoặc ASGI mà dự án desktop này phải bổ sung các thành phần đó.

**Giới hạn của bài:** toàn bộ sản phẩm, người dùng và công việc bên dưới đều hư cấu. Chỉ đọc đặc tả, xem mẫu giao diện tĩnh và suy luận trên bảng dữ liệu tổng hợp cục bộ. Không xây dựng hay chạy ứng dụng, không mở giao diện thật, không tạo cơ sở dữ liệu thật và không gọi dịch vụ bên ngoài. Các bước “nhấn”, “lưu”, “đóng/mở lại” trong ca nghiệm thu là mô tả hành vi mong đợi của sản phẩm tương lai, không phải yêu cầu thực thi trong bài này.

Nên biết trước các khái niệm chuỗi, ngày, bản ghi, CRUD và lưu trữ bền vững. Không cần biết viết giao diện để hoàn thành bài.

## 2. Tình huống và ranh giới sản phẩm

### 2.1. Bản mô tả một đoạn

**Sổ Việc Mây** là ứng dụng desktop hư cấu do nhóm học tập sở hữu, dành cho một người dùng tự quản lý danh sách việc cá nhân trên một máy. Người dùng cần thêm, sửa, chuyển trạng thái, tìm và xóa công việc; dữ liệu đã lưu phải còn nguyên khi kết thúc một phiên sử dụng bình thường rồi mở lại. Ứng dụng hoạt động cục bộ, không yêu cầu tài khoản hoặc kết nối mạng.

“Công việc” ở đây là một mục cần làm, chẳng hạn “Đọc chương Python”, không phải tiến trình hệ điều hành. Dự án không đọc danh sách tiến trình, không điều khiển máy khác và không tự động thực hiện nội dung ghi trong công việc.

Ba vai trò trong buổi duyệt đều là vai trò học tập:

| Vai trò | Điều cần chốt |
|---|---|
| Người đại diện nhu cầu | Phiên bản đầu giải quyết việc gì, chấp nhận bỏ tính năng nào |
| Người phát triển | Quy tắc đủ cụ thể để triển khai nhất quán bằng Python |
| Người nghiệm thu | Từ cùng một dữ liệu có thể xác định duy nhất kết quả đúng |

### 2.2. Phạm vi phiên bản đầu

| Có trong phạm vi bắt buộc | Ngoài phạm vi phiên bản đầu |
|---|---|
| Một danh sách công việc, một người dùng, một phiên ứng dụng tại một thời điểm | Cộng tác, nhiều tài khoản, phân quyền, đồng bộ nhiều máy |
| Thêm, sửa, xóa từng công việc; ba trạng thái; ba mức ưu tiên | Xóa hàng loạt, công việc con, kéo thả, việc lặp định kỳ |
| Hạn theo ngày, tìm theo tiêu đề, lọc trạng thái và quá hạn | Nhắc việc, email, thông báo đẩy, lịch ngoài, trợ lý AI |
| Lưu cục bộ; thông báo khi không đọc/ghi được | API mạng, máy chủ WSGI/ASGI, hàng đợi hay dịch vụ nền |
| Bản đặc tả nền tảng cho một gói desktop Windows 11 x64 | Cam kết tương thích mọi hệ điều hành hoặc kho ứng dụng |
| Tối đa 1.000 công việc đã lưu, tính cả việc hoàn tất | Tệp đính kèm, nhập/xuất, báo cáo, tự động sao lưu và phục hồi |

Không gọi phần bắt buộc là “có thể làm nếu còn thời gian”. Nếu muốn đưa một mục ngoài phạm vi vào phiên bản đầu, phải đổi đường cơ sở yêu cầu và cập nhật ca nghiệm thu trước.

### 2.3. Ràng buộc kỹ thuật và điều không nên suy diễn

Đường cơ sở minh họa chọn **Python 3.13**, giao diện **Tkinter/ttk** và lưu trữ **SQLite qua `sqlite3`**. Đây là quyết định của tình huống, không phải kết luận rằng mọi ứng dụng desktop Python đều phải dùng bộ công nghệ này. Tkinter là giao diện Python tiêu chuẩn tới Tcl/Tk; cần phân biệt phiên bản Python với phiên bản Tcl/Tk được sử dụng. [Tài liệu Python 3.13 về Tkinter](https://docs.python.org/3.13/library/tkinter.html) giải thích mối quan hệ này.

SQLite phù hợp với ranh giới cục bộ vì không đòi một tiến trình máy chủ riêng; Python cung cấp giao diện SQL qua `sqlite3`. Điều đó không tự chứng minh rằng một ứng dụng đã xử lý đúng lỗi ghi hoặc lưu bền vững. Các hành vi ấy vẫn phải được đặc tả và sau này kiểm chứng. [Tài liệu Python 3.13 về sqlite3](https://docs.python.org/3.13/library/sqlite3.html) là cơ sở kỹ thuật cho lựa chọn lưu trữ này.

Bài không chốt cấu trúc lớp, câu SQL, thư viện đóng gói hay số lượng luồng. Đó là quyết định thiết kế. Ràng buộc bắt buộc là sản phẩm tương lai đáp ứng các hành vi đã thống nhất, không truy cập mạng và không đụng đến dữ liệu thật trong ví dụ học tập.

## 3. Từ nhu cầu đến yêu cầu có thể kiểm chứng

Một yêu cầu tốt nên có: **mã định danh, chủ thể, điều kiện, hành vi, kết quả và phạm vi**. Tiêu chí nghiệm thu bổ sung một phép đối chiếu cụ thể cho yêu cầu đó.

| Cách nói chưa đủ rõ | Cách chốt trong dự án |
|---|---|
| “Thêm công việc dễ dàng” | Khi tiêu đề hợp lệ và lưu thành công, chỉ xuất hiện đúng một bản ghi mới có ID riêng |
| “Tìm được việc” | Tìm chuỗi con trong tiêu đề, không phân biệt hoa/thường, có phân biệt dấu; kết hợp bộ lọc bằng AND |
| “Không mất dữ liệu” | Sau lưu thành công và kết thúc phiên bình thường, các trường đã lưu còn nguyên khi đọc lại; có ca riêng cho lỗi lưu |
| “Ứng dụng nhanh” | Có ngưỡng thời gian, quy mô dữ liệu, máy tham chiếu và cách đo; chưa đo thì ghi “chưa kiểm chứng” |
| “Giao diện đẹp” | Có nhãn tiếng Việt, thông báo lỗi gần trường nhập và dấu hiệu chọn hàng không chỉ dựa vào màu |

Phân biệt bốn lớp:

1. **Mục tiêu:** người dùng theo dõi được việc của mình.
2. **Yêu cầu chức năng:** ứng dụng cho phép sửa một việc đã chọn.
3. **Quy tắc nghiệp vụ:** sửa không được làm đổi ID của việc đó.
4. **Tiêu chí nghiệm thu:** từ dữ liệu gốc, đổi tiêu đề của T002, lưu thành công thì chỉ T002 đổi tiêu đề, số bản ghi vẫn bằng 6.

Tiêu chí không nên mô tả chi tiết triển khai như “phải gọi đúng tên một hàm nội bộ”. Người nghiệm thu cần nhận biết kết quả đúng mà không buộc mọi thiết kế phải giống nhau.

### Sơ đồ từ nhu cầu đến hồ sơ có thể duyệt

```mermaid
flowchart TD
    A["Nhu cầu của sản phẩm hư cấu"] --> B["Chốt phạm vi và yêu cầu FR"]
    B --> C["Chốt quy tắc BR và dữ kiện S0, D"]
    C --> D["Vẽ prototype tĩnh và kết quả mong đợi"]
    D --> E["Viết ca AC và thước đo NFR"]
    E --> F["Đối chiếu truy vết hai chiều"]
    F --> G{"Đủ và nhất quán trên giấy?"}
    G -->|Chưa| B
    G -->|Có| H["Cửa A: hồ sơ sẵn sàng chuyển sang thiết kế"]
    H --> I["Cửa B: bằng chứng sản phẩm còn chưa có"]
```

Vòng quay lại B là sửa đặc tả khi gặp quy tắc mâu thuẫn hoặc ca không truy vết được, không phải tự thêm chức năng. Nút I nhắc ranh giới bằng chứng: bài này dừng ở tài liệu, không triển khai hay chạy kiểm thử.

## 4. Từ điển dữ liệu và các quyết định bắt buộc

### 4.1. Một công việc gồm những gì?

| Trường | Quy tắc đường cơ sở |
|---|---|
| `id` | Định danh duy nhất do ứng dụng cấp sau khi thêm thành công; không cho sửa, không tái sử dụng ID đã xóa. T001…T006 chỉ là ký hiệu cố định của bộ dữ liệu minh họa |
| `title` | Bắt buộc; loại khoảng trắng đầu/cuối; dài 1–120 mã Unicode sau chuẩn hóa theo quy tắc dưới đây; một dòng |
| `description` | Không bắt buộc; chuỗi rỗng nếu bỏ trống; tối đa 2.000 mã Unicode; cho phép xuống dòng; giữ nguyên khoảng trắng |
| `status` | Một trong `TODO`, `DOING`, `DONE`; nhãn lần lượt “Chưa làm”, “Đang làm”, “Hoàn tất”; mặc định `TODO` |
| `priority` | Một trong `LOW`, `MEDIUM`, `HIGH`; nhãn “Thấp”, “Vừa”, “Cao”; mặc định `MEDIUM` |
| `due_date` | Có thể không có; nếu có, là ngày lịch hợp lệ, nhập và hiển thị đúng dạng `YYYY-MM-DD`, năm từ 0001 đến 9999 |

**BR-01. Quy tắc chuỗi:** `title` được chuẩn hóa Unicode NFC rồi loại khoảng trắng đầu/cuối theo nghĩa của `str.strip()`. Độ dài đếm số mã Unicode, không đếm byte UTF-8 hoặc số ô hiển thị. `description` cũng chuẩn hóa NFC trước khi đếm; quy đổi cặp CRLF và CR thành LF, không tự loại khoảng trắng. Tiêu đề bị từ chối nếu bản nhập chứa tab hoặc ký tự ngắt dòng được `str.splitlines()` nhận biết, kể cả ở đầu/cuối; quy tắc này bao gồm CR, LF và các dấu phân cách dòng Unicode. Không âm thầm ghép nhiều dòng thành một dòng. Giới hạn này giúp ca biên có cách đếm rõ ràng. “Một ký tự nhìn thấy” có thể gồm nhiều mã Unicode, nên giao diện tương lai phải dùng cùng quy ước với kiểm tra dữ liệu.

Hai việc được phép trùng tiêu đề. ID, không phải tên hoặc vị trí trong bảng, quyết định bản ghi bị sửa/xóa. Việc có tiêu đề `Ôn Python` không tự trở thành cùng một việc với bản ghi khác mang tên đó.

**BR-02. Quy tắc ngày:** loại khoảng trắng đầu/cuối của ô ngày; rỗng nghĩa là không hạn. Ngoài ra chỉ nhận 10 ký tự gồm chữ số ASCII và dấu gạch ở vị trí quy định của `YYYY-MM-DD`, đồng thời ngày đó phải tồn tại. Chấp nhận hạn trong quá khứ. Không diễn giải `03/04/2026`, không chuyển sang ngày mai, không gắn giờ hoặc múi giờ cho hạn.

Khi triển khai về sau, cần kiểm tra cả **hình thức** lẫn **giá trị lịch**. `date.fromisoformat()` của Python 3.13 còn nhận một số dạng ISO 8601 khác, chẳng hạn dạng ngày viết liền; chỉ việc chuyển đổi thành công chưa đủ để thực hiện quy tắc nhập hẹp ở đây. [Tài liệu `date.fromisoformat()`](https://docs.python.org/3.13/library/datetime.html#datetime.date.fromisoformat) nêu rõ các dạng được hỗ trợ.

### 4.2. Trạng thái và quá hạn

**BR-03. Chuyển trạng thái:** mọi trạng thái đều được phép chuyển sang hai trạng thái còn lại. Có thể chuyển thẳng từ `TODO` sang `DONE`; mở lại việc `DONE` bằng cách chọn `TODO` hoặc `DOING`. Chọn lại trạng thái hiện tại không tạo bản ghi mới. Chuyển trạng thái không tự sửa hạn, ưu tiên hoặc mô tả.

| Từ / Đến | TODO | DOING | DONE |
|---|---|---|---|
| TODO | Không thay đổi | Cho phép | Cho phép |
| DOING | Cho phép | Không thay đổi | Cho phép |
| DONE | Cho phép | Cho phép | Không thay đổi |

**BR-04. Quá hạn** là thuộc tính suy ra, không phải trạng thái thứ tư:

```text
quá hạn = có hạn AND hạn < ngày đối chiếu AND trạng thái khác DONE
```

- Hạn đúng ngày đối chiếu chưa quá hạn.
- Không có hạn thì không quá hạn.
- Việc `DONE` không mang nhãn quá hạn, kể cả hạn đã qua.
- Mở lại việc đã hoàn tất có hạn trong quá khứ thì nó lại quá hạn.

Sản phẩm tương lai dùng ngày địa phương của máy tại lần tải hoặc làm mới danh sách. Phiên bản đầu không có bộ hẹn giờ đổi nhãn lúc nửa đêm; người dùng dùng “Làm mới” để tính lại. Tất cả ca tĩnh của bài khóa **ngày đối chiếu D = 2026-04-15**, không dùng ngày người đọc mở tài liệu và không đổi đồng hồ máy.

### 4.3. Tìm, lọc, sắp xếp

**BR-05. Tìm kiếm:** tìm chuỗi con trên `title`, không tìm trong mô tả. Chuẩn hóa từ khóa NFC, loại khoảng trắng đầu/cuối rồi so khớp không phân biệt hoa/thường bằng quy ước Unicode casefold. Vẫn phân biệt dấu, không có tìm gần đúng. Từ khóa rỗng không giới hạn kết quả. Casefold dùng cho so khớp không phân biệt hoa/thường, không phải quy tắc bỏ dấu. [Tài liệu `str.casefold()` và `str.strip()`](https://docs.python.org/3.13/library/stdtypes.html#str.casefold) mô tả hai phép xử lý chuỗi này.

**BR-06. Bộ lọc:** trạng thái chọn một trong “Tất cả”, `TODO`, `DOING`, `DONE`; cờ “Chỉ quá hạn” có giá trị bật/tắt. Từ khóa, bộ lọc trạng thái và cờ quá hạn kết hợp bằng **AND**. Vì thế `DONE` kết hợp “Chỉ quá hạn” có kết quả rỗng, không phải lỗi.

**BR-07. Thứ tự duy nhất:** mọi kết quả được xếp theo hạn tăng dần; việc không hạn ở cuối; nếu cùng hạn thì ưu tiên `HIGH` trước `MEDIUM` trước `LOW`; nếu vẫn hòa thì ID tăng dần. Với bộ dữ liệu T001…T006, ID dùng thứ tự số. Sản phẩm phải quy định thứ tự ID ổn định tương đương, không dựa vào thứ tự trả về ngẫu nhiên của lưu trữ. Không có thao tác đổi kiểu sắp xếp trong phiên bản đầu.

Sau thêm/sửa/xóa thành công, giữ nguyên các điều kiện tìm/lọc và tính lại danh sách. Một việc vừa sửa có thể biến mất khỏi kết quả vì không còn khớp; khi đó hiển thị thông báo đã lưu và lý do không còn trong bộ lọc. Không tự đổi bộ lọc để làm việc đó xuất hiện.

## 5. Danh mục yêu cầu chức năng

Mọi yêu cầu FR bên dưới đều là bắt buộc của đường cơ sở, không phải các ý tưởng tùy chọn.

| Mã | Hành vi phải có | Quy tắc liên quan |
|---|---|---|
| FR-01 | Thêm một việc từ biểu mẫu; chỉ tạo bản ghi sau khi dữ liệu hợp lệ và lưu thành công | BR-01, BR-02; trạng thái và ưu tiên mặc định |
| FR-02 | Xem và sửa từng việc đã chọn; giữ ID và không sửa việc khác | BR-01, BR-02 |
| FR-03 | Thay trạng thái qua biểu mẫu sửa và lưu; cập nhật nhãn quá hạn | BR-03, BR-04 |
| FR-04 | Tìm, lọc, làm mới danh sách; hiển thị số kết quả và tổng số việc đã lưu | BR-04, BR-05, BR-06 |
| FR-05 | Hiển thị thứ tự ổn định sau tải và sau mọi thay đổi | BR-07 |
| FR-06 | Xóa đúng một việc đã chọn sau xác nhận có ID và tiêu đề | Quy tắc xóa ở dưới |
| FR-07 | Lưu bền vững các trường của việc; đọc lại dữ liệu khi bắt đầu phiên sau | Quy tắc lưu ở dưới |
| FR-08 | Ngăn bỏ mất thay đổi chưa lưu khi hủy, chuyển việc hoặc đóng cửa sổ | Quy tắc bản nháp ở dưới |
| FR-09 | Phản hồi cụ thể khi dữ liệu sai hoặc lưu trữ lỗi; không báo thành công giả | Quy tắc lỗi ở dưới |
| FR-10 | Phân biệt danh sách thật sự rỗng với không có kết quả lọc; không cho sửa/xóa khi chưa chọn việc | Quy tắc trạng thái màn hình |
| FR-11 | Không cho thêm vượt quá 1.000 bản ghi; vẫn cho sửa/xóa tại giới hạn | Giới hạn tính trên toàn bộ dữ liệu, không chỉ kết quả lọc |

### Quy tắc lưu, bản nháp và lỗi

**BR-08. Lưu rõ ràng:** biểu mẫu có nút “Lưu” và “Hủy”, không tự lưu khi gõ. Mỗi thao tác thêm/sửa/xóa là một thay đổi nguyên vẹn: hoặc toàn bộ thành công, hoặc không áp dụng thay đổi đó. Chỉ sau khi lưu trữ xác nhận thành công mới thông báo “Đã lưu” hoặc “Đã xóa”, cập nhật số lượng và đóng biểu mẫu nếu có. Không coi một hàng vừa vẽ trên giao diện là bằng chứng dữ liệu đã lưu.

**BR-09. Bản nháp:** khi nội dung biểu mẫu khác giá trị ban đầu, việc hủy, chuyển việc hoặc đóng cửa sổ đưa ra “Tiếp tục chỉnh sửa” và “Bỏ thay đổi”. Mặc định là tiếp tục chỉnh sửa. “Bỏ thay đổi” chỉ bỏ bản nháp, không xóa việc đã lưu. Với biểu mẫu không có thay đổi thì không cần hỏi. Trong lúc biểu mẫu sửa/thêm đang mở, các lệnh xóa bị vô hiệu hóa; người dùng phải lưu hoặc hủy trước.

**BR-10. Xóa:** xác nhận xóa có hai lựa chọn “Hủy” và “Xóa”; mặc định “Hủy”. Chọn Hủy giữ nguyên mọi trường, số lượng và hàng đang chọn. Chọn Xóa chỉ loại một ID sau khi lưu thành công; nếu ghi thất bại thì giữ hàng đang chọn. Phiên bản đầu không có thùng rác, undo hay phục hồi; phải nói rõ điều đó trong hộp xác nhận. Bài học chỉ vẽ hộp này trên giấy, không xóa dữ liệu thật.

**BR-11. Lỗi:** dữ liệu sai được chỉ rõ tại trường liên quan, giữ bản nháp và không ghi một phần. Nếu ghi thất bại trong tình huống giả định, hiển thị “Chưa lưu được dữ liệu. Thay đổi chưa được áp dụng.”; dữ liệu đã lưu và bảng hiển thị vẫn là phiên bản trước, bản nháp còn để người dùng thử lại hoặc hủy. Không tự thử lặp vô hạn. Khi không đọc được kho dữ liệu lúc mở, hiển thị trạng thái lỗi và khóa chỉnh sửa; không giả vờ rằng danh sách đang rỗng và không tự tạo kho mới đè lên tệp lỗi.

**BR-12. Trạng thái màn hình:** không có bản ghi nào thì hiện “Chưa có công việc”; có dữ liệu nhưng bộ lọc trả rỗng thì hiện “Không có công việc khớp bộ lọc”. Chưa chọn hàng thì Sửa/Xóa bị vô hiệu hóa. Sau xóa thành công hoặc khi hàng được chọn không còn trong kết quả, bỏ lựa chọn; không tự chọn hàng khác rồi áp dụng tiếp thao tác cũ.

Các hợp đồng hành vi này định hướng cách tách giao diện, quy tắc nghiệp vụ và lưu trữ trong các bài thiết kế sau. Chúng không đòi viết lớp hay chạy thử ngay tại đây.

## 6. Prototype tĩnh và bộ dữ liệu chuẩn

### 6.1. Dữ liệu tổng hợp S0

Mỗi ca nghiệm thu bắt đầu lại từ **S0 độc lập**, trừ khi ca đó ghi rõ một chuỗi bước trong chính nó. Không cộng dồn việc thêm/xóa của các ca khác. Mọi mô tả đều rỗng; ngày đối chiếu D luôn là 2026-04-15.

| ID | Tiêu đề | Trạng thái | Ưu tiên | Hạn | Quá hạn tại D |
|---|---|---|---|---|---|
| T001 | Đọc chương Python | TODO | HIGH | 2026-04-14 | Có |
| T002 | Viết ghi chú | DOING | MEDIUM | 2026-04-15 | Không |
| T003 | Ôn Python | DONE | LOW | 2026-04-13 | Không |
| T004 | Dọn góc học tập | TODO | LOW | Không có | Không |
| T005 | Vẽ sơ đồ | DOING | HIGH | 2026-04-14 | Có |
| T006 | Kiểm tra ví dụ | TODO | MEDIUM | 2026-04-14 | Có |

Bộ này cố ý có hạn quá khứ, hạn hôm nay, không hạn, việc hoàn tất có hạn đã qua, nhiều việc cùng hạn và hai việc cùng ưu tiên. Nhờ vậy có thể phát hiện cả lỗi phân loại lẫn thiếu quy tắc phá hòa khi sắp xếp.

### 6.2. Mẫu màn hình danh sách

Đây là sơ đồ chữ, không phải ảnh ứng dụng đang chạy. Thứ tự trong mẫu là thứ tự theo BR-07, không phải thứ tự hàng của bảng dữ liệu S0.

```text
SỔ VIỆC MÂY                          Ngày đối chiếu: 2026-04-15
Tìm tiêu đề: [                  ]    Trạng thái: [Tất cả]
[ ] Chỉ quá hạn       [Áp dụng] [Đặt lại] [Làm mới]

ID    Tiêu đề                Trạng thái  Ưu tiên   Hạn        Nhãn
T003  Ôn Python              Hoàn tất    Thấp      2026-04-13
T001  Đọc chương Python      Chưa làm    Cao       2026-04-14 Quá hạn
T005  Vẽ sơ đồ               Đang làm    Cao       2026-04-14 Quá hạn
T006  Kiểm tra ví dụ          Chưa làm    Vừa       2026-04-14 Quá hạn
T002  Viết ghi chú           Đang làm    Vừa       2026-04-15
T004  Dọn góc học tập         Chưa làm    Thấp      Không có

Hiển thị 6 / tổng 6 công việc        [Thêm] [Sửa: tắt] [Xóa: tắt]
```

“Áp dụng” mới thay đổi truy vấn đang hiển thị; chỉ gõ từ khóa chưa đổi bảng. “Đặt lại” xóa từ khóa, chọn Tất cả, tắt Chỉ quá hạn và áp dụng ngay. “Làm mới” giữ truy vấn đã áp dụng, đọc lại dữ liệu và ngày đối chiếu. Một trường hợp chưa chọn hàng được vẽ để người duyệt nhìn thấy trạng thái Sửa/Xóa bị tắt.

Prototype biểu mẫu cần có Tiêu đề, Mô tả, Trạng thái, Ưu tiên, Hạn, Lưu, Hủy và vùng báo lỗi. Khi thêm, mặc định mô tả rỗng, TODO, MEDIUM, không hạn. Bản vẽ lỗi tiêu đề rỗng phải ghi câu có thể sửa được như “Nhập tiêu đề từ 1 đến 120 ký tự”, thay vì chỉ dùng viền đỏ.

### 6.3. Những kết quả chuẩn có thể đối chiếu bằng mắt

Với S0 và D cố định, áp dụng truy vấn rồi sắp theo BR-07:

| Từ khóa | Trạng thái | Chỉ quá hạn | ID kết quả theo đúng thứ tự | Số hiển thị / tổng |
|---|---|---|---|---|
| Rỗng | Tất cả | Tắt | T003, T001, T005, T006, T002, T004 | 6 / 6 |
| `PYTHON` | Tất cả | Tắt | T003, T001 | 2 / 6 |
| `python` | TODO | Tắt | T001 | 1 / 6 |
| Rỗng | Tất cả | Bật | T001, T005, T006 | 3 / 6 |
| Rỗng | DOING | Bật | T005 | 1 / 6 |
| Rỗng | DONE | Bật | Không có | 0 / 6 |
| `ghi chu` | Tất cả | Tắt | Không có, vì không bỏ dấu | 0 / 6 |
| `GHI CHÚ` | Tất cả | Tắt | T002 | 1 / 6 |

Không được kết luận sắp xếp đúng chỉ vì tổng số kết quả đúng. Truy vấn trả ba ID đúng nhưng đảo T001 với T005 vẫn sai quy tắc phá hòa theo ID.

## 7. Viết tiêu chí nghiệm thu và ca đối chiếu

Mẫu **Cho trước / Khi / Thì** giúp tách dữ kiện, hành động và kết quả. Mỗi ca cần chỉ rõ trạng thái dữ liệu ban đầu, giá trị nhập, điều kiện lưu giả định, kết quả và những gì phải giữ nguyên. “Hoạt động bình thường” không đủ làm phần Thì.

Trong bảng dưới, tất cả kết quả là **kết quả mong đợi**. Việc người đọc suy ra chúng đúng chỉ xác nhận đặc tả nhất quán trên giấy, không xác nhận phần mềm đã thực hiện đúng.

### 7.1. Luồng chính và dữ liệu không hợp lệ

| Ca | Cho trước / Khi | Thì, kết quả mong đợi |
|---|---|---|
| AC-01 | S0, truy vấn mặc định; đề xuất thêm `  Đọc ví dụ mới  `, không điền trường khác; giả định lưu thành công | Đúng 7 việc; bản ghi mới có ID riêng, title `Đọc ví dụ mới`, mô tả rỗng, TODO, MEDIUM, không hạn; 6 việc gốc không đổi; thông báo Đã lưu |
| AC-02 | S0; nhập tiêu đề chỉ gồm ba dấu cách rồi đề xuất Lưu | Lỗi ở Tiêu đề; vẫn 6 việc; không cấp bản ghi đã lưu; bản nháp còn, không báo Đã lưu |
| AC-03 | S0; lần lượt đối chiếu tiêu đề gồm 120 chữ ASCII `a`, 121 chữ `a`, và tiêu đề chứa tab/CR/LF | 120 chữ được nhận nếu trường khác hợp lệ; 121 chữ hoặc chứa ký tự bị cấm bị từ chối; không âm thầm cắt hay ghép dòng |
| AC-04 | S0; sửa mô tả của T002, đối chiếu 2.000 và 2.001 chữ ASCII `b` | 2.000 được nhận; 2.001 bị từ chối; ca bị từ chối không thay dữ liệu T002 |
| AC-05 | S0; trong từng biến thể độc lập, nhập hạn `2026-02-29`, `20260415`, `15/04/2026`, `2026-04-15` hoặc để trống | Ba giá trị đầu bị từ chối; `2026-04-15` hợp lệ; rỗng lưu thành không hạn, không tự lấy hôm nay |
| AC-06 | S0; sửa title T002 thành `Viết ghi chú Python`, lưu thành công | Tổng vẫn 6; ID vẫn T002; các trường khác của T002 và toàn bộ việc khác không đổi; tìm `python` được T003, T001, T002 theo thứ tự hạn |
| AC-07 | S0; thêm một việc khác có title `Ôn Python`, trường khác mặc định, lưu thành công | Tổng 7, hai việc trùng title có hai ID khác nhau; T003 không bị cập nhật thành TODO |

AC-03 và AC-04 dùng chuỗi ASCII lặp để không mơ hồ về số mã Unicode. Đối chiếu bổ sung cho BR-01: tiêu đề có chữ `ế` dạng dựng sẵn và dạng `e` cộng dấu mũ, dấu sắc phải có cùng biểu diễn NFC sau chuẩn hóa. Không lấy số byte của hai bản nhập làm độ dài tiêu đề. Quy tắc NFC thuộc đường cơ sở sản phẩm; [tài liệu `unicodedata.normalize()` của Python 3.13](https://docs.python.org/3.13/library/unicodedata.html#unicodedata.normalize) mô tả phép chuẩn hóa này.

### 7.2. Trạng thái, truy vấn và tác động đúng bản ghi

| Ca | Cho trước / Khi | Thì, kết quả mong đợi |
|---|---|---|
| AC-08 | S0, D; đổi T001 sang DONE, lưu thành công; tiếp đó mở lại T001 sang DOING và lưu thành công | Sau bước đầu T001 không quá hạn; sau bước hai T001 quá hạn trở lại; hạn vẫn 2026-04-14, tổng vẫn 6 |
| AC-09 | S0, D; đối chiếu mọi hàng truy vấn tại mục 6.3 | Tập ID, thứ tự và bộ đếm trùng từng hàng; không có việc thừa/thiếu; kết quả rỗng không xóa dữ liệu |
| AC-10 | S0, D; áp dụng TODO và Chỉ quá hạn; chọn T001, đổi sang DONE và lưu thành công | Trước sửa thấy T001, T006; sau sửa chỉ còn T006, hiển thị 1 / 6; thông báo đã lưu và việc không còn khớp bộ lọc; bỏ chọn hàng |
| AC-11 | S0; chọn T002 rồi đề xuất Xóa, đối chiếu hai nhánh độc lập Hủy và Xóa với lưu thành công | Hủy: đủ 6 việc, T002 không đổi và vẫn được chọn. Xóa: còn đúng 5 việc, chỉ thiếu T002, không chọn hàng nào; thông báo không có undo đã có trong xác nhận |
| AC-12 | S0; chưa chọn hàng, hoặc vừa làm bộ lọc trả rỗng | Sửa/Xóa bị vô hiệu hóa; không thao tác nhầm việc đầu tiên trong dữ liệu hoặc việc từng được chọn |
| AC-13 | Biến thể A: kho rỗng hợp lệ. Biến thể B: S0 với từ khóa không khớp | A hiện Chưa có công việc, 0 / 0. B hiện Không có công việc khớp bộ lọc, 0 / 6; Đặt lại ở B trả đủ 6 việc |

### 7.3. Bản nháp, lỗi và lưu trữ

| Ca | Cho trước / Khi | Thì, kết quả mong đợi |
|---|---|---|
| AC-14 | S0; sửa title T002 nhưng chưa Lưu; đề xuất đóng cửa sổ | Hiện hai lựa chọn của BR-09; Tiếp tục chỉnh sửa giữ bản nháp; Bỏ thay đổi giữ title đã lưu là Viết ghi chú; không biến việc đóng thành tự động Lưu |
| AC-15 | S0; đề xuất sửa T002 hợp lệ, tình huống ghi được mô tả là thất bại | Không hiện Đã lưu; bản ghi T002 và tổng 6 không đổi; bản nháp còn; hiển thị thông báo BR-11, cho thử lại hoặc hủy |
| AC-16 | S0; tình huống mở kho dữ liệu được mô tả là không đọc được | Trạng thái lỗi khác danh sách rỗng; chỉnh sửa bị khóa; không tạo kho mới hay tự thay thế tệp lỗi |
| AC-17 | S0; sửa T002 thành Viết ghi chú Python và thêm một việc hợp lệ, đều lưu thành công; mô tả kết thúc phiên bình thường rồi đọc lại cùng kho | Có 7 việc; T002 giữ ID và title mới; việc mới giữ ID cùng mọi trường đã lưu; việc khác không đổi; không nhân đôi khi đọc lại |
| AC-18 | Bộ dữ liệu tổng hợp có đúng 1.000 việc hợp lệ; đề xuất thêm việc thứ 1.001 | Từ chối thêm với thông báo đạt giới hạn; tổng vẫn 1.000; sửa một việc hợp lệ không tăng tổng và vẫn được phép; sau một lần xóa thành công có thể thêm lại một việc |

AC-17 là hợp đồng cho dữ liệu đã được xác nhận lưu và đóng bình thường. Không mở rộng câu này thành bảo đảm phục hồi sau mọi sự cố điện, hỏng đĩa hoặc tệp bị người khác sửa. Những bảo đảm ấy chưa có trong phạm vi. Trên giấy có thể xác định bản ghi cần có sau mở lại; muốn khẳng định độ bền thật phải có kiểm thử thực thi ở giai đoạn được phép.

## 8. Yêu cầu chất lượng có thước đo

Yêu cầu phi chức năng cũng phải có điều kiện và bằng chứng. Các con số dưới đây là mục tiêu của dự án hư cấu, không phải số liệu đo được hay hiệu năng được Python bảo đảm.

| Mã | Tiêu chí và điều kiện | Có thể duyệt tĩnh trong bài | Bằng chứng còn cần ở giai đoạn thực thi được phép |
|---|---|---|---|
| NFR-01, tính cục bộ | Không có tính năng đăng nhập, gửi dữ liệu, tải tài nguyên mạng hoặc telemetry; mọi dữ liệu dự án là tổng hợp, thuộc nhóm | Duyệt ranh giới, danh mục tính năng và sơ đồ dữ liệu | Kiểm tra mã/phụ thuộc và bằng chứng hành vi không phát sinh truy cập mạng của bản phát hành |
| NFR-02, khả năng thao tác | Luồng thêm và sửa có thứ tự focus được ghi rõ; lỗi có chữ; nhãn trạng thái và quá hạn không chỉ dựa vào màu | Trên bản vẽ đánh số Tiêu đề → Mô tả → Trạng thái → Ưu tiên → Hạn → Lưu → Hủy; có mẫu lỗi và mẫu quá hạn | Quan sát điều hướng bàn phím, hiển thị chữ và focus thật trên máy đích |
| NFR-03, toàn vẹn | Mỗi thay đổi thành công tác động đúng một ID; thất bại không áp dụng một phần; AC-15 và AC-17 đúng | Đối chiếu ảnh chụp dữ liệu trước/sau giả định | Kiểm thử lưu, đọc lại và lỗi ghi trên kho thử nghiệm riêng |
| NFR-04, thời gian phản hồi | Máy tham chiếu: Windows 11 x64, 4 nhân logic, RAM 8 GB, SSD cục bộ; 1.000 việc, mỗi title 120 và description 2.000 mã Unicode; mở đến danh sách đầu ≤ 3 giây; áp dụng tìm/lọc đến bảng ổn định ≤ 500 ms | Duyệt độ rõ của ngưỡng và kế hoạch đo, không chấm đạt tốc độ | Ghi cấu hình cụ thể, phiên bản Python/Tcl/Tk và gói ứng dụng; 10 lần mở mới tiến trình và 20 truy vấn cố định; từng lần phải không vượt ngưỡng |
| NFR-05, phát hành | Gói cho Windows 11 x64 có mã phiên bản, mô tả môi trường/phụ thuộc, vị trí dữ liệu cục bộ và cách gỡ; nâng cấp/gỡ không tự xóa dữ liệu người dùng | Duyệt danh mục tài liệu và điều khoản không xóa dữ liệu | Bằng chứng khởi chạy, lưu/đọc lại và gỡ trên môi trường đích sạch đã xác định |

Đối với NFR-04, bộ 20 truy vấn của kế hoạch đo gồm 10 lần từ khóa khớp nhiều title và 10 lần không khớp; giá trị cụ thể phải được ghi cố định trong hồ sơ kiểm thử tương lai. Không cộng thời gian người dùng gõ; thời điểm bắt đầu là lúc yêu cầu Áp dụng được tiếp nhận, kết thúc khi bảng và bộ đếm ổn định. Mỗi lần mở là tiến trình mới; cần ghi rõ trạng thái bộ nhớ đệm hệ điều hành, không gọi đó là “khởi động lạnh” nếu chưa kiểm soát được. Đây mới là kế hoạch đo, chưa có quan sát hoặc kết quả.

Tài liệu Tkinter lưu ý bộ xử lý sự kiện kéo dài có thể chặn việc xử lý sự kiện khác. Điều này giải thích vì sao yêu cầu phản hồi cần được đưa vào đặc tả, nhưng không thay thế phép đo thực tế và cũng chưa buộc phải có tác vụ nền. [Mô hình sự kiện và luồng của Tkinter](https://docs.python.org/3.13/library/tkinter.html#threading-model) là nguồn đối chiếu kỹ thuật.

## 9. Truy vết và hai cửa nghiệm thu khác nhau

### 9.1. Bảng truy vết tối thiểu

| Yêu cầu | Ca/tiêu chí liên quan | Bằng chứng tĩnh cần chuẩn bị |
|---|---|---|
| FR-01 | AC-01, AC-02, AC-03, AC-05, AC-07 | Mẫu biểu thêm, đầu vào biên, bảng trước/sau |
| FR-02 | AC-04, AC-06, AC-07 | Mẫu biểu sửa và đối chiếu ID |
| FR-03 | AC-08 | Bảng chuyển trạng thái, nhãn quá hạn sau từng bước |
| FR-04 | AC-09, AC-10, AC-13 | S0, D cố định, toàn bộ bảng truy vấn |
| FR-05 | AC-09 | Danh sách có thứ tự và quy tắc phá hòa |
| FR-06 | AC-11 | Mẫu xác nhận có ID/title, hai nhánh Hủy/Xóa |
| FR-07 | AC-17, NFR-03 | Bảng dữ liệu phải giữ qua phiên sử dụng |
| FR-08 | AC-14 | Mẫu cảnh báo bỏ thay đổi và trạng thái bản nháp |
| FR-09 | AC-02 đến AC-05, AC-15, AC-16 | Mẫu lỗi nhập, lỗi ghi và lỗi đọc |
| FR-10 | AC-12, AC-13 | Mẫu rỗng, không khớp, chưa chọn hàng |
| FR-11 | AC-18 | Mô tả ca giới hạn và kết quả trước/sau |
| Chất lượng | NFR-01 đến NFR-05 | Ranh giới dữ liệu, bản vẽ, kế hoạch thu thập bằng chứng còn thiếu |

Truy vết hai chiều giúp tìm hai loại thiếu sót: yêu cầu không có tiêu chí đối chiếu và ca kiểm tra không phục vụ yêu cầu đã được duyệt. Không thêm một tính năng mới chỉ để một ca kiểm thử do người kiểm tra tự nghĩ ra có chỗ sử dụng.

### 9.2. Cửa A: duyệt đặc tả, làm được bằng tài liệu

Đường cơ sở chỉ sẵn sàng chuyển sang thiết kế khi:

1. Mục tiêu, phạm vi, giới hạn 1.000 việc và nền tảng đích đã được ghi rõ.
2. Mọi FR bắt buộc đều có ít nhất một ca truy vết; không còn câu “xử lý hợp lý” thay cho quy tắc.
3. Người duyệt tính lại được các kết quả truy vấn từ S0 và D, không cần chạy phần mềm.
4. Có mẫu tĩnh cho danh sách, biểu mẫu, lỗi nhập, lỗi lưu, lỗi đọc, xác nhận xóa và thay đổi chưa lưu.
5. Không còn quyết định nghiệp vụ bắt buộc bị bỏ trống; phần chưa kiểm chứng thực thi được ghi riêng, không đánh dấu đã đạt.

Đạt Cửa A nghĩa là **đủ căn cứ triển khai**, không có nghĩa là ứng dụng đã được phát hành hoặc đã đạt NFR.

### 9.3. Cửa B: nghiệm thu sản phẩm, chưa thực hiện trong bài

Một sản phẩm tương lai chỉ có thể được chấp nhận khi mọi FR bắt buộc và NFR đã có bằng chứng phù hợp với bản phát hành, nền tảng đích và dữ liệu thử nghiệm riêng. Nếu ca lỗi ghi chưa được kiểm tra thì không ký “không mất dữ liệu”; nếu chỉ có bản vẽ thì không ký “bàn phím dùng tốt”; nếu chưa đo thì NFR-04 vẫn **chưa kiểm chứng**.

Hồ sơ thực thi sau này cần lưu mã phiên bản, dữ liệu đầu vào, môi trường, kết quả mong đợi, kết quả quan sát, kết luận và người xác nhận. Bài này không tạo các bằng chứng ấy và không yêu cầu thực hiện Cửa B.

## 10. Chốt đường cơ sở và xử lý thay đổi

Một đường cơ sở là bản yêu cầu đã thống nhất dùng làm mốc, không phải lời hứa rằng yêu cầu không bao giờ thay đổi. Ví dụ hồ sơ chốt dùng trong bài:

```text
Sản phẩm: Sổ Việc Mây, tình huống học tập hư cấu
Đường cơ sở: REQ-0.1
Phạm vi: FR-01…FR-11, BR-01…BR-12, NFR-01…NFR-05
Dữ liệu minh họa: S0; ngày đối chiếu D = 2026-04-15
Kết luận hiện tại: mẫu đặc tả để người học duyệt trên giấy
Chưa có: kết quả chạy ứng dụng, UI, lưu trữ, hiệu năng hoặc gói cài
Người duyệt/phê duyệt thật: chưa ghi nhận
```

Không ghi “đã được người dùng chấp thuận” chỉ vì tài liệu đã được soạn. Trong bài tập, người học có thể đóng vai người duyệt và ghi nhận xét giả định, phải ghi rõ đó là mô phỏng.

Ví dụ đề nghị mới: “Cho tìm không dấu nữa”. Đây không chỉ là sửa một nhãn. Nó làm đổi BR-05, kết quả truy vấn `ghi chu`, có thể làm đổi NFR-04 và cần thêm ca cho những title có dấu. Quy trình đúng là ghi đề nghị, phân tích phần bị ảnh hưởng, chốt có đưa vào phiên bản này không, tăng phiên bản yêu cầu nếu được duyệt rồi cập nhật bảng truy vết. Khi chưa duyệt, bản REQ-0.1 vẫn tìm có phân biệt dấu.

Một đề nghị “gửi email khi quá hạn” còn làm đổi ranh giới cục bộ và quyền gửi dữ liệu ra ngoài. Trong phiên bản đầu, câu trả lời là ngoài phạm vi; không tự thêm dịch vụ chỉ vì Python có thể tích hợp được.

## 11. Sản phẩm mẫu: hồ sơ sửa một việc từ đầu đến cuối

Sản phẩm mẫu là một lát cắt đặc tả hoàn chỉnh của **REQ-0.1**, không phải mã ứng dụng. Nó ghép dữ liệu, mẫu biểu và tiêu chí đã nêu thành đầu ra có thể bàn giao cho người thiết kế. Không bổ sung tính năng, FR hoặc ngưỡng NFR mới.

### 11.1. Bối cảnh, đầu vào và prototype biểu mẫu

Bắt đầu từ S0 độc lập, D = 2026-04-15. Truy vấn đã áp dụng là từ khóa `ghi chú`, trạng thái Tất cả, Chỉ quá hạn tắt; bảng có T002 và bộ đếm 1 / 6. Người dùng chọn T002, đề xuất sửa tiêu đề thành `  Viết ghi chú Python  `, giữ mọi trường khác và đề xuất Lưu. Nhánh chính **giả định kho xác nhận ghi thành công**; đây là dữ kiện của ca, không phải kết quả đã quan sát.

Mẫu dưới chỉ là bản vẽ chữ. Các số là thứ tự focus dự kiến theo NFR-02, không phải bằng chứng bàn phím đã hoạt động:

```text
SỬA CÔNG VIỆC — ID: T002 (chỉ đọc)
(1) Tiêu đề:    [  Viết ghi chú Python  ]
(2) Mô tả:      [                      ]
(3) Trạng thái: [Đang làm              ]
(4) Ưu tiên:    [Vừa                   ]
(5) Hạn:        [2026-04-15            ]
Vùng lỗi: không có lỗi trong nhánh hợp lệ
(6) [Lưu]      (7) [Hủy]
```

### 11.2. Đầu ra dữ liệu và tiêu chí bàn giao

Sau nhánh lưu thành công, bảng dữ liệu mong đợi đầy đủ gồm sáu bản ghi dưới đây; mọi mô tả vẫn rỗng. Đây là **ảnh dữ liệu giả định trên giấy**, không tạo kho thật:

| ID | Tiêu đề đã lưu | Trạng thái | Ưu tiên | Hạn | Quá hạn tại D |
|---|---|---|---|---|---|
| T001 | Đọc chương Python | TODO | HIGH | 2026-04-14 | Có |
| T002 | Viết ghi chú Python | DOING | MEDIUM | 2026-04-15 | Không |
| T003 | Ôn Python | DONE | LOW | 2026-04-13 | Không |
| T004 | Dọn góc học tập | TODO | LOW | Không có | Không |
| T005 | Vẽ sơ đồ | DOING | HIGH | 2026-04-14 | Có |
| T006 | Kiểm tra ví dụ | TODO | MEDIUM | 2026-04-14 | Có |

Mẫu phản hồi của nhánh chính là “Đã lưu”; biểu mẫu đóng. Từ khóa `ghi chú` và các bộ lọc được giữ, nên danh sách vẫn chỉ có T002, nay mang tiêu đề mới, bộ đếm 1 / 6. Sau đó, **trong cùng kịch bản**, nếu người dùng chủ động thay từ khóa thành `python` rồi áp dụng, trạng thái vẫn Tất cả và Chỉ quá hạn vẫn tắt, danh sách là T003 → T001 → T002, bộ đếm 3 / 6. T002 đến hạn hôm nay nên không có nhãn Quá hạn.

| Nhánh của hồ sơ mẫu | Cho trước | Khi | Thì | Truy vết |
|---|---|---|---|---|
| Luồng chính | S0, D và truy vấn `ghi chú` như mục 11.1 | Đề xuất lưu tiêu đề mới; giả định ghi thành công | Chỉ title T002 đổi sau NFC và loại khoảng trắng đầu/cuối; ID và tổng 6 giữ nguyên; bảng theo truy vấn có T002, 1 / 6, báo Đã lưu | FR-02, FR-04; BR-01, BR-05, BR-08; AC-06 |
| Đối chiếu tìm sau sửa | Dữ liệu đầu ra của luồng chính | Chủ động áp dụng từ khóa `python`, Tất cả, không lọc quá hạn | T003, T001, T002 theo đúng thứ tự; 3 / 6; không đổi kho dữ liệu | FR-04, FR-05; BR-05, BR-07; phần tìm của AC-06 |
| Ngoại lệ nhập | S0 độc lập, T002 được sửa | Đề xuất title chỉ gồm ba dấu cách | Lỗi Tiêu đề; bản nháp còn; title đã lưu vẫn Viết ghi chú; tổng vẫn 6; không báo Đã lưu | FR-09; BR-01, BR-11; quy tắc đầu vào của AC-02 |
| Ngoại lệ ghi | S0 độc lập, cùng đề xuất hợp lệ của mục 11.1 | Tình huống mô tả kho trả lỗi ghi | Giữ nguyên toàn bộ S0 và danh sách cũ; bản nháp còn; không đóng biểu mẫu, không báo Đã lưu; cho thử lại hoặc hủy | FR-09; BR-08, BR-11; AC-15 |

Mẫu chữ của các trạng thái phản hồi liên quan để người duyệt không phải tự đoán thông điệp:

| Mẫu tĩnh | Nội dung và trạng thái cần thể hiện |
|---|---|
| Lỗi nhập tiêu đề | Gần ô Tiêu đề: “Nhập tiêu đề từ 1 đến 120 ký tự”; bản nháp giữ nguyên để sửa |
| Lỗi ghi | “Chưa lưu được dữ liệu. Thay đổi chưa được áp dụng.”; dữ liệu đã lưu không đổi |
| Lỗi đọc kho | “Không đọc được kho dữ liệu”; khóa chỉnh sửa, không hiển thị như kho rỗng hợp lệ và không tự tạo kho thay thế |
| Xác nhận xóa, tình huống độc lập trên S0 | “Xóa T004 — Dọn góc học tập? Không có undo hoặc phục hồi.”; [Hủy: mặc định] [Xóa] |
| Có thay đổi chưa lưu | “Có thay đổi chưa lưu”; [Tiếp tục chỉnh sửa: mặc định] [Bỏ thay đổi]; không có hành vi tự Lưu |

### 11.3. Vì sao thiết kế hồ sơ như vậy?

1. **ID là khóa của hành vi:** đối chiếu trước/sau chứng minh sửa T002 chứ không tìm theo tên hoặc vị trí hàng. Khi bộ lọc hoặc sắp xếp đổi, cùng một ID vẫn chỉ cùng một việc.
2. **Chuẩn hóa là quy tắc dùng chung:** đầu ra title không còn khoảng trắng ngoài, nhưng không tự đổi mô tả hay trạng thái. Bảng đầu ra giúp người viết UI và lưu trữ dùng cùng hợp đồng, không mỗi nơi tự sửa dữ liệu theo ý mình.
3. **Truy vấn độc lập với kho:** giữ truy vấn sau lưu rồi mới mô tả thao tác thay từ khóa làm rõ vì sao lúc đầu là 1 / 6 và sau đó là 3 / 6. Số hàng hiện trên màn hình không phải tổng dữ liệu đã lưu.
4. **Thành công phải có điều kiện:** nhánh ghi thất bại tách khỏi nhánh hợp lệ, nên “dữ liệu đúng” chưa đủ để hiện Đã lưu. Không lấy ngoại lệ làm lý do xóa bản nháp hoặc ghi một phần.

Hồ sơ này đủ để đối chiếu lát cắt sửa/tìm và chuẩn bị thiết kế; nó không thay thế toàn bộ bảng FR/AC của dự án và không chứng minh Cửa B. Tất cả kết quả trên vẫn là mong đợi, chưa có quan sát thực thi hay phê duyệt thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết “lưu ổn định”, “tìm nhanh” mà không có điều kiện | Không có đầu vào và thước đo, hai người duyệt có thể kết luận trái ngược | Sai: “tìm nhanh” → Đúng: ghi quy mô, máy, điểm bắt đầu/kết thúc và ngưỡng của NFR-04; chưa đo thì ghi chưa kiểm chứng |
| Gộp “quá hạn” vào danh sách trạng thái, hoặc dùng hạn ≤ D | Nhầm thuộc tính suy ra với trạng thái; việc hạn hôm nay và việc DONE bị gắn nhãn sai | Giữ ba trạng thái; áp dụng đồng thời có hạn, hạn < D và khác DONE; đối chiếu T002 và T003 |
| Gọi sửa/xóa bằng title hoặc số thứ tự hàng | Title có thể trùng, vị trí đổi sau lọc/sắp xếp; dễ tác động nhầm việc | Ghi ID trong ca và xác nhận xóa; dùng T002 để đối chiếu sửa, không dùng “hàng thứ hai” |
| Chỉ xét ngày chuyển đổi được hoặc chỉ đếm byte tiêu đề | Bộ nhận ngày có thể rộng hơn BR-02; byte không bằng mã Unicode, dễ nhận sai hoặc từ chối sai đầu vào | Kiểm tra dạng YYYY-MM-DD lẫn ngày tồn tại; chuẩn hóa NFC rồi đếm mã theo BR-01; dùng AC-03, AC-05 làm ca biên |
| Ghép kết quả AC-06 vào ca bắt đầu từ S0 khác | Không khởi đầu độc lập khiến T002 bị coi là đã có chữ Python ở mọi ca | Ghi dữ liệu xuất phát của từng ca; chỉ chuyển dữ liệu sang bước sau nếu cùng một chuỗi bước đã nêu rõ |
| Báo Đã lưu ngay khi hàng trên bản vẽ được đổi, hoặc coi lỗi đọc như 0 việc | Nhầm biểu diễn UI với kho; tạo cảm giác thành công giả hoặc che lỗi dữ liệu | Ghi thành công mới đổi bảng theo BR-08; dùng mẫu lỗi BR-11; lỗi đọc khóa chỉnh sửa, không tự tạo kho mới |
| Chấm đạt hiệu năng, bàn phím và phát hành vì prototype đủ nút | Bằng chứng tĩnh chỉ xác nhận đặc tả, không xác nhận hành vi của bản phát hành | Tách Cửa A/Cửa B; để NFR tương ứng là chưa kiểm chứng và liệt kê bằng chứng tương lai, không chạy ứng dụng trong bài |

## Bài thực hành

Không viết mã hay chạy UI. Dùng một bản nháp trả lời trên giấy hoặc ngay trong tài liệu học tập của mình. Sáu bài độc lập: bài 1–2 đối chiếu dữ kiện và quy tắc cơ bản, bài 3–4 xét bản nháp và lỗi, bài 5–6 tổng hợp bằng chứng và thay đổi phạm vi. Khi dùng S0, luôn bắt đầu lại từ S0 với D = 2026-04-15, từ khóa rỗng, trạng thái Tất cả, Chỉ quá hạn tắt, trừ điều kiện khác nêu trong chính đề.

### Đề bài

1. Từ S0 tại D, đặt trạng thái DOING và bật Chỉ quá hạn. Ghi ID, thứ tự và bộ đếm. Sau đó giả định trong chính ca này T005 đổi hạn sang 2026-04-15 và lưu thành công. Kết quả còn gì?
2. Một người viết tiêu chí “Hạn phải hợp lệ, việc quá hạn có màu đỏ”. Chỉ ra ít nhất ba điều còn mơ hồ và thay bằng quy tắc của đường cơ sở.
3. Với S0, người dùng sửa T002 nhưng chưa lưu, rồi chọn Bỏ thay đổi. Có thay đổi nào phải xuất hiện trong dữ liệu đã lưu không? Nếu sau đó họ tìm `Python`, việc nào khớp?
4. Viết ca Cho trước / Khi / Thì cho việc xóa T004 nhưng ghi thất bại. Nêu rõ số lượng, bản ghi phải giữ, lựa chọn hàng và thông báo.
5. Bản vẽ đã đủ nút và bảng S0 đã đối chiếu đúng. Có được đánh dấu NFR-03, NFR-04 và NFR-05 đã đạt không? Ghi bằng chứng đang thiếu.
6. Phân tích đề nghị “xuất danh sách sang tệp”. Đề nghị có thuộc REQ-0.1 không? Trước khi nhận, cần chốt thêm ít nhất ba điều gì?

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Ban đầu chỉ T005, bộ đếm 1 / 6. Sau sửa, không còn việc DOING nào quá hạn tại D: T002 và T005 đều đến hạn hôm nay. Bộ đếm 0 / 6, thông báo không khớp bộ lọc; không xóa T005 khỏi kho.
2. Cần chốt định dạng nhập, ngày có tồn tại, có nhận hạn quá khứ không, cách xử lý không hạn, ngày đối chiếu và việc DONE. Viết lại: “Hạn rỗng là không hạn; nếu có, sau loại khoảng trắng ngoài phải đúng YYYY-MM-DD với chữ số ASCII và là ngày lịch tồn tại trong năm 0001–9999; chấp nhận hạn quá khứ. Tại D = 2026-04-15, chỉ gắn nhãn Quá hạn khi có hạn < D và trạng thái khác DONE; hạn hôm nay và không hạn không quá hạn.” Nhãn “Quá hạn” bằng chữ bổ sung cho màu; màu đơn lẻ không đáp ứng yêu cầu của dự án.
3. Dữ liệu S0 không đổi, title T002 vẫn Viết ghi chú. Tìm Python khớp T003 rồi T001, không khớp T002. Không đem kết quả AC-06 từ một ca khác sang đây.
4. Cho trước S0, T004 đang được chọn, biểu mẫu không mở; Khi mô tả xác nhận Xóa rồi kho trả lỗi; Thì vẫn 6 việc, T004 còn nguyên, lựa chọn T004 vẫn còn vì chưa có xóa thành công, không có Đã xóa, hiện thông báo chưa áp dụng thay đổi theo BR-11.
5. Không. Bảng và prototype chỉ hỗ trợ duyệt đặc tả. Còn thiếu bằng chứng lưu/đọc lại và lỗi, phép đo thời gian với môi trường ghi rõ, cùng bằng chứng phát hành trên nền tảng đích.
6. Xuất tệp đang ngoài phạm vi. Cần chốt định dạng/mã hóa, xuất toàn bộ hay phần lọc, trường dữ liệu, xử lý tệp đã tồn tại, lỗi ghi và người dùng chọn vị trí nào. Chỉ đưa vào khi thay đổi phạm vi được duyệt; không tự thực hiện xuất tệp trong bài.

</details>

## Câu hỏi tự kiểm tra

1. Mục tiêu, yêu cầu chức năng, quy tắc nghiệp vụ và tiêu chí nghiệm thu khác nhau ở vai trò nào trong hồ sơ?
2. Hai công việc trùng tiêu đề có bắt buộc là lỗi không? Vì sao không dùng title làm định danh bản ghi?
3. Casefold có thay thế chuẩn hóa NFC hoặc tự biến tìm có dấu thành tìm không dấu không?
4. Vì sao DONE kết hợp Chỉ quá hạn có thể cho kết quả rỗng mà không cần báo lỗi truy vấn?
5. Khi áp dụng bộ lọc, cần phân biệt số hàng đang hiển thị với tổng việc đã lưu như thế nào?
6. Truy vết hai chiều phát hiện được gì mà chỉ kiểm tra “mỗi yêu cầu đã có một ca” chưa chắc phát hiện?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Mục tiêu** nêu lợi ích, **FR** nêu hành vi hệ thống, **BR** ràng buộc cách hành vi được phép xảy ra, **AC** cung cấp dữ kiện và kết quả để đối chiếu. Tách bốn lớp giúp sửa một quy tắc có thể tìm được hành vi và ca bị ảnh hưởng, không chỉ một câu mô tả mong muốn.
2. Không, đường cơ sở cho trùng title. ID mới quyết định cùng một bản ghi; dùng title có thể sửa/xóa nhầm một việc khác cùng tên, trong khi ID không thay đổi khi sửa tên.
3. Không. NFC thống nhất biểu diễn Unicode tương đương; casefold phục vụ so khớp không phân biệt hoa/thường; tìm bỏ dấu là quyết định khác chưa thuộc BR-05. Vì vậy `GHI CHÚ` khớp T002 nhưng `ghi chu` không khớp trên S0.
4. BR-04 loại DONE khỏi tập quá hạn, còn BR-06 kết hợp các điều kiện bằng AND. Giao hai tập rỗng là kết quả hợp lệ; không tự tắt một bộ lọc để cố tìm ra hàng.
5. Số hiển thị chỉ đếm các việc khớp truy vấn đã áp dụng; tổng đếm toàn bộ việc đã lưu, kể cả DONE và việc bị lọc. Do đó 0 / 6 khác 0 / 0, và giới hạn 1.000 của FR-11 không tính trên số hàng hiện thấy.
6. Chiều từ yêu cầu sang ca tìm phần chưa được bao phủ; chiều từ ca về yêu cầu tìm ca không có căn cứ phạm vi hoặc tiêu chí đã lạc phiên bản. Một ca có sẵn không tự tạo quyền thêm tính năng; cần đối chiếu đường cơ sở trước.

</details>

## Checklist nghiệm thu

Checklist này duyệt **hồ sơ đặc tả ở Cửa A**, không ký nghiệm thu một ứng dụng chưa chạy. Chỉ đánh dấu sau khi tìm thấy bằng chứng tương ứng trong tài liệu.

- [ ] Phạm vi ghi đúng một người dùng, một phiên cục bộ, nền tảng Windows 11 x64 và giới hạn 1.000 việc; các mục ngoài phạm vi không bị lẫn vào FR bắt buộc.
- [ ] Từ điển có đủ sáu trường, giá trị mặc định, ID bất biến và quy tắc cho phép title trùng nhau.
- [ ] BR-01 có cách chuẩn hóa, đếm độ dài và loại đầu vào nhiều dòng; ca biên có cả giá trị được nhận và bị từ chối.
- [ ] BR-02 chốt dạng ngày, ngày tồn tại và không hạn; BR-04 xử lý đúng hôm nay, DONE và mở lại việc có hạn cũ.
- [ ] Tìm/lọc ghi rõ NFC, casefold, phân biệt dấu, AND và thời điểm Áp dụng; sắp xếp có đủ ba tầng phá hòa theo BR-07.
- [ ] Tính tay lại toàn bộ bảng mục 6.3 từ cùng S0 và D; tập ID, thứ tự và bộ đếm đều khớp, không dùng dữ liệu cộng dồn giữa các ca.
- [ ] Có mẫu danh sách, biểu mẫu với thứ tự focus, lỗi nhập/lưu/đọc, xác nhận xóa và thay đổi chưa lưu; nhãn trạng thái/quá hạn có chữ.
- [ ] Xóa, bỏ bản nháp, chưa chọn hàng và hàng rời bộ lọc đều có kết quả rõ về dữ liệu, số lượng, lựa chọn và thông báo.
- [ ] Lỗi ghi không áp dụng một phần; lỗi đọc không bị diễn giải thành kho rỗng; các cam kết này được ghi là mong đợi, không là kết quả đã chạy.
- [ ] Mỗi FR-01 đến FR-11 có ca truy vết; mỗi ca đối chiếu được về quy tắc/phạm vi, không đòi tính năng chưa duyệt.
- [ ] NFR-01 đến NFR-05 có điều kiện và loại bằng chứng; NFR-04 có cách đo, ngưỡng và quy mô, nhưng chưa đánh dấu hiệu năng thực tế đã đạt.
- [ ] Hồ sơ REQ-0.1 phân biệt nhận xét mô phỏng, phê duyệt thật chưa có và bằng chứng Cửa B còn thiếu; đề nghị thay đổi chưa duyệt không sửa ngầm đường cơ sở.

## 12. Tóm tắt

Chốt yêu cầu desktop bắt đầu từ việc giới hạn sản phẩm, làm rõ dữ liệu và quyết định những trường hợp ít thuận lợi: trường nhập sai, việc hoàn tất có hạn cũ, bộ lọc rỗng, bỏ bản nháp và lưu thất bại. Mỗi quyết định phải dẫn đến kết quả quan sát được và có ca truy vết. Với dự án Python nhỏ, sự rõ ràng này giúp tránh để giao diện và lưu trữ mỗi nơi tự đặt một quy tắc.

## Tài liệu tham khảo

Bộ hồ sơ đầu ra của bài là **đặc tả và tiêu chí**, không phải ứng dụng chạy được. Chỉ dùng các tài liệu chính thức dưới đây để đối chiếu tính chất kỹ thuật; các mã FR/BR/AC, mốc ngày, giới hạn và ngưỡng hiệu năng là quyết định của tình huống học tập, không phải tiêu chuẩn do Python áp đặt:

- [Tkinter, Python 3.13](https://docs.python.org/3.13/library/tkinter.html): quan hệ Python–Tcl/Tk và mô hình sự kiện.
- [sqlite3, Python 3.13](https://docs.python.org/3.13/library/sqlite3.html): lưu trữ SQLite cục bộ và giao diện Python.
- [datetime.date.fromisoformat, Python 3.13](https://docs.python.org/3.13/library/datetime.html#datetime.date.fromisoformat): phạm vi dạng ngày được thư viện nhận.
- [Các phương thức chuỗi, Python 3.13](https://docs.python.org/3.13/library/stdtypes.html#str.casefold): casefold và loại khoảng trắng, không đồng nhất với tìm không dấu.
- [unicodedata.normalize, Python 3.13](https://docs.python.org/3.13/library/unicodedata.html#unicodedata.normalize): các dạng chuẩn hóa Unicode, gồm NFC.
