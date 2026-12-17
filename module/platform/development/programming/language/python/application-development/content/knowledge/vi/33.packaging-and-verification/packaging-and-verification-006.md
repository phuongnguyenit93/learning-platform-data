# Chạy smoke test trên phiên bản Python cùng nền tảng được hỗ trợ và lưu kết quả gắn với đúng artifact

> **Trọng tâm bài học:** Thiết kế ma trận smoke và hồ sơ ngoại tuyến sao cho mọi kết luận đều nối được về đúng digest của artifact, môi trường và bộ tiêu chí. **Nguyên tắc cốt lõi:** Chỉ tính một ô là đạt khi đủ điều kiện nguồn gốc, đủ quan sát và đủ chứng cứ; tên phiên bản, tag wheel hay kỳ vọng điền sẵn không thay thế kết quả kiểm chứng.

## Mục tiêu học tập

- Chuyển phạm vi hỗ trợ thành ma trận Python, hệ điều hành và kiến trúc có thể kiểm tra được.
- Chọn một bộ hành vi smoke nhỏ nhưng bắt được lỗi đóng gói thường gặp.
- Thiết kế chuỗi chứng cứ nối artifact, môi trường, từng lần kiểm tra và báo cáo tổng hợp.
- Phân biệt đạt, lỗi chức năng, bị chặn và chưa chạy mà không làm đẹp tỷ lệ hoàn thành.

Trong chương **Đóng gói và kiểm chứng**, smoke test là một cổng kiểm tra ngắn dành cho **sản phẩm phân phối cụ thể**. Câu hỏi không chỉ là “mã nguồn có hoạt động không?”, mà là “đúng tệp phân phối này, trên đúng môi trường đã cam kết, có thực hiện được những hành vi tối thiểu đã định nghĩa không?”. Một báo cáo toàn màu xanh vẫn không trả lời được câu hỏi đó nếu nó thuộc về wheel cũ hoặc chỉ kiểm tra mã trong thư mục làm việc.

> **Phạm vi bài học:** Đây là bài thiết kế và đọc hồ sơ kiểm chứng ngoại tuyến. Ứng dụng, ma trận, digest và các phiếu dưới đây đều là fixture học tập do nhóm sở hữu giả định cung cấp. Không có wheel thật được đính kèm; không có lần chạy nào được thực hiện. Bài không yêu cầu cài đặt, build, thực thi lệnh, truy cập dịch vụ bên ngoài hay phát hành sản phẩm. Mọi đầu ra nêu dưới đây là **kỳ vọng**, không phải kết quả đã quan sát.

## 1. Đúng đối tượng kiểm chứng trước khi nói đến kết quả

**Artifact** là tệp sản phẩm được đưa vào quá trình kiểm chứng, chẳng hạn một wheel. **Digest** là giá trị băm của chính các byte của tệp đó. Tên tệp và số phiên bản giúp con người nhận diện, nhưng không đủ để phân biệt hai tệp có cùng tên mà nội dung đã thay đổi.

Trong hồ sơ của bài, định danh artifact gồm loại tệp, tên tệp và SHA-256. Không dùng riêng tên nhánh, nhãn bản phát hành hoặc mã commit làm khóa nối báo cáo. Những thông tin nguồn gốc ấy vẫn hữu ích, nhưng chúng trả lời câu hỏi khác với digest của tệp phân phối.

| Loại kiểm tra | Đối tượng chính | Không được suy ra chỉ từ loại kiểm tra đó |
| --- | --- | --- |
| Kiểm thử đơn vị | Hàm, lớp, quy tắc nghiệp vụ | Wheel đã chứa đủ tài nguyên và điểm vào |
| Kiểm tra tĩnh gói | Metadata, danh sách tệp, cấu trúc wheel | Chương trình đã thực sự khởi động được trên Windows |
| Smoke test artifact | Một tập hành vi nhỏ từ sản phẩm phân phối trên môi trường xác định | Toàn bộ chức năng, bảo mật, hiệu năng và mọi tổ hợp phụ thuộc đều đạt |
| Kiểm thử tích hợp hoặc đầu cuối | Luồng tương tác rộng hơn giữa các thành phần | Mọi artifact khác có cùng phiên bản cũng đạt |

Một smoke test có ý nghĩa phải đi qua bề mặt người dùng nhận được. Với công cụ dòng lệnh, đó có thể là điểm vào đã đóng gói và một thao tác xử lý dữ liệu nhỏ. Với ứng dụng web, đó có thể là khả năng nạp ứng dụng và xử lý một yêu cầu qua bộ kiểm tra nội bộ, nhưng không mặc nhiên bao gồm máy chủ WSGI/ASGI, cơ sở dữ liệu thật hay hàng đợi thật. Bài này chỉ dùng công cụ dòng lệnh thuần cục bộ, không mở rộng sang các hệ thống đó.

## 2. Định nghĩa “được hỗ trợ” thành một hợp đồng rõ ràng

### 2.1. Phạm vi giả định của ứng dụng mẫu

Nhóm giả định sở hữu ứng dụng lành tính `so_tay_kho`, dùng để cộng số lượng văn phòng phẩm từ dữ liệu CSV nhỏ. Phiên bản ứng viên là `1.4.0`. Ứng dụng không có phụ thuộc Python bên thứ ba, không gọi mạng, không dùng thông tin đăng nhập và không thay đổi dữ liệu ngoài vùng tạm của lần kiểm tra.

Chính sách hỗ trợ **chỉ dành cho fixture của bài**:

| Trục | Phạm vi bắt buộc |
| --- | --- |
| Interpreter | CPython 3.11, 3.12, 3.13; bản dựng thông thường có GIL |
| Linux | Ubuntu 22.04, x86_64 |
| Windows | Windows 11, x86_64 |
| macOS | macOS 14, arm64 |
| Kiểu phân phối đang xét | Một wheel thuần Python |
| Hồ sơ tính năng | Chức năng CLI cơ bản, không extra, không plugin |
| Bộ dữ liệu | `stock-fixture-v1`, mô tả ở mục 4 |

Đây không phải danh sách phiên bản mới nhất, khuyến nghị triển khai hiện tại hay tuyên bố về vòng đời hỗ trợ của các nhà cung cấp. Phạm vi thực tế của một dự án cần do nhóm duy trì quyết định và cập nhật riêng. Với bài này, không tự thêm phiên bản mới hơn hoặc hệ điều hành khác rồi coi đó là yêu cầu ngầm.

