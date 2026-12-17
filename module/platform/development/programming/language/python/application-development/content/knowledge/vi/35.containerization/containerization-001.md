# Xây dựng image ứng dụng Python và lựa chọn base image

> **Trọng tâm bài học:** Thiết kế gói container cho CLI Python chỉ đọc CSV thuộc sở hữu của nhóm, từ hợp đồng đầu vào đến lựa chọn base và giới hạn context. **Nguyên tắc cốt lõi:** Chọn nền theo tính tương thích và đầu vào có thể nhận diện; luôn tách kết quả suy luận tĩnh khỏi bằng chứng thực thi hoặc tái lập image.

## Mục tiêu học tập

- Phân biệt image, container, wheel và vai trò kernel của máy chủ.
- Đối chiếu CPython, ABI, libc và kiến trúc khi đánh giá một họ base Python.
- Giải thích từng chỉ thị trong Dockerfile mẫu và giới hạn của `USER`, `COPY --chmod`, `ENTRYPOINT`.
- Tính đầu ra dự kiến của fixture CSV bằng tay và nhận diện trường hợp dữ liệu ngoài hợp đồng.
- Lập danh sách đầu vào, thông tin base còn thiếu và bằng chứng cần có cho một tuyên bố tái lập có giới hạn.

## Phạm vi bài học

Trong module phát triển ứng dụng Python, container hóa là bước đóng gói chương trình cùng môi trường người dùng cần thiết để bàn giao. Bài này tập trung vào lựa chọn base image và thiết kế Dockerfile cho một CLI nội bộ, chỉ đọc dữ liệu mẫu do nhóm sở hữu.

Sau bài học, bạn có thể phân biệt image với container, giải thích đánh đổi giữa các họ base Python, đọc một Dockerfile tối giản và xác định bằng chứng cần có trước khi tuyên bố môi trường có thể tái lập.

**Đây là bài đọc và phân tích tĩnh.** Mọi cây thư mục, mã nguồn, Dockerfile và đầu ra dưới đây đều là tài liệu minh họa. Không tạo hay chạy fixture, không build hoặc tải image, không cài gói, không phát hành và không kết nối hệ thống bên ngoài. Không có dịch vụ web, cổng mạng hay thông tin đăng nhập trong tình huống. Các liên kết tài liệu chỉ dùng để đối chiếu kiến thức.

## 1. Image đóng gói điều gì?