`Requires-Python` mô tả các phiên bản Python mà distribution tuyên bố tương thích; nó không thay thế chính sách hệ điều hành hay chứng cứ kiểm tra. Fixture giả định metadata có giá trị `>=3.11,<3.14`, khớp ba nhánh Python nêu trên. Ý nghĩa trường này được quy định trong [Core metadata của PyPA](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python).

Tên nhánh như “3.12” đủ để lập kế hoạch, nhưng hồ sơ một lần chạy phải có phiên bản đầy đủ, gồm cả patch và trạng thái phát hành. Không ghi một con số patch bịa vào phiếu chưa chạy. Tài liệu [sys của Python 3.13](https://docs.python.org/3.13/library/sys.html#sys.version_info) phân biệt `sys.version_info` với thông tin implementation trong `sys.implementation`; vì vậy “Python 3.13” không tự xác định CPython hay PyPy.

Không nhập chung biến thể free-threaded vào ô CPython 3.13 thông thường. Tài liệu riêng của [Python 3.13 về free threading](https://docs.python.org/3.13/howto/free-threading-python.html) mô tả biến thể bản dựng này. Trong hợp đồng mẫu, biến thể ấy nằm ngoài phạm vi, không phải một ô đã đạt nhờ kết quả của bản dựng khác.

### 2.2. Ma trận bắt buộc của fixture

Mỗi ô là một tổ hợp cần một hồ sơ kiểm chứng độc lập. Tên môi trường dưới đây là **đích kế hoạch**, không phải máy đã được cấp phát.

| Mã ô | CPython dự kiến | Hệ điều hành dự kiến | Kiến trúc | Artifact kỳ vọng | Trạng thái ban đầu |
| --- | --- | --- | --- | --- | --- |
| C01 | 3.11 | Ubuntu 22.04 | x86_64 | A | NOT_RUN |
| C02 | 3.12 | Ubuntu 22.04 | x86_64 | A | NOT_RUN |
| C03 | 3.13 | Ubuntu 22.04 | x86_64 | A | NOT_RUN |
| C04 | 3.11 | Windows 11 | x86_64 | A | NOT_RUN |
| C05 | 3.12 | Windows 11 | x86_64 | A | NOT_RUN |
| C06 | 3.13 | Windows 11 | x86_64 | A | NOT_RUN |
| C07 | 3.11 | macOS 14 | arm64 | A | NOT_RUN |
| C08 | 3.12 | macOS 14 | arm64 | A | NOT_RUN |
| C09 | 3.13 | macOS 14 | arm64 | A | NOT_RUN |

Có ba nhánh Python và ba đích nền tảng nên fixture có **9 ô bắt buộc**. Một kết quả Linux không đại diện cho macOS; kết quả macOS x86_64 cũng không thay cho macOS arm64. Nhãn chung như “Linux”, “Windows” hoặc “64-bit” không đủ để đối chiếu hợp đồng này.

Phiên bản OS, kiến trúc tiến trình và kiến trúc máy cần được phân biệt trong hồ sơ thực. Nếu dùng lớp giả lập hoặc môi trường tương thích, phải ghi rõ thay vì gán nhãn chạy native. Một ảnh môi trường thay đổi theo thời gian cần có định danh bất biến hoặc bản ghi phiên bản cụ thể; tên thân thiện đơn lẻ không đủ để giải thích sự khác nhau giữa hai lần kiểm tra.

### 2.3. Vì sao cùng một wheel vẫn cần nhiều ô?

Tag wheel gồm ba phần Python, ABI và nền tảng. `py3-none-any` biểu thị nhãn tương thích Python 3 chung, không có yêu cầu ABI cụ thể và không giới hạn nền tảng ở cấp tag. Đây là cơ chế khai báo tương thích, không phải báo cáo kết quả smoke test. Xem [đặc tả compatibility tags của PyPA](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/).

Một gói mang nhãn đó vẫn có thể chứa giả định sai về đường dẫn, phân biệt chữ hoa chữ thường, tài nguyên đi kèm hoặc cách xử lý văn bản. Chính sách của nhóm vì vậy yêu cầu cả chín ô, dù chúng dùng cùng digest A.

Nếu dự án thực có wheel native riêng theo nền tảng, cột artifact phải ánh xạ từng ô tới **digest tương ứng**, không ép mọi ô dùng chung một tệp. Kết quả của wheel cũng không chứng minh sdist tương ứng đạt: sdist và wheel là hai artifact khác nhau. Bài này không build hoặc kiểm chứng sdist.

Các trục như PyPy, Windows arm64, Linux dùng musl, extra cơ sở dữ liệu và tổ hợp phụ thuộc tối thiểu/tối đa đều ngoài hợp đồng mẫu. Với dự án có các cam kết đó, cần thêm hồ sơ hoặc ma trận tương ứng. Không dùng lấy mẫu hoặc ghép cặp để thay toàn bộ tích Descartes nếu hợp đồng vẫn yêu cầu từng tổ hợp.

## 3. Đóng băng định danh artifact và kế hoạch

### 3.1. Manifest học tập

Dữ liệu sau là **bản mô tả giả lập**, không phải metadata đã trích từ wheel thật. `sha256` là chuỗi 64 ký tự hex dành riêng cho bài đọc hồ sơ; không được dùng nó để xác minh một tệp tải từ nơi khác.

```json
{
  "fixture_only": true,
  "owner": "nhom-hoc-tap-so-tay-kho",
  "candidate_id": "stock-1.4.0-candidate-A",
  "artifact_id": "A",
  "filename": "so_tay_kho-1.4.0-py3-none-any.whl",
  "kind": "wheel",
  "sha256": "7c4f9b20d8e163a5b6c0924df1a837e0c4b57d609e8f12a3b0d5c761e49a028f",
  "expected_distribution": "so-tay-kho",
  "expected_version": "1.4.0",
  "expected_requires_python": ">=3.11,<3.14",
  "matrix_revision": "stock-matrix-v1",
  "smoke_spec_revision": "stock-smoke-v1",
  "input_fixture_revision": "stock-fixture-v1"
}
```

Từ đây, **A** là viết tắt của đúng tên tệp và toàn bộ digest trong manifest. Trong hồ sơ trao đổi thực tế, phải lưu digest đầy đủ, không chỉ chữ A hay vài ký tự đầu. Trường `owner` là ngữ cảnh của tình huống giả định, không phải chữ ký xác thực nguồn gốc.

Một manifest thực cần đến từ nguồn đã được nhóm tin cậy và bảo vệ khỏi sửa đổi ngoài quy trình. Digest khớp chỉ cho biết tệp phù hợp với digest dùng để đối chiếu; nó không tự chứng minh ai đã tạo tệp hoặc phần mềm an toàn. Không lấy cả tệp lẫn digest từ một nguồn chưa xác minh rồi gọi đó là xác thực nhà phát hành.

### 3.2. Chuỗi chứng cứ cần giữ nguyên

Hình sau mô tả quan hệ cần có, không phải các thao tác phải chạy trong bài:

```mermaid
flowchart TD
    A["Manifest ứng viên bất biến"] --> B["Tệp phân phối nhận được, có digest được xác minh"]
    B --> C["Biên bản chuẩn bị môi trường, chỉ rõ tệp đã tiêu thụ"]
    D["Sản phẩm trong môi trường và nguồn module/điểm vào"] --> E["Lần kiểm tra cụ thể trong đúng ô ma trận"]
    E --> F["Chứng cứ thô của lần kiểm tra"]
    F --> G["Báo cáo tổng hợp tham chiếu toàn bộ chuỗi"]
    C --> H{"Digest đã tiêu thụ khớp manifest?"}
    H -->|Không| I["BLOCKED đối với ứng viên"]
    H -->|Có| D
```

Không bỏ qua mắt xích “tệp đã tiêu thụ”. Một thư mục chứa A không chứng minh chương trình trong môi trường xuất phát từ A. Hồ sơ cần nối được digest tệp đầu vào với biên bản chuẩn bị môi trường và với distribution đang được kiểm tra. Việc kiểm tra nguồn module giúp phát hiện trường hợp nạp nhầm mã từ checkout, nhưng bản thân đường dẫn module cũng không thay được biên bản nguồn artifact.

Đặc tả wheel có các tệp `METADATA`, `WHEEL` và `RECORD` trong `.dist-info`; `RECORD` ghi danh sách tệp cùng các giá trị băm theo quy tắc của định dạng. Nó không phải digest của toàn bộ archive. Vì vậy hồ sơ của bài tách **digest wheel** khỏi **thông tin toàn vẹn các tệp bên trong**. Tham khảo [đặc tả wheel, mục `.dist-info`](https://packaging.python.org/en/latest/specifications/binary-distribution-format/#the-dist-info-directory).

Các bằng chứng bổ sung nên nêu được: tên và phiên bản distribution thực tế, vị trí module thực tế, điểm vào được chọn, không gian làm việc có bị ảnh hưởng bởi checkout hay không, cùng định danh môi trường. Không suy ra toàn bộ nội dung đã cài chỉ từ số phiên bản do ứng dụng tự báo.

Nếu tệp phân phối thay đổi dù giữ nguyên tên và phiên bản, đó là ứng viên khác đối với cổng này. Kết quả của A không được chuyển sang tệp mới bằng cách sửa mỗi dòng tên trong báo cáo. Tương tự, đổi bộ ca kiểm tra hoặc dữ liệu đầu vào phải tạo revision mới và làm rõ phạm vi kết quả còn có thể so sánh.

## 4. Thiết kế bộ smoke nhỏ, rõ đầu vào và tiêu chí

### 4.1. Dữ liệu hoàn toàn ngoại tuyến

`stock-fixture-v1` gồm dữ liệu CSV giả định dưới đây. Dòng tiêu đề không tính là bản ghi; giá trị số lượng là số nguyên không âm. Hợp đồng ứng dụng yêu cầu cộng số lượng và đếm nhóm khác nhau.

```csv
nhom,so_luong
sách,2
bút,3
sách,1
```

Kỳ vọng tính tay:

- Có **3** bản ghi dữ liệu.
- Tổng số lượng là **2 + 3 + 1 = 6**.
- Có **2** nhóm khác nhau: `sách` và `bút`.

Đầu ra nghiệp vụ mong đợi là đối tượng JSON bên dưới. Hợp đồng so sánh giá trị và kiểu dữ liệu, không phụ thuộc thứ tự khóa hay việc ký tự Unicode được biểu diễn trực tiếp hoặc được escape hợp lệ.

```json
{"records": 3, "quantity": 6, "groups": 2}
```

Đây là **oracle**, tức đáp án dùng để đối chiếu, không phải stdout thu được từ một lần chạy. Một biến thể đầu vào âm của fixture có số lượng `-1`; nó được dùng riêng cho ca từ chối dữ liệu, không gộp vào phép cộng sáu đơn vị ở trên.

Ứng dụng giả định có tài nguyên ngôn ngữ đóng gói với nhãn `Tổng số lượng`. Tài nguyên phải thuộc sản phẩm phân phối, không được mượn từ checkout hoặc tải về khi kiểm tra. Với môi trường thực tế, đường dẫn dữ liệu có khoảng trắng và chữ có dấu là một trường hợp hữu ích, nhưng bài này chỉ mô tả yêu cầu, không tạo thư mục hay tệp dữ liệu.

### 4.2. Danh mục ca của `stock-smoke-v1`

Các ca sau bắt buộc trong mỗi ô C01–C09. Cột kỳ vọng là hợp đồng của **ứng dụng mẫu**, không phải hành vi được bảo đảm cho mọi CLI Python.

| Mã | Mục đích | Đầu vào hoặc điều kiện thiết kế | Kỳ vọng cần đối chiếu trong một lần chạy được cho phép |
| --- | --- | --- | --- |
| S00 | Xác nhận đủ điều kiện kiểm tra | Manifest A và hồ sơ môi trường của ô | Digest kỳ vọng, digest đã xác minh và digest đã tiêu thụ trùng nhau; đúng interpreter, OS, kiến trúc; không thiếu mắt xích nguồn gốc |
| S01 | Phát hiện nạp nhầm mã | Distribution trong môi trường độc lập với checkout | Tên, phiên bản và nguồn module khớp sản phẩm; không trỏ về mã nguồn làm việc hay bản editable |
| S02 | Điểm vào tối thiểu | Hành vi hiển thị trợ giúp và nhận diện phiên bản của CLI | Kết thúc bình thường với mã 0; có nhận diện `so-tay-kho`, phiên bản `1.4.0`; không khởi tạo dịch vụ hoặc tác dụng phụ nghiệp vụ |
| S03 | Luồng nghiệp vụ nhỏ | CSV hợp lệ của `stock-fixture-v1` | Mã kết thúc 0; kết quả có `records=3`, `quantity=6`, `groups=2`, đều là số nguyên |
| S04 | Tài nguyên đóng gói | Cùng chức năng với nhãn ngôn ngữ của ứng dụng | Đọc được nhãn `Tổng số lượng` từ tài nguyên đi kèm sản phẩm; không phụ thuộc thư mục hiện tại hoặc kết nối mạng |
| S05 | Từ chối đầu vào không hợp lệ | Biến thể có số lượng `-1` | Mã kết thúc 2; thông báo có mã lỗi ổn định `INVALID_QUANTITY`; không tạo báo cáo thành công hoặc sửa dữ liệu nguồn |
| S06 | Kết thúc và cô lập | Mọi ca trước hoàn thành trong vùng tạm riêng của lần kiểm tra | Không còn tác vụ nền của ứng dụng; không thay đổi dữ liệu ngoài vùng cho phép; không cần bí mật hay tài khoản thật |

S00 là điều kiện gác cổng: thiếu nó thì các đầu ra nghiệp vụ dù có vẻ đúng cũng chưa đủ tư cách làm chứng cứ cho A. S01 bổ sung kiểm tra nguồn mã; S02 một mình không bắt được thiếu tài nguyên nên cần S03 và S04.

Giới hạn thời gian phải được định nghĩa trước. Fixture chọn ngân sách minh họa **20 giây cho một ô**, tính từ khi bắt đầu bộ smoke trên môi trường đã sẵn sàng; thời gian chuẩn bị môi trường không nằm trong con số đó. Đây là ngưỡng kế hoạch để ngăn chờ vô hạn, không phải phép đo hiệu năng đã đạt. Khi quá hạn cần giữ chứng cứ đến thời điểm dừng và nguyên nhân phân loại, không biến timeout thành “bỏ qua”.

Không kiểm tra chính xác toàn bộ văn bản trợ giúp nếu hợp đồng chỉ cần một số dấu hiệu ổn định. Ngược lại, không rút tiêu chí xuống mức “có chữ gì đó trên màn hình”: S03 cần đối chiếu cả cấu trúc lẫn giá trị, còn S05 cần mã kết thúc và dấu hiệu lỗi ổn định.

Với phiên bản ứng dụng có API, cơ sở dữ liệu hoặc tác vụ nền, bộ smoke riêng cần ghi rõ thành phần nào là mô phỏng và thành phần nào là thật. Kết quả của bộ kiểm tra nội bộ không được đổi nhãn thành “đã kiểm tra tích hợp production”. Phạm vi mẫu hiện tại không đưa những thành phần ấy vào điều kiện đạt.

## 5. Hồ sơ kết quả: tách kế hoạch khỏi quan sát

### 5.1. Những trường cần thiết

Một schema hồ sơ nội bộ có thể gồm các nhóm sau. Đây là đề xuất thiết kế cho tình huống, không phải chuẩn đóng gói Python mới.

| Nhóm | Thông tin cần giữ | Vì sao cần |
| --- | --- | --- |
| Ứng viên | Tên tệp, loại artifact, digest kỳ vọng, digest xác minh, digest đã tiêu thụ | Tránh ghép kết quả của tệp khác |
| Kế hoạch | Revision ma trận, revision bộ smoke, revision fixture, mã ô | Tránh trộn các tiêu chí khác nhau |
| Môi trường | Implementation, phiên bản Python đầy đủ, loại bản dựng, OS/version, kiến trúc tiến trình/máy, định danh môi trường | Đối chiếu điều đã kiểm tra với điều đã cam kết |
| Chuẩn bị | Tham chiếu biên bản nguồn artifact, tên/phiên bản distribution, nguồn module và điểm vào | Tránh kiểm tra bản từ checkout hoặc môi trường cũ |
| Lần kiểm tra | Run ID, attempt ID, thời điểm UTC bắt đầu/kết thúc, ca bắt buộc | Phân biệt kiểm tra lại với thay dữ liệu cũ |
| Quan sát | Trạng thái từng ca, mã kết thúc, kết quả thực tế, lý do lỗi hoặc chặn | Giúp xem xét lại kết luận |
| Chứng cứ | Tham chiếu log thô, checksum log, manifest của bundle, thông tin che dữ liệu | Phát hiện mất hoặc thay đổi chứng cứ |
| Quyết định | Kết luận của ô, người/quy trình xem xét, lý do ngoại lệ nếu có | Có trách nhiệm giải trình cho kết luận tổng hợp |

Digest của log và digest của wheel phải nằm ở các trường riêng. Checksum log giúp đối chiếu đúng tệp chứng cứ, không làm log tự động đáng tin hoặc chứng minh ứng dụng đã đạt. Cũng không nên dùng một giá trị rỗng cho cả “không có stderr” và “chưa thu thập stderr”.

### 5.2. Phiếu mẫu chưa chạy cho C01

Đối tượng sau chỉ là **khung dữ liệu chưa thực thi**. Các giá trị `null` biểu thị chưa có quan sát. Trường `expected` chứa kỳ vọng; không được sao chép nó sang `observed` để điền cho đủ biểu mẫu.

```json
{
  "fixture_only": true,
  "record_kind": "planned-attempt",
  "run_id": null,
  "attempt_id": null,
  "cell_id": "C01",
  "matrix_revision": "stock-matrix-v1",
  "smoke_spec_revision": "stock-smoke-v1",
  "input_fixture_revision": "stock-fixture-v1",
  "expected": {
    "artifact_filename": "so_tay_kho-1.4.0-py3-none-any.whl",
    "artifact_sha256": "7c4f9b20d8e163a5b6c0924df1a837e0c4b57d609e8f12a3b0d5c761e49a028f",
    "implementation": "cpython",
    "python_minor": "3.11",
    "build_variant": "standard-gil",
    "os": "Ubuntu",
    "os_version": "22.04",
    "process_arch": "x86_64",
    "required_cases": ["S00", "S01", "S02", "S03", "S04", "S05", "S06"]
  },
  "observed": {
    "verified_artifact_sha256": null,
    "consumed_artifact_sha256": null,
    "preparation_record_ref": null,
    "python_full_version": null,
    "implementation": null,
    "build_variant": null,
    "os": null,
    "os_version": null,
    "process_arch": null,
    "host_arch": null,
    "environment_ref": null,
    "distribution_version": null,
    "module_origin": null,
    "started_at_utc": null,
    "finished_at_utc": null,
    "case_results": null,
    "evidence_bundle_ref": null
  },
  "status": "NOT_RUN",
  "reason": "Ho so ke hoach; chua co ket qua quan sat"
}
```

Phiếu C02–C09 cần kỳ vọng riêng theo ma trận. Không nhân bản C01 rồi giữ nguyên thông tin interpreter hoặc OS khi tổng hợp. Một phiếu có `status=PASS` nhưng thiếu phần quan sát hoặc thiếu kết quả một ca bắt buộc là hồ sơ không hợp lệ, không phải “đạt nhưng chưa đủ log”.

Trong hồ sơ hoàn thành thực tế, từng phần tử của `case_results` cần có mã ca, kỳ vọng áp dụng, quan sát, trạng thái và tham chiếu chứng cứ của chính ca đó. Bộ tổng hợp phải từ chối mã ca lạ, thiếu ca và ghi đè hai attempt thành một. Các trường quan trọng không được nhận `null` khi kết luận đạt.

### 5.3. Tổ chức chứng cứ và giới hạn riêng tư

Một bundle theo run nên giữ bản chụp manifest ứng viên, kế hoạch ma trận, mô tả fixture, hồ sơ từng ô, biên bản chuẩn bị môi trường và log đã phân loại. Báo cáo tổng hợp tham chiếu các bản ghi ấy bằng định danh bền vững. Chỉ lưu một ảnh chụp bảng xanh sẽ làm mất khả năng trả lời “ô nào, lần nào, tệp nào?”.

Không đưa token, biến môi trường đầy đủ, đường dẫn riêng tư của người dùng hay dữ liệu sản xuất vào log chỉ để có thêm chứng cứ. Fixture đã đủ nhỏ và không cần bí mật. Nếu cần che thông tin trong một bản sao log, ghi rõ bản đã che cùng quan hệ với bản gốc được bảo vệ; không sửa nội dung rồi vẫn dùng checksum cũ. Quyền xem và thời gian lưu cần phù hợp với người được phép kiểm tra hồ sơ.

Khi kiểm tra lại, tạo attempt mới và tham chiếu attempt trước, giữ nguyên nguyên nhân kiểm tra lại. Không xóa lần lỗi chỉ vì lần sau trông tốt hơn. Nếu thay đổi môi trường hoặc bộ kiểm tra để xử lý lỗi, phải ghi lại thay đổi đó, tránh gọi mọi trường hợp là lỗi chập chờn.

## 6. Quy tắc kết luận và tổng hợp ma trận

### 6.1. Trạng thái có ý nghĩa khác nhau

| Trạng thái | Ý nghĩa trong hồ sơ của bài | Có được tính là đạt không? |
| --- | --- | --- |
| NOT_RUN | Chưa có lần kiểm tra cung cấp quan sát | Không |
| BLOCKED | Chưa đủ điều kiện kiểm tra hoặc chứng cứ không hợp lệ, ví dụ sai digest, thiếu môi trường | Không |
| FAIL | Đủ điều kiện kiểm tra nhưng ít nhất một hành vi bắt buộc không khớp kỳ vọng | Không |
| PASS | Đủ điều kiện, đủ ca, quan sát phù hợp và chứng cứ đầy đủ cho đúng artifact | Có |
| NOT_APPLICABLE | Không thuộc phạm vi theo kế hoạch đã phê duyệt, có lý do rõ | Không phải kết quả đạt |

Nếu A không khớp digest đã tiêu thụ, kết luận là **BLOCKED đối với việc kiểm chứng A**, dù một chương trình nào đó có thể đã cho ra số sáu. Giữ dữ liệu ấy để điều tra nhưng không tính vào ma trận A. Nếu đủ điều kiện của A mà S04 không có tài nguyên, đó là FAIL của ứng viên trên ô tương ứng.

Nếu môi trường mất khả dụng trước khi thu đủ quan sát, ghi BLOCKED với phần đã có. Nếu ứng dụng thật sự vượt giới hạn đã định nghĩa trong một lần kiểm tra hợp lệ, ghi FAIL của ca theo chính sách timeout, kèm chứng cứ và khả năng điều tra thêm. Không gộp hai nguyên nhân chỉ vì cả hai đều kết thúc bằng việc dừng.

### 6.2. Điều kiện đạt của ứng viên mẫu

Với `stock-matrix-v1`, kết luận “smoke matrix đạt cho A” chỉ hợp lệ khi:

1. Đủ chín mã ô C01–C09, không thiếu và không dùng bản ghi trùng ô để bù cho ô khác.
2. Mỗi ô có một attempt được chọn rõ ràng, đáp ứng đúng môi trường cam kết.
3. Digest xác minh và digest đã tiêu thụ của mỗi attempt đều khớp A, có chuỗi chứng cứ hợp lệ.
4. Tất cả S00–S06 trong từng ô đều đạt; fixture và revision bộ smoke nhất quán.
5. Báo cáo tổng hợp có thể truy ngược về quan sát và chứng cứ của các attempt đó.

Tử số là số ô PASS hợp lệ; mẫu số là **9 ô bắt buộc**. Tám ô PASS và một ô BLOCKED vẫn là tám trên chín, chưa đạt cổng. Không xóa ô chặn khỏi mẫu số để thành “100% các ô đã chạy”. Có thể báo riêng tiến độ, nhưng không đánh tráo tiến độ với phạm vi đã kiểm chứng.

Trong bài, tất cả các phiếu vẫn là NOT_RUN nên không có kết luận đạt cho A. Có đủ thiết kế không đồng nghĩa đã có chứng cứ thực thi.

Không tự chuyển một ô bắt buộc thành NOT_APPLICABLE sau khi thấy lỗi. Thay đổi phạm vi hỗ trợ phải là quyết định riêng, có revision và người chịu trách nhiệm. Báo cáo cũ giữ nguyên phạm vi cũ; không sửa lịch sử để nó khớp chính sách mới.

## 7. Sản phẩm mẫu: báo cáo kế hoạch gắn với digest A

### Kịch bản đầu-cuối

Nhóm cần bàn giao một báo cáo ngoại tuyến cho ứng viên A trước khi có bất kỳ môi trường chạy nào. Đầu vào là manifest ở mục 3.1, chín ô C01–C09 của `stock-matrix-v1` và các phiếu chưa có quan sát. Đầu ra cần nêu đủ từng ô, digest kỳ vọng đầy đủ, số ô đạt hợp lệ và quyết định chưa đủ điều kiện. Không được tạo log, phiên bản patch hay checksum chứng cứ giả để lấp chỗ trống.

Đoạn Python hoàn chỉnh dưới đây là **mẫu mã để đọc, không yêu cầu thực thi**. Nó chỉ lập báo cáo từ dữ liệu giả định trong bộ nhớ, không cài gói, không gọi CLI, không mở tệp hay kết nối mạng. Đây là bộ tổng hợp thận trọng cho hồ sơ chưa chạy, **không phải công cụ xác minh một lần chạy thành công**: nhánh có quan sát vẫn bị chặn nếu chưa qua quy trình duyệt chứng cứ ở mục 6.

```python
import json

ARTIFACT = {
    "filename": "so_tay_kho-1.4.0-py3-none-any.whl",
    "sha256": "7c4f9b20d8e163a5b6c0924df1a837e0c4b57d609e8f12a3b0d5c761e49a028f",
}
REQUIRED_CELLS = tuple(f"C{i:02d}" for i in range(1, 10))


def summarize_plans(records):
    by_cell = {}
    for record in records:
        cell = record["cell_id"]
        if cell not in REQUIRED_CELLS or cell in by_cell:
            raise ValueError("UNKNOWN_OR_DUPLICATE_CELL")
        by_cell[cell] = record
    if set(by_cell) != set(REQUIRED_CELLS):
        raise ValueError("INCOMPLETE_MATRIX")

    cells = []
    for cell in REQUIRED_CELLS:
        observed = by_cell[cell]["observed"]
        if observed is None:
            status, reason = "NOT_RUN", "NO_OBSERVATION"
        elif (
            observed.get("verified_artifact_sha256") != ARTIFACT["sha256"]
            or observed.get("consumed_artifact_sha256") != ARTIFACT["sha256"]
        ):
            status, reason = "BLOCKED", "DIGEST_MISSING_OR_MISMATCH"
        else:
            status, reason = "BLOCKED", "EVIDENCE_REVIEW_REQUIRED"
        cells.append({"cell_id": cell, "status": status, "reason": reason})

    return {
        "fixture_only": True,
        "report_kind": "offline-plan-review",
        "artifact": ARTIFACT.copy(),
        "matrix_revision": "stock-matrix-v1",
        "smoke_spec_revision": "stock-smoke-v1",
        "input_fixture_revision": "stock-fixture-v1",
        "required_cells": len(REQUIRED_CELLS),
        "valid_pass_cells": 0,
        "gate": "NOT_READY",
        "cells": cells,
    }


plans = [{"cell_id": cell, "observed": None} for cell in REQUIRED_CELLS]
print(json.dumps(summarize_plans(plans), ensure_ascii=False, indent=2))
```

Ở đây `observed=None` là dạng rút gọn của nhóm quan sát hoàn toàn `null` trong phiếu mục 5.2, không phải một phiếu đã hoàn thành. Ánh xạ môi trường kỳ vọng của từng mã ô vẫn nằm trong ma trận mục 2.2; không dùng báo cáo tóm tắt thay cho phiếu chi tiết. Đối tượng sau là **đầu ra kỳ vọng được suy luận khi đọc mã**, không phải stdout đã thu thập:

```json
{
  "fixture_only": true,
  "report_kind": "offline-plan-review",
  "artifact": {
    "filename": "so_tay_kho-1.4.0-py3-none-any.whl",
    "sha256": "7c4f9b20d8e163a5b6c0924df1a837e0c4b57d609e8f12a3b0d5c761e49a028f"
  },
  "matrix_revision": "stock-matrix-v1",
  "smoke_spec_revision": "stock-smoke-v1",
  "input_fixture_revision": "stock-fixture-v1",
  "required_cells": 9,
  "valid_pass_cells": 0,
  "gate": "NOT_READY",
  "cells": [
    {"cell_id": "C01", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C02", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C03", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C04", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C05", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C06", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C07", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C08", "status": "NOT_RUN", "reason": "NO_OBSERVATION"},
    {"cell_id": "C09", "status": "NOT_RUN", "reason": "NO_OBSERVATION"}
  ]
}
```

### Phân tích thiết kế và nhánh ngoại lệ

1. **Nối bằng digest đầy đủ:** Báo cáo giữ cả tên wheel và SHA-256 A, không dùng mỗi số phiên bản. Điều này ngăn người đọc gắn nhầm báo cáo kế hoạch sang tệp khác cùng tên.
2. **Đối chiếu tập mã ô trước khi đếm:** Ô lạ, ô trùng và ma trận thiếu bị từ chối bằng lỗi rõ ràng; chín phiếu C01 không thể thay cho chín tổ hợp đã cam kết.
3. **Không nâng kỳ vọng thành quan sát:** Giá trị `None` dẫn đến NOT_RUN, còn digest thiếu hoặc khác dẫn đến BLOCKED. Ngay cả digest khớp cũng chưa tạo PASS, vì cần duyệt môi trường, S00–S06 và chứng cứ thật ngoài phạm vi bộ đọc này.
4. **Giữ quyết định thận trọng:** `valid_pass_cells=0` là chủ ý cho báo cáo hồ sơ chưa chạy. Không tái sử dụng hàm này làm bộ tổng hợp đầy đủ cho các phiếu hoàn thành; bộ đó phải triển khai toàn bộ quy tắc mục 6.

**Ngoại lệ cụ thể:** Nếu một phiếu giả định của C05 có digest xác minh bằng A nhưng digest đã tiêu thụ kết thúc bằng `028e` thay vì `028f` như P2 bên dưới, ô đó phải là BLOCKED với lý do `DIGEST_MISSING_OR_MISMATCH`; tám phiếu còn lại vẫn NOT_RUN. Không sửa digest trong quan sát cho khớp mong muốn. Nếu thiếu C09 hoàn toàn, bộ đọc từ chối với `INCOMPLETE_MATRIX`, không tự điền một ô PASS. Những kết luận này chỉ là phân loại dữ liệu giả định, không chứng minh đã kiểm tra bất kỳ wheel nào.

## Lỗi thường gặp và cách sửa

| Dấu hiệu trong hồ sơ | Rủi ro suy luận | Cách xử lý hồ sơ cần yêu cầu |
| --- | --- | --- |
| Có tên tệp đúng nhưng thiếu digest đã tiêu thụ | Có thể đã kiểm tra wheel khác cùng tên | Chưa kết luận cho A; bổ sung mắt xích nguồn artifact |
| Digest trong báo cáo là digest commit | Nhầm định danh nguồn với định danh tệp | Tách hai trường, dùng digest đúng đối tượng |
| Phiên bản ứng dụng đúng, nguồn module trỏ về checkout | Bỏ qua lỗi đóng gói của sản phẩm phân phối | Không tính phiếu là smoke artifact hợp lệ |
| Kết quả cũ được gắn sang artifact mới | Chứng cứ không còn gắn với đúng byte | Giữ kết quả cũ cho ứng viên cũ; yêu cầu hồ sơ mới cho ứng viên mới |
| Ba bản ghi đều là C01 | Số lượng bản ghi che mất ô chưa kiểm tra | Đối chiếu tập mã ô, không chỉ đếm tệp |
| Mọi ca ghi PASS nhưng không có quan sát | Kế hoạch đã bị trình bày thành kết quả | Từ chối kết luận đạt; giữ trạng thái chưa có chứng cứ |
| Chỉ lưu dòng tổng kết thành công | Không phân biệt được lỗi bị bỏ qua | Yêu cầu trạng thái từng ca và chứng cứ thô liên quan |
| Kết quả wheel Linux được dùng cho wheel Windows riêng | Khác artifact và khác nền tảng | Ánh xạ lại artifact theo từng ô; không tái sử dụng kết luận |
| Bộ smoke thêm ca nhưng kết quả cũ giữ nguyên nhãn revision | Không biết tiêu chí nào đã được áp dụng | Phân tách revision và phạm vi kết quả |

Giữ ranh giới giữa chẩn đoán và sửa sản phẩm. Hồ sơ smoke có thể cho biết lỗi liên quan tới tài nguyên thiếu hoặc nguồn module sai, nhưng không tự chứng minh nguyên nhân sâu xa. Không sửa fixture, đổi đáp án hoặc nới điều kiện đạt chỉ để báo cáo thành công.

## Bài thực hành

Chỉ dùng manifest, ma trận và quy tắc trong bài. Các phiếu yêu cầu dưới đây là tình huống giả định để phân loại, không phải log của một hệ thống thật.

### Đề bài theo độ khó tăng dần

1. Phiếu P1 dành cho C04 có đầy đủ cột kỳ vọng nhưng tất cả trường quan sát để `null`. Người viết muốn ghi PASS vì tên wheel có `any`. Trạng thái nào phù hợp?

   **Đầu ra:** Điền trạng thái, lý do và hai nhóm chứng cứ còn thiếu vào một phiếu hiệu chỉnh, không tự tạo quan sát.
2. Phiếu P2 dành cho C05 dự kiến A, nhưng trường digest đã tiêu thụ được điền chuỗi sau. Có thể dùng phiếu đó cho A không?

   ```text
   7c4f9b20d8e163a5b6c0924df1a837e0c4b57d609e8f12a3b0d5c761e49a028e
   ```

   **Đầu ra:** Lập phiếu đối chiếu digest kỳ vọng A với digest đã tiêu thụ, nêu ký tự khác nhau, trạng thái và cách giữ nguyên dữ liệu để xem xét.

3. Phiếu P3 được đề xuất cho C09 nhưng môi trường ghi macOS 14, x86_64. Phần nào của ma trận vẫn còn thiếu?

   **Đầu ra:** Viết bảng hai dòng so sánh OS và kiến trúc kỳ vọng với dữ kiện P3, rồi nêu quyết định đối với phiếu và ô C09.
4. Phiếu P4 giả định đã đáp ứng toàn bộ điều kiện nguồn gốc và môi trường của C02, nhưng trường đối chiếu S03 nêu `quantity=5` thay cho giá trị kỳ vọng. Quy tắc nào quyết định trạng thái của ô?

   **Đầu ra:** Ghi một dòng kết quả S03 gồm kỳ vọng, quan sát giả định, trạng thái ca và kết luận ô; giải thích dựa trên oracle độc lập.
5. Một bản tổng hợp giả định có tám ô PASS hợp lệ và C07 BLOCKED. Người tổng hợp loại C07 khỏi mẫu số. Kết luận đạt cho cả ma trận có hợp lệ không?

   **Đầu ra:** Lập bản tổng hợp gồm số ô PASS hợp lệ, số ô BLOCKED, mẫu số bắt buộc và quyết định cổng kèm lý do.
6. Nhóm đổi tài nguyên ngôn ngữ trong wheel nhưng giữ nguyên tên `so_tay_kho-1.4.0-py3-none-any.whl`. Nhóm muốn giữ kết luận của A. Cần đối chiếu định danh nào trước?

   **Đầu ra:** Viết quy tắc xử lý hai nhánh digest khớp/khác A và danh sách hồ sơ phải giữ hoặc lập mới; không tự giả định digest mới hay rằng mọi revision đều đổi.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

### Tự đối chiếu

1. P1 là NOT_RUN, lý do chưa có quan sát. Còn thiếu nhóm chứng cứ nguồn artifact đã xác minh/tiêu thụ và nhóm quan sát môi trường cùng kết quả S00–S06. Tag là khai báo tương thích, không cung cấp quan sát cho bất kỳ ca nào; giữ các trường chưa biết là `null`.
2. Không. Chuỗi của P2 khác digest A ở ký tự cuối. Đối với cổng kiểm chứng A, hồ sơ bị BLOCKED do không gắn đúng artifact. Không sửa chuỗi để ép khớp; phải làm rõ tệp đã tiêu thụ.
3. Bảng đối chiếu: OS kỳ vọng macOS 14, P3 macOS 14, khớp; kiến trúc kỳ vọng arm64, P3 x86_64, không khớp. P3 bị BLOCKED đối với C09 vì sai môi trường; C09 vẫn chưa có chứng cứ hợp lệ. Không suy ra cả nền tảng macOS đạt từ nhãn OS chung.
4. Dòng kết quả: S03, `expected.quantity=6`, `observed.quantity=5` theo giả định, trạng thái ca FAIL, kết luận C02 FAIL. Theo giả thiết đủ điều kiện kiểm tra, S03 không khớp oracle có tổng số lượng 6 nên ô là FAIL. Việc tính tay đáp án độc lập giúp tránh sao chép cùng một lỗi từ ứng dụng sang kỳ vọng.
5. Không. Bản tổng hợp đúng là `valid_pass_cells=8`, `blocked_cells=1`, `required_cells=9`, `gate=NOT_READY`. Hợp đồng yêu cầu chín ô; tám ô hợp lệ trên chín chưa đạt. C07 không trở thành ngoài phạm vi chỉ vì bị chặn.
6. Phải đối chiếu digest của toàn bộ wheel với manifest A. Nếu digest khớp, định danh byte vẫn là A nhưng không vì thế biến các phiếu NOT_RUN thành PASS; cần làm rõ tuyên bố đã đổi tài nguyên. Nếu digest khác, đó là artifact khác cho mục đích kiểm chứng; giữ manifest và các attempt cũ cho A, lập manifest ứng viên mới và hồ sơ kiểm chứng mới gắn với digest mới. Chỉ đổi revision ma trận/bộ smoke/fixture nếu chính nội dung tương ứng thay đổi. Tên và phiên bản giữ nguyên không chuyển được chứng cứ cũ sang tệp mới.

</details>

## Câu hỏi tự kiểm tra

1. `Requires-Python`, tag `py3-none-any` và một ô smoke PASS trả lời ba câu hỏi khác nhau như thế nào?
2. Vì sao digest wheel, digest commit, mục `RECORD` và checksum log không thể dùng thay thế nhau?
3. S00 đã kiểm tra digest thì vì sao vẫn cần S01 kiểm tra nguồn module?
4. Khi nào timeout là FAIL, khi nào việc dừng lại dẫn đến BLOCKED?
5. Vì sao phải tạo attempt mới và giữ attempt lỗi thay vì sửa phiếu cũ thành xanh?
6. `null` ở stderr khác gì với stderr đã thu thập nhưng rỗng, và điều đó ảnh hưởng thế nào tới việc kết luận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `Requires-Python` khai báo phạm vi phiên bản interpreter; tag wheel khai báo tương thích ở các trục Python/ABI/nền tảng; PASS là kết luận từ một bộ quan sát đủ điều kiện trên một ô cụ thể. Khai báo không thay thế chứng cứ của lần kiểm tra.
2. Bốn định danh băm các đối tượng khác nhau: archive phân phối, dữ liệu nguồn, tệp bên trong distribution theo quy tắc `RECORD` và tệp chứng cứ log. Chúng bổ sung khả năng truy vết, nhưng chỉ digest của archive mới định danh đúng wheel A trong cổng này.
3. Digest tệp đã chuẩn bị không bảo đảm tiến trình nạp module từ đó. S01 phát hiện checkout hoặc bản editable che khuất sản phẩm phân phối; thiếu bước này có thể bỏ qua lỗi tài nguyên hay đóng gói.
4. Ứng dụng vượt ngân sách đã định trong môi trường đủ điều kiện là FAIL của ca theo chính sách timeout. Môi trường mất khả dụng khiến chưa thu đủ quan sát là BLOCKED; phải giữ chứng cứ và lý do để phân biệt hai nguyên nhân.
5. Mỗi attempt là một sự kiện có môi trường, thời điểm và chứng cứ riêng. Ghi đè làm mất lịch sử lỗi và che thay đổi; tạo attempt mới giữ được quan hệ kiểm tra lại cùng lý do chọn kết quả cho bản tổng hợp.
6. `null` nghĩa là chưa có dữ kiện thu thập; chuỗi rỗng chỉ có nghĩa không có nội dung sau khi đã thu thập thành công và ghi nhận việc ấy. Nhầm hai trạng thái có thể biến thiếu chứng cứ thành thành công, nên không kết luận PASS khi trường bắt buộc vẫn chưa được quan sát.

</details>

## Checklist nghiệm thu

Đây là checklist **rà soát thiết kế và hồ sơ ngoại tuyến**, không phải xác nhận ứng dụng đã chạy đạt hoặc được phép phát hành.

- [ ] Ma trận liệt kê đúng C01–C09, không trùng mã, đủ ba nhánh CPython và ba đích OS/kiến trúc đã cam kết.
- [ ] Manifest giữ tên wheel và toàn bộ SHA-256 A; digest wheel không bị thay bằng digest commit hoặc checksum log.
- [ ] Phiếu tách digest kỳ vọng, digest xác minh và digest đã tiêu thụ; quy tắc chặn khi thiếu/khác được viết rõ.
- [ ] Thiết kế có biên bản nguồn artifact, nguồn module và điểm vào để phát hiện nạp nhầm checkout/bản editable.
- [ ] Mẫu phiếu có trường implementation, phiên bản đầy đủ, biến thể bản dựng, OS và kiến trúc; chưa chạy thì để quan sát `null`.
- [ ] Mỗi ô yêu cầu đủ S00–S06 và giữ revision ma trận, bộ smoke cùng fixture; không tái dùng kết quả sai revision.
- [ ] Oracle S03 ghi rõ ba số nguyên 3, 6, 2; S04 yêu cầu tài nguyên đóng gói, không lấy từ checkout hoặc mạng.
- [ ] S05 có kỳ vọng mã kết thúc 2, `INVALID_QUANTITY` và không sinh báo cáo thành công hay sửa nguồn.
- [ ] Chính sách 20 giây phân biệt timeout của ứng dụng với sự cố môi trường và yêu cầu giữ chứng cứ khi dừng.
- [ ] Bản tổng hợp giữ mẫu số 9, không tính BLOCKED/NOT_RUN là PASS và không tự loại ô bắt buộc khỏi phạm vi.
- [ ] Thiết kế bundle có tham chiếu log/checksum riêng, giữ attempt trước và quy tắc che bí mật/quyền xem phù hợp.
- [ ] Mọi đầu ra của fixture được ghi là kỳ vọng/giả định; báo cáo kế hoạch vẫn NOT_RUN, không tuyên bố đã kiểm tra hay phát hành.

## 8. Điểm cần ghi nhớ

Một cổng smoke đáng tin cần trả lời được ba câu cùng lúc: **đã kiểm tra tệp nào, ở môi trường nào, với kỳ vọng nào**. Ma trận định nghĩa phạm vi; ca kiểm tra định nghĩa tiêu chí; chuỗi chứng cứ nối kết luận với đúng artifact. Thiếu một trong ba, bảng tổng hợp xanh không đủ làm căn cứ.

Đối với fixture của bài, sản phẩm của việc học là ma trận chín ô, oracle của bộ dữ liệu và khung hồ sơ NOT_RUN. Chúng là kế hoạch kiểm chứng có thể xem xét, không phải tuyên bố đã chạy thử, đã tương thích thực tế hay đã sẵn sàng phát hành.

## Tài liệu tham khảo

- [PyPA — Core metadata, Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python)
  Tra cứu ý nghĩa khai báo phiên bản Python, phân biệt metadata với chứng cứ kiểm tra thực tế.
- [PyPA — Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/)
  Tra cứu ba thành phần Python, ABI và nền tảng của tag wheel, tránh hiểu `any` là đã kiểm tra mọi môi trường.
- [PyPA — Binary distribution format, thư mục .dist-info](https://packaging.python.org/en/latest/specifications/binary-distribution-format/#the-dist-info-directory)
  Tra cứu `METADATA`, `WHEEL` và `RECORD`, đặc biệt ranh giới giữa toàn vẹn tệp bên trong và digest của archive.
- [Python 3.13 — sys.version_info](https://docs.python.org/3.13/library/sys.html#sys.version_info)
  Tra cứu cách mô tả phiên bản interpreter và thông tin implementation khi thiết kế trường nhận diện môi trường.