Image là gói gồm các lớp filesystem và cấu hình khởi động; container là tiến trình được tạo từ image với trạng thái thực thi riêng. Container Linux dùng kernel của môi trường chủ, không mang theo một kernel Linux riêng như máy ảo. Vì vậy, đóng gói không đồng nghĩa với chạy được trên mọi hệ điều hành hay kiến trúc. [Docker: khái niệm container và image](https://docs.docker.com/learn/content/what-is-a-container/)

Với ứng dụng Python, hãy phân biệt ba lớp:

| Lớp | Ví dụ trong ứng dụng | Trách nhiệm cần làm rõ |
| --- | --- | --- |
| Mã và dữ liệu ứng dụng | Script, package, tài nguyên mẫu | Đúng bản sửa đổi, đúng nội dung được phép bàn giao |
| Môi trường người dùng | CPython, thư viện chuẩn, thư viện Python và thư viện hệ thống | Tương thích với mã và các artifact đã chọn |
| Môi trường thực thi | Kernel, kiến trúc, quyền, giới hạn tài nguyên | Không được giả định chỉ từ tên image |

Một wheel là artifact phân phối package Python; image là artifact đóng gói môi trường ứng dụng. Chúng không thay thế vai trò của nhau. Một CLI nhỏ chỉ dùng thư viện chuẩn có thể được mô tả bằng cách chép script vào image. Khi ứng dụng lớn hơn, nhóm có thể chọn bàn giao wheel đã duyệt thay vì toàn bộ checkout.

Trường hợp ở đây không cần WSGI/ASGI, cơ sở dữ liệu hay tác vụ nền. Thêm các thành phần đó chỉ để “giống production” sẽ làm lệch bài toán và tăng số đầu vào phải quản lý.

## 2. Chọn base theo yêu cầu, không theo tên gọi hấp dẫn

### Các họ image Python thường gặp

Tài liệu Docker Official Image phân biệt bản mặc định dựa trên `buildpack-deps`, bản `slim` giữ ít gói Debian hơn, và bản Alpine dùng musl thay vì glibc. Tên suite Debian trong tag giúp mô tả nền hệ điều hành. [Mô tả chính thức các biến thể Python](https://github.com/docker-library/docs/blob/master/python/README.md#image-variants)

| Họ base | Ý nghĩa khi lựa chọn |
| --- | --- |
| Python bản mặc định | Có nhiều gói nền phổ biến hơn; không mặc định cần tất cả cho runtime |
| Python slim trên Debian | Điểm xuất phát hợp lý khi đã biết rõ các thư viện cần thiết |
| Python trên Alpine | Cần đánh giá tương thích musl, không chỉ nhìn dung lượng base |

Không có kết luận “Alpine luôn làm ứng dụng nhỏ nhất” hay “slim chạy được mọi package”. Dung lượng cuối còn phụ thuộc những gì ứng dụng phải bổ sung. Với fixture thư viện chuẩn của bài, chọn họ Python slim trên Debian là **quyết định thiết kế minh họa**, không phải kết quả benchmark hoặc khuyến nghị cho mọi dự án.

### Tương thích không chỉ là cùng phiên bản Python

Wheel có các tag thể hiện Python, ABI và nền tảng. Họ `manylinux` hướng tới nền glibc, còn `musllinux` hướng tới musl; tên kiến trúc cũng quan trọng. Wheel native cho một nền không thể được coi là artifact dùng chung cho mọi nền. Ngay cả wheel thuần Python vẫn phải đáp ứng yêu cầu phiên bản Python và phụ thuộc của package. [Đặc tả platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/)

Do đó, trước một phụ thuộc có phần mở rộng native, câu hỏi đúng là: “Có artifact đã duyệt tương thích với CPython, ABI, libc và kiến trúc đích không?” Chỉ biết “máy tôi cài được” chưa trả lời câu hỏi này. Bài không yêu cầu thử cài hay biên dịch để tìm câu trả lời.

### Một lựa chọn base cần được mô tả đủ

Một hồ sơ lựa chọn nên ghi rõ: nguồn phát hành, phiên bản CPython chính xác, biến thể hệ điều hành, nền tảng đích, digest và lý do chọn. Không dùng từ “mới nhất” thay cho phiên bản.

Tag là tên có thể được trỏ lại; ngay cả tag chứa phiên bản cũng không chứng minh nội dung bất biến. Digest giúp cố định nội dung được tham chiếu nhưng không tự chứng minh nguồn đáng tin, không có lỗi hoặc còn được hỗ trợ. Cố định digest cũng có nghĩa là bản vá mới không tự đi vào đầu vào đã khóa; nhóm phải chủ động xét duyệt thay đổi. [Docker: cố định phiên bản base image](https://docs.docker.com/build/building/best-practices/#pin-base-image-versions)

Với image đa nền tảng, một tham chiếu có thể trỏ tới danh sách manifest cho nhiều nền. Vì vậy, hồ sơ cần phân biệt digest của danh sách với digest manifest ứng với nền được chọn. Cùng tham chiếu đa nền không có nghĩa filesystem trên `linux/amd64` và `linux/arm64` giống hệt nhau. [Docker: image đa nền tảng](https://docs.docker.com/build/building/multi-platform/#difference-between-single-platform-and-multi-platform-images)

Trong bài, nền đích giả định là **Linux amd64**. Không có phiên bản patch, suite hoặc digest thực tế nào được lựa chọn hay xác nhận khả dụng. Mọi chỗ giữ chỗ đều cố ý để trống thông tin chưa có.

### Sơ đồ rà soát lựa chọn base

Sơ đồ biểu diễn việc đọc hồ sơ thiết kế, không phải quy trình tải hoặc build image. Nhánh thiếu dữ kiện là kết quả hiện tại của bài.

```mermaid
flowchart TD
    A["Hợp đồng CLI và CSV cố định"] --> B["Xác định CPython và thư viện chuẩn cần dùng"]
    B --> C["Nền đích giả định: Linux amd64"]
    C --> D["Đề xuất họ Python slim trên Debian"]
    D --> E{"Hồ sơ base có đủ dữ kiện đã duyệt?"}
    E -->|Chưa đủ| F["Ghi rõ patch, suite, digest còn thiếu"]
    E -->|Đủ dữ kiện trong hồ sơ| G["Đối chiếu context, quyền đọc và công cụ"]
    F --> H["Kết luận có giới hạn: chưa chứng minh thực thi"]
    G --> H
```

## 3. Sản phẩm mẫu: fixture CLI ngoại tuyến, có đầu vào và đầu ra cố định

Nhóm sở hữu một tiện ích đếm số dòng hàng và tổng số lượng trong dữ liệu mẫu. Dữ liệu hoàn toàn giả lập, không chứa thông tin khách hàng. Tiện ích không nhận đường dẫn tùy ý, không đọc biến môi trường và không gọi chương trình con.

Cây thư mục **minh họa**, không phải các tệp đã được tạo:

```text
owned-inventory-cli/
├── Dockerfile
├── .dockerignore
├── cli.py
└── inventory.csv
```

Nội dung `inventory.csv`:

```csv
sku,quantity
NOTEBOOK,2
PEN,3
ERASER,4
```

Nội dung `cli.py` để đọc hiểu, không thực thi:

```python
import csv
import json
from pathlib import Path


def main():
    data_path = Path(__file__).with_name("inventory.csv")
    with data_path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))

    result = {
        "items": sum(int(row["quantity"]) for row in rows),
        "rows": len(rows),
    }
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Từ nội dung có thể suy luận bằng tay: có ba dòng dữ liệu, tổng số lượng là `2 + 3 + 4 = 9`. Đầu ra **dự kiến**, nếu chương trình được thực thi trong một môi trường phù hợp và đọc đúng fixture, là:

```text
{"items":9,"rows":3}
```

Có một ký tự xuống dòng ở cuối do `print`. Mã thoát dự kiến là `0` khi hoàn tất bình thường; đây không phải mã thoát đã quan sát. Fixture không cung cấp hợp đồng xử lý CSV tổng quát: dữ liệu thiếu cột hoặc lượng không phải số nằm ngoài tình huống. Không suy rộng đầu ra này sang dữ liệu khác.

Chương trình chỉ cần CPython và thư viện chuẩn. Không có phụ thuộc ứng dụng bên thứ ba cần cài thêm. Điều này **không** có nghĩa base image không chứa gói bên thứ ba hay thư viện hệ thống; kiểm kê môi trường nền là một việc khác.

## 4. Đọc thiết kế Dockerfile tối giản

### Dockerfile dạng mẫu

Mẫu sau cố ý **không thể dùng nguyên xi**: các giá trị trong dấu `<...>` chưa được cung cấp. Đây không phải tên tag hay digest thực, cũng không phải chỉ dẫn đi tìm hoặc tải chúng.

```dockerfile
# Mau phan tich tinh cho Linux; khong build.
FROM python:<CPYTHON_PATCH>-slim-<DEBIAN_SUITE>@sha256:<APPROVED_BASE_DIGEST>

WORKDIR /app
COPY --chmod=0444 cli.py inventory.csv ./
USER 10001:10001
ENTRYPOINT ["python", "-B", "/app/cli.py"]
```

`FROM` xác định base; `WORKDIR` đặt thư mục làm việc; `COPY` chép hai tệp được nêu tên. `COPY --chmod` dạng bát phân cần Dockerfile frontend từ **1.2** và không dùng cho Windows containers. Tệp sao chép có UID/GID mặc định `0:0`. `USER` chọn UID/GID mặc định, không tạo tài khoản. `ENTRYPOINT` dạng JSON không tự khởi động shell; khi khai báo nó, `CMD` kế thừa từ base được xóa. [Dockerfile reference: COPY, USER và ENTRYPOINT](https://docs.docker.com/reference/dockerfile/)

Cờ CPython `-B` ngăn ghi tệp bytecode `.pyc` khi import; nó không cấm mọi hoạt động ghi tệp của ứng dụng. [CPython: tùy chọn -B](https://docs.python.org/3/using/cmdline.html#cmdoption-B)

Các lựa chọn trong tình huống có chủ đích:

- Chỉ nêu `cli.py` và `inventory.csv`, không chép toàn bộ kho mã.
- Hai tệp có mode `0444` để đọc, không cần bit thực thi vì được interpreter đọc.
- UID/GID `10001:10001` không sở hữu mã. Fixture không cần ghi vào `/app` hoặc tra cứu tên tài khoản.
- Không có bước cài phụ thuộc vì fixture không cần; không thêm trình biên dịch hay công cụ tải dữ liệu.
- Không có cấu hình cổng mạng, volume hay dịch vụ chạy lâu dài.

Quyền đọc tệp chỉ có ích khi các thư mục cha cho phép UID đó đi qua. Vì chưa chọn base và chưa tạo image, quyền truy cập `/app`, sự hiện diện của interpreter cùng cấu hình kế thừa vẫn là **điều kiện phải xác nhận trong công việc được phép sau này**, không phải bằng chứng đã có.

### Giới hạn của những gì Dockerfile thể hiện

Mẫu chỉ biểu diễn cách sắp xếp đầu vào. Việc không thấy câu lệnh tải gói không chứng minh một quy trình build ngoại tuyến: quá trình phân giải base, frontend hoặc cấu hình kế thừa có thể phát sinh yêu cầu khác. Muốn thiết kế ngoại tuyến thực sự, mọi artifact nền và công cụ cần thiết phải đã được lưu trữ, xét duyệt và khả dụng tại chỗ theo quy trình của nhóm.

Không có bước nào ở bài này kiểm tra điều kiện đó bằng thực thi. Cũng không được kết luận “an toàn” chỉ vì có `USER`: quyền mặc định trong image không thay thế kiểm soát môi trường chạy.

### Giới hạn build context

Build context là tập đầu vào mà builder có thể tiếp cận; `.dockerignore` loại bớt tệp khỏi context. Với cây thư mục nhỏ ở trên, có thể mô tả chính sách chỉ cho phép các tệp cần thiết:

```dockerignore
*
!Dockerfile
!.dockerignore
!cli.py
!inventory.csv
```

Các quy tắc phủ định phía sau cho phép lại bốn tên ở gốc context. Mẫu này không tự bao phủ một layout lồng thư mục khác. [Docker: build context và .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files)

Đối với tình huống, cả dữ liệu cá nhân, khóa truy cập, môi trường ảo cục bộ và lịch sử kho mã đều không thuộc đầu vào bàn giao. Không đưa tệp nhạy cảm vào context rồi trông chờ một bước xóa ở phía sau. Ở đây không có bí mật cần đưa vào image bằng bất kỳ hình thức nào.

### Khép kín kịch bản và phân tích thiết kế

Sản phẩm mẫu gồm đủ bốn nội dung minh họa: `cli.py`, `inventory.csv`, `Dockerfile` và `.dockerignore` ở hai mục trên. Luồng đầu-cuối là nhận CSV mẫu của nhóm, suy luận mã đếm ba dòng/tổng chín đơn vị, mô tả cách đặt đúng hai tệp vào môi trường Python và bàn giao hồ sơ có ghi giới hạn bằng chứng. CLI có mã đầy đủ; phần container vẫn là thiết kế chờ thông tin base, không phải image đã tạo.

| Điểm bàn giao | Kết quả cụ thể của kịch bản |
| --- | --- |
| Đầu vào nghiệp vụ | Ba SKU `NOTEBOOK`, `PEN`, `ERASER`, lượng lần lượt `2`, `3`, `4` |
| Đầu ra dự kiến | Stdout `{"items":9,"rows":3}` kèm xuống dòng; mã thoát bình thường dự kiến `0` |
| Cấu trúc gói | Hai tệp ứng dụng được nêu tên; không có dependency ứng dụng ngoài thư viện chuẩn |
| Giới hạn nghiệm thu | Chưa chọn patch/suite/digest, chưa xác nhận quyền thư mục, chưa có stdout quan sát hoặc image |

Ba điểm phân tích thiết kế cần giữ khi đánh giá sản phẩm:

1. **Đường dẫn gắn với script:** `Path(__file__).with_name("inventory.csv")` biểu diễn dữ liệu đi kèm mã, không dựa vào thư mục làm việc của người gọi. Hợp đồng không mở rộng thành công cụ đọc tệp tùy ý.
2. **Một stage và không cài thêm gói:** Với thư viện chuẩn, thêm bước chuẩn bị artifact không giải quyết nhu cầu nào hiện hữu. Khi hợp đồng phụ thuộc thay đổi, phải xét lại thiết kế, không tự coi quyết định này là quy tắc chung.
3. **Context hẹp và quyền đọc tách khỏi quyền sở hữu:** Chỉ đưa hai tệp cần thiết vào gói; UID ứng dụng không cần sở hữu hoặc sửa chúng. Vẫn phải phân biệt mode tệp với quyền đi qua thư mục cha, nên thiết kế chưa đủ làm bằng chứng quyền truy cập thực tế.

**Nhánh ngoại lệ tĩnh:** Nếu dòng cuối thành `ERASER,bốn`, lời gọi `int` trong biểu thức tính tổng không chuyển được chuỗi đó; theo mã, dự kiến phát sinh `ValueError` trước `print`, không tạo JSON thành công. Đây là suy luận, không phải log đã quan sát. Người rà soát phải đánh dấu dữ liệu ngoài hợp đồng, yêu cầu sửa dữ kiện hoặc có hợp đồng xử lý lỗi riêng; không tự thay bằng `0` hay ghi rằng container đã kiểm thử lỗi. Mã gốc được giữ nguyên và bài không thực thi nhánh này.

## 5. Phụ thuộc và nhiều giai đoạn: chỉ thêm khi có nhu cầu

Đóng gói ứng dụng có phụ thuộc phức tạp hơn fixture, nhưng không phải vì vậy mà cần thêm phụ thuộc vào ví dụ này.

Ở mức thiết kế, một hồ sơ artifact ứng dụng có thể gồm wheel của chính dự án, tập wheel phụ thuộc đã xét duyệt, phiên bản chính xác, hash và nền tảng tương thích. “Khóa phiên bản” và “lưu đủ artifact” là hai việc khác nhau. Một danh sách phiên bản không bảo đảm những tệp tương ứng luôn có sẵn. pip trình bày nhiều mức lặp lại của cài đặt, từ cố định phiên bản tới lưu trữ tập wheel. [pip: repeatable installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/)

Nếu dùng cơ chế kiểm tra hash của pip trong quy trình riêng, mọi requirement và phụ thuộc phải được cố định và có hash. Chính sách chỉ nhận wheel tránh nhận source distribution, nhưng wheel đúng hash vẫn cần được tin cậy và đánh giá nội dung; hash không thay cho xét duyệt. Không có lệnh cài đặt hay wheel thật trong bài này. [pip: secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/)

**Multi-stage** là cách chia giai đoạn chuẩn bị artifact và giai đoạn runtime, chỉ chuyển đầu ra cần thiết sang giai đoạn cuối. Nó có thể giúp tránh đưa công cụ build vào runtime. Cơ chế này không tự giải quyết sự khác biệt libc, ABI hoặc kiến trúc. [Docker: multi-stage builds](https://docs.docker.com/build/building/multi-stage/)

Trong fixture, không có công cụ build ứng dụng để loại bỏ, nên một stage dễ giải thích hơn. Không chép môi trường ảo của máy phát triển vào image và coi đó là artifact tương thích đã được chứng minh. Càng nhiều loại đầu vào, hồ sơ bàn giao càng phải giải thích được nguồn gốc và yêu cầu của từng loại.

## 6. “Tái lập” cần một tuyên bố có giới hạn

Không gộp các mức sau thành một lời hứa:

| Mức tuyên bố | Ý nghĩa trong tình huống | Bằng chứng đang có |
| --- | --- | --- |
| Kết quả nghiệp vụ xác định | Ba dòng mẫu có tổng lượng 9 | Phép tính tay và đọc mã |
| Đầu vào được nhận diện | Biết chính xác bản mã, dữ liệu, base và nền đích | Mã/dữ liệu minh họa có sẵn; base thực chưa được chọn |
| Hành vi thực thi phù hợp | CLI thật kết thúc đúng, không cần tài nguyên ngoài dự kiến | Chưa có, bài không thực thi |
| Artifact giống từng byte | Hai lần tạo image độc lập cho artifact giống nhau | Chưa có, bài không tạo image |

Cố định base digest chỉ cố định một đầu vào. Reproducibility còn liên quan phiên bản công cụ, nội dung context, metadata, timestamp và cách xuất artifact. Tài liệu Docker về reproducible builds cũng tách kiểm soát đầu vào với timestamp. Không thể suy ra hai image có cùng digest chỉ từ một dòng `FROM` đã khóa. [Docker: reproducible builds](https://docs.docker.com/build/building/reproducible-builds/)

Đối với bài này, tuyên bố phù hợp là: **“Thiết kế đã làm rõ fixture và các đầu vào cần khóa; chưa chứng minh thực thi hoặc tái lập image.”**

### Hồ sơ bàn giao dự kiến, không phải kết quả kiểm tra

Bảng dưới đây mô tả thông tin cần lưu khi nhóm có quy trình riêng được cho phép. Không điền một hash tưởng tượng để làm hồ sơ trông đầy đủ.

| Thành phần | Thông tin cần có | Trạng thái trong bài |
| --- | --- | --- |
| Mã và CSV | Nội dung, bản sửa đổi và hash đã tính từ tệp thật | Chỉ có nội dung minh họa, chưa tính hash |
| Dockerfile và ignore | Nội dung đã duyệt, các chỗ giữ chỗ đã được giải quyết | Chỉ là mẫu |
| Base Python | Nguồn, CPython patch, suite, nền đích, digest và loại digest | Chưa lựa chọn |
| Công cụ đóng gói | Phiên bản builder/frontend, cấu hình liên quan | Chưa lựa chọn |
| Artifact tạo ra | Định danh và liên hệ tới bộ đầu vào | Không có image được tạo |
| Hành vi CLI | Stdout, stderr, mã thoát được quan sát | Chỉ có stdout và mã thoát dự kiến |

Chỗ trống không phải lỗi cần che đi: nó chỉ rõ giới hạn bằng chứng. Một báo cáo tĩnh trung thực hữu ích hơn một transcript giả trông như đã build thành công.

## 7. Phân tích ba quyết định thường gặp

### “Dùng tag latest để khỏi phải cập nhật”

Vấn đề của đề xuất này là không biết chính xác đầu vào nào đã được xét duyệt. Trong tình huống, cách sửa ở mức thiết kế là yêu cầu một hồ sơ base cụ thể cùng digest, đồng thời xác định người chịu trách nhiệm xem xét bản vá. Không đổi sự rõ ràng lấy một tên tag tiện lợi.

### “Chọn Alpine vì base nhỏ, chắc tổng chi phí cũng thấp”

Đề xuất chưa xét artifact của ứng dụng. Với fixture thư viện chuẩn, chưa có số liệu để khẳng định bên nào nhanh hoặc nhỏ hơn. Nếu sau này xuất hiện một phụ thuộc native, cần xét lại ma trận tương thích trước khi giữ quyết định cũ. Kích thước, thời gian chuẩn bị, khả năng bảo trì và độ tương thích là các tiêu chí khác nhau.

### “Có Dockerfile và đầu ra mẫu là đã kiểm thử container”

Đầu ra `{"items":9,"rows":3}` được suy luận từ dữ liệu; nó không chứng minh interpreter tồn tại, quyền đọc đúng hay image được tạo thành công. Kết luận phải giữ nguyên mức bằng chứng: thiết kế tĩnh với hành vi dự kiến.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể ở mức hồ sơ thiết kế |
| --- | --- | --- |
| Gọi wheel là image hoàn chỉnh | Wheel phân phối package, không tự mang môi trường người dùng và cấu hình khởi động như image | Tách mục artifact ứng dụng và mục base/runtime; ghi mỗi bên cung cấp gì |
| Chỉ thấy cùng phiên bản Python đã chấp nhận wheel native | Bỏ qua ABI, libc hoặc kiến trúc có thể chọn artifact không phù hợp | Đối chiếu đủ tag wheel và nền đích; ghi rõ thiếu dữ kiện nào thay vì tuyên bố tương thích |
| Ghi digest rồi kết luận base đáng tin và tự nhận bản vá mới | Digest nhận diện nội dung, không chứng minh xét duyệt; nội dung khóa không tự đổi sang bản vá | Lưu nguồn và kết quả duyệt riêng, đồng thời quy định lượt xem xét thay đổi base |
| Chép toàn bộ checkout rồi dự định xóa tệp thừa ở bước sau | Context đã quá rộng; tệp không cần thiết có thể lọt vào đầu vào hoặc lớp image | Nêu tên tệp trong `COPY` và đối chiếu allowlist `.dockerignore` với đúng layout |
| Có `USER 10001:10001` và `-B` nên tuyên bố mọi thứ chỉ đọc | UID không tạo tài khoản hay cấp quyền đi qua thư mục; `-B` chỉ ngăn bytecode | Ghi yêu cầu đọc tệp/đi qua thư mục và nhu cầu ghi riêng; không dùng hai chỉ thị này làm bằng chứng hệ thống chỉ đọc |
| Dán stdout suy luận vào hồ sơ như log kiểm thử container | Phép tính tay chưa chứng minh interpreter, quyền truy cập hoặc build thành công | Gắn nhãn “dự kiến, suy luận tĩnh”; để kết quả thực thi và định danh image ở trạng thái chưa có |

## Bài thực hành

Chỉ trả lời trên giấy hoặc trong phần ghi chú học tập của bạn. Không tạo fixture, chạy mã, build/pull image, cài gói hay liên hệ tài nguyên ngoài. Những hồ sơ dưới đây là dữ kiện giả định để phân tích, không xác nhận một image thực tồn tại.

1. **Cơ bản, suy luận đầu ra:** Một CLI dùng đúng thuật toán đếm của sản phẩm mẫu nhận CSV có header `sku,quantity` và bốn dòng `A,1`, `B,0`, `C,5`, `D,2`. Hãy viết JSON dự kiến với thứ tự khóa như mã, số ký tự xuống dòng cuối và mã thoát bình thường dự kiến. Nêu rõ đây là loại bằng chứng nào.
2. **Đối chiếu nền:** Hồ sơ phụ thuộc giả định nêu wheel `cp312-cp312-manylinux_2_28_x86_64`. Ba ứng viên có cùng nguồn đã được nhóm chấp thuận: A là CPython 3.12, glibc 2.36, Linux amd64; B là CPython 3.12, musl, Linux amd64; C là CPython 3.11, glibc 2.36, Linux amd64. Chọn ứng viên phù hợp ban đầu theo tag, loại hai ứng viên còn lại bằng lý do cụ thể và nêu ít nhất hai thông tin base vẫn phải ghi trước khi chốt hồ sơ. Không tra cứu hoặc tải artifact.
3. **Xử lý dữ liệu ngoài hợp đồng:** CSV riêng có header `sku,quantity` và hai dòng `A,2`, `B,bốn`; mã vẫn gọi `int` rồi mới `print` như fixture. Hãy xác định điểm lỗi dự kiến, có hay không JSON thành công, và viết một câu kết luận bàn giao trung thực cùng quyết định về dữ liệu. Không tự thiết kế thêm cơ chế nuốt lỗi.
4. **Thiết kế tổng hợp:** Một hồ sơ CLI chỉ dùng thư viện chuẩn đang thiếu patch/suite/digest base, dùng đề xuất `COPY . .` nhưng không có chính sách ignore, chọn UID `10001` mà chưa nêu quyền thư mục và ghi “đã thực thi, tái lập image” dù chỉ có nội dung mã cùng CSV minh họa. Hãy lập bảng ít nhất bốn điểm cần sửa, mỗi điểm gồm dữ kiện sai/thiếu và cách ghi lại; chọn một hay nhiều stage kèm lý do, rồi viết câu kết luận nghiệm thu đúng mức bằng chứng. Không build để lấp chỗ trống.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. `{"items":8,"rows":4}`, sau đó một ký tự xuống dòng; mã thoát bình thường dự kiến `0`. Tổng là `1 + 0 + 5 + 2 = 8`, dòng lượng `0` vẫn được tính vào số dòng. Tất cả chỉ là suy luận tĩnh từ dữ liệu hợp lệ, không phải kết quả thực thi.
2. A phù hợp ban đầu: CPython 3.12 và ABI `cp312`, nền glibc không thấp hơn mức `2.28`, kiến trúc x86_64 tương ứng amd64. B dùng musl nên không được coi là nền cho wheel manylinux này; C sai phiên bản CPython/ABI. Hồ sơ vẫn cần patch CPython chính xác, suite hệ điều hành, digest và loại digest cùng định danh nền đã duyệt. Tag phù hợp chỉ là bước đối chiếu, không thay xét duyệt nội dung hay chứng minh thực thi.
3. `int("bốn")` dự kiến phát sinh `ValueError` trong lúc tạo kết quả, trước khi tới `print`, nên không có JSON thành công theo mã hiện tại. Có thể ghi: “Dữ liệu B ngoài hợp đồng số nguyên; dự kiến lỗi chuyển đổi, chưa thực thi; trả dữ kiện để sửa hoặc thống nhất hợp đồng lỗi riêng.” Không thay chuỗi lỗi thành `0` vì điều đó làm đổi ý nghĩa nghiệp vụ và che dữ liệu không hợp lệ.
4. Một bảng sửa tối thiểu có thể là:

   | Dữ kiện sai / thiếu | Cách ghi lại |
   | --- | --- |
   | Base chưa định danh đủ | Ghi thiếu patch, suite, digest và loại digest; chưa chốt base |
   | `COPY . .` không giới hạn context | Đề xuất chỉ nêu tệp cần thiết và allowlist phù hợp layout |
   | UID chưa có hồ sơ quyền thư mục | Ghi điều kiện đọc tệp, đi qua thư mục và nhu cầu ghi; chưa xác nhận đạt |
   | Tuyên bố thực thi/tái lập không có chứng cứ | Đổi thành đầu ra suy luận, ghi chưa có kết quả thực thi hoặc image |

   Một stage phù hợp với nhu cầu hiện tại vì không có công cụ build ứng dụng cần tách khỏi runtime; chỉ xem lại khi xuất hiện bước chuẩn bị artifact thực sự. Kết luận: “Thiết kế CLI đã có dữ kiện minh họa nhưng còn thiếu hồ sơ base, context và quyền; chưa chứng minh thực thi hay tái lập image.” Cách ghi này không biến dữ kiện thiếu thành kết quả đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao container Linux không đồng nghĩa với một máy ảo mang kernel riêng?
2. Tag và digest trả lời những câu hỏi khác nhau nào? Vì sao digest không đủ để kết luận đáng tin?
3. Một digest tham chiếu đa nền tảng có bảo đảm filesystem trên amd64 và arm64 giống nhau không?
4. Vì sao chép môi trường ảo từ máy phát triển không phải bằng chứng phụ thuộc tương thích?
5. `USER` và `python -B` có lần lượt tạo tài khoản và cấm mọi hoạt động ghi không? Giới hạn thực sự là gì?
6. Nếu hai lần suy luận cho cùng JSON, đã chứng minh image giống từng byte chưa? Còn thiếu loại bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Container Linux dùng kernel môi trường chủ; image chủ yếu cung cấp filesystem và cấu hình của môi trường người dùng. Do đó tên image không xóa bỏ yêu cầu tương thích kernel/nền đích như một lời hứa chạy trên mọi máy.
2. Tag là tên tham chiếu có thể trỏ lại; digest nhận diện nội dung được tham chiếu. Digest không cho biết ai đã xét duyệt, nguồn có đáng tin hay nội dung còn được hỗ trợ, nên vẫn cần hồ sơ nguồn và đánh giá riêng.
3. Không. Digest của danh sách manifest có thể liên kết tới các manifest theo nền khác nhau; cần ghi rõ loại digest và nền đã chọn. Không suy ra hai filesystem giống nhau từ một tên tham chiếu đa nền.
4. Môi trường ảo có thể gắn với interpreter, đường dẫn, thư viện hệ thống và artifact native của máy nguồn. Cần đối chiếu artifact với CPython/ABI/libc/kiến trúc đích thay vì coi việc chép thư mục là chứng minh tương thích.
5. Không cho cả hai. `USER` chọn UID/GID mặc định chứ không tạo bản ghi tài khoản hay bảo đảm mọi quyền; `-B` ngăn ghi bytecode `.pyc` khi import, không chặn các lệnh ghi tệp khác của ứng dụng. Vì thế không thể kết luận môi trường chỉ đọc từ hai dòng đó.
6. Chưa. JSON là kết quả nghiệp vụ, không bao gồm toàn bộ filesystem, cấu hình và metadata của image. Cần bộ đầu vào/công cụ được nhận diện cùng phép đối chiếu artifact từ những lần tạo được cho phép; bài này không có những kết quả đó.

</details>

## Checklist nghiệm thu / rà soát

Các ô kiểm dùng để rà soát tài liệu, không phải yêu cầu thực thi các thao tác đóng gói.

- [ ] Hợp đồng CLI ghi đúng CSV cố định thuộc sở hữu nhóm và không nhận đường dẫn tùy ý.
- [ ] Đầu ra dự kiến ghi đủ `items`, `rows`, xuống dòng cuối và phân biệt với log đã quan sát.
- [ ] Hồ sơ phụ thuộc phân biệt thư viện chuẩn ứng dụng với gói/thư viện vốn có trong base.
- [ ] Base ghi rõ nguồn, patch CPython, suite, nền đích, digest và loại digest, hoặc đánh dấu từng thông tin còn thiếu.
- [ ] Khi có wheel native trong đề bài, đối chiếu riêng Python, ABI, libc và kiến trúc, không chỉ tên họ image.
- [ ] Danh sách `COPY` và quy tắc ignore khớp layout được mô tả; không đưa dữ liệu cá nhân, khóa hoặc checkout thừa vào context.
- [ ] Phân biệt mode tệp, quyền đi qua thư mục và UID/GID; không ghi quyền truy cập là đạt khi chưa có bằng chứng.
- [ ] Giải thích được lý do một stage trong fixture, không thêm công cụ build hoặc dependency không cần thiết.
- [ ] Nhánh CSV ngoài hợp đồng được nhận diện; không dự đoán JSON thành công cho dữ liệu gây lỗi chuyển đổi.
- [ ] Tách rõ thiết kế, kết quả nghiệp vụ dự kiến, thực thi và tái lập từng byte; không có transcript, hash hoặc kết quả build bịa đặt.

## Kết luận

Bắt đầu từ hợp đồng của ứng dụng, rồi chọn môi trường đủ dùng. Với CLI ngoại tuyến này, một base Python slim trên Debian đã xét duyệt, hai tệp ứng dụng và một stage là thiết kế minh họa dễ kiểm soát. Tag, digest, nền tảng và artifact phụ thuộc trả lời các câu hỏi khác nhau; không bỏ qua câu hỏi nào chỉ vì đã có Dockerfile.

Giá trị chính của bài không nằm ở việc tạo thêm một image. Nó nằm ở khả năng giải thích **vì sao chọn base đó, chính xác điều gì sẽ được đóng gói, và điều gì vẫn chưa được chứng minh**.

## Tài liệu tham khảo

- [Docker Official Images: Python image variants](https://github.com/docker-library/docs/blob/master/python/README.md#image-variants): Tra cứu khác biệt giữa các họ mặc định, slim và Alpine khi chọn nền cho Python.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/): Đối chiếu ngữ nghĩa và giới hạn của `FROM`, `WORKDIR`, `COPY`, `USER`, `ENTRYPOINT`.
- [Docker: build context và .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files): Tra cứu phạm vi context, mẫu loại trừ và thứ tự quy tắc phủ định.
- [PyPA: platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): Đối chiếu tag Python, ABI, nền tảng, manylinux và musllinux cho wheel.
- [Docker: pin base image versions](https://docs.docker.com/build/building/best-practices/#pin-base-image-versions): Tra cứu khóa digest, ý nghĩa tag và việc quản lý thay đổi base.
- [Docker: reproducible builds](https://docs.docker.com/build/building/reproducible-builds/): Đối chiếu giới hạn tuyên bố tái lập và vai trò timestamp trong artifact.
