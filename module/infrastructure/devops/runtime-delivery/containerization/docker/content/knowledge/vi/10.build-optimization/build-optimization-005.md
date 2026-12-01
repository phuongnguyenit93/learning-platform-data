# Phân biệt bộ nhớ đệm bản dựng với bộ nhớ đệm của trình quản lý gói

Khi chạy `docker build` lần thứ hai, bạn thường thấy một số bước hiện `CACHED` và bản dựng hoàn thành rất nhanh. Tuy nhiên, chỉ cần sửa `requirements.txt` hoặc `package-lock.json`, bước cài thư viện chạy lại và có thể phải tải toàn bộ dependency từ Internet. **Vì sao Docker đã có cache mà trình quản lý gói vẫn tải lại?**

Câu trả lời nằm ở hai loại bộ nhớ đệm có **đơn vị lưu trữ và quy tắc tái sử dụng khác nhau**:

1. **Bộ nhớ đệm bản dựng (build cache)**, do Docker builder/BuildKit quản lý, giúp **bỏ qua toàn bộ thao tác build** khi đầu vào tương ứng chưa thay đổi.
2. **Bộ nhớ đệm của trình quản lý gói (package-manager cache)**, do `pip`, `npm`, `apt`, Maven, Gradle... sử dụng, giúp **tái sử dụng gói hoặc metadata đã tải** khi bước cài đặt thực sự phải chạy lại.

Bài thuộc chương **Tối ưu bản dựng** của module Docker. Hiểu ranh giới giữa hai cache giúp tối ưu Dockerfile/BuildKit, giảm thời gian build và lưu lượng mạng, kiểm soát kích thước image, biết khi nào phải làm mới dependency để nhận bản vá bảo mật, và chẩn đoán những khác biệt giữa máy phát triển và pipeline CI/CD. Kiến thức cũng áp dụng khi triển khai image qua Docker Compose và quản lý storage/cache của Docker Engine.

## 1. Định nghĩa hai lớp cache

### 1.1. Build cache: tái sử dụng kết quả của một bước build

Dockerfile mô tả quá trình tạo image bằng các chỉ thị như `FROM`, `COPY`, `RUN`. BuildKit chuyển các đầu vào thành đồ thị tác vụ và có thể ghi nhớ **kết quả của tác vụ đã thực hiện**. Nếu tác vụ và các phụ thuộc đầu vào vẫn phù hợp với cache key, builder dùng kết quả đã có thay vì thực hiện lại.

Ví dụ:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "-u", "app.py"]
~~~

Khi chỉ sửa `app.py`, hai bước `COPY requirements.txt .` và `RUN ... pip install` có thể được **tái sử dụng từ build cache**. Điều đó nghĩa là **`pip` không được chạy lại**, nên có hay không có cache tải gói của pip cũng chưa quan trọng trong lần build này.

Log BuildKit thường có phần gần như:

~~~text
#5 [3/5] COPY requirements.txt .
#5 CACHED
#6 [4/5] RUN python -m pip install --no-cache-dir -r requirements.txt
#6 CACHED
#7 [5/5] COPY app.py .
#7 DONE
~~~

Các số bước và định dạng output thay đổi theo builder/phiên bản. Từ khóa `CACHED` cho biết **builder đã bỏ qua thực thi bước đó**.

### 1.2. Package-manager cache: tái sử dụng dữ liệu tải về

Khi `pip install`, `npm ci` hoặc `apt-get install` **phải chạy thật**, trình quản lý gói có thể sử dụng:

- Gói/wheel/tarball đã tải trong cache.
- HTTP response, metadata registry hoặc package index còn hợp lệ.
- Các artifact phụ trợ phục vụ giải quyết dependency (tùy công cụ).

Ví dụ `pip` có thể dùng nội dung trong `~/.cache/pip`; `npm` thường dùng thư mục cache `~/.npm`; `apt` có thể dùng các gói `.deb` trong `/var/cache/apt/archives`. Tên đường dẫn phụ thuộc image, user, cấu hình và phiên bản công cụ.

Package-manager cache **không đồng nghĩa thư viện đã được cài**:

- `pip` dùng cache để tăng tốc cài lại, nhưng thư viện được cài ở vị trí khác (ví dụ site-packages).
- `npm` có cache tarball/content trong `~/.npm`, nhưng dependency chạy ứng dụng thường nằm ở `node_modules`.
- `apt` lưu một số gói tải về trong cache; file thực thi và thư viện được cài vào các thư mục hệ thống.

Do đó, bước `RUN pip install` có thể phải chạy lại nhưng **không nhất thiết phải tải lại mọi gói** nếu package-manager cache còn tồn tại và hợp lệ.

### 1.3. Sơ đồ tổng hợp

~~~mermaid
flowchart TB
    SRC["Dockerfile + base image<br/>requirements / lockfile / source"] --> BK["BuildKit: tính cache key"]
    BK --> HIT{"Build cache hit?"}
    HIT -->|Có| REUSE["Tái sử dụng kết quả bước<br/>Không chạy pip/npm/apt"]
    HIT -->|Không| RUN["Thực thi lệnh RUN"]
    RUN --> PKG["Trình quản lý gói<br/>pip / npm / apt"]
    PKG --> FOUND{"Có gói trong<br/>package cache?"}
    FOUND -->|Có| PC["Đọc artifact đã lưu"]
    FOUND -->|Không / hết hạn| NET["Tải từ registry / mirror"]
    PC --> INSTALL["Cài dependency vào filesystem<br/>của bước build"]
    NET --> INSTALL
    INSTALL --> RESULT["Kết quả bước build<br/>lưu vào build cache"]
    REUSE --> IMAGE["Image cuối"]
    RESULT --> IMAGE
    MOUNT["BuildKit cache mount<br/>--mount=type=cache"] -.->|"Cung cấp thư mục cache<br/>qua các lần thực thi"| PKG
~~~

Hình thể hiện đường đi logic: **build cache được kiểm tra trước khi bước cài package chạy**. BuildKit cache mount là cầu nối giúp package-manager cache có chỗ lưu **bên ngoài nội dung layer cuối** để vẫn hữu ích khi build cache của bước bị invalidated.

## 2. Bảng so sánh: cùng gọi là cache nhưng khác vai trò

| Tiêu chí | Build cache của Docker/BuildKit | Cache của pip/npm/apt |
|---|---|---|
| Đơn vị tái sử dụng | Kết quả tác vụ, filesystem snapshot, layer hoặc metadata build | Gói tải về, wheel, tarball, metadata/index theo quy tắc công cụ |
| Ai quyết định cache hit? | Builder dựa trên instruction và các đầu vào liên quan | Trình quản lý gói dựa trên tên, phiên bản, hash, URL, chính sách và độ hợp lệ cache |
| Khi cache hit | Bỏ qua thực thi tác vụ tương ứng | Tác vụ vẫn chạy nhưng giảm tải mạng/giải quyết gói |
| Khi sửa lockfile/requirements | Bước `COPY` và các tác vụ phụ thuộc có thể mất cache | Gói không thay đổi vẫn có thể được lấy lại từ package cache |
| Vị trí thường gặp | Bộ nhớ đệm do builder/BuildKit quản lý | Thư mục như `/root/.cache/pip`, `/root/.npm`, `/var/cache/apt` |
| Có tự tồn tại qua mỗi lần `RUN` không? | Kết quả được builder lưu theo cơ chế cache | **Không bảo đảm** nếu cache chỉ nằm trong filesystem layer hoặc bước khác |
| Lệnh kiểm soát | `docker build --no-cache`, `docker builder prune`, `docker buildx du` (tùy builder) | `pip --no-cache-dir`, `npm cache`, thiết lập apt, tùy công cụ |
| Thời gian sống | Phụ thuộc builder, dung lượng, garbage collection, cache import/export | Phụ thuộc đường dẫn, gói hợp lệ, dọn cache, và cách mount/lưu thư mục |
| Ảnh hưởng tới image cuối | Kết quả build đã được chọn có thể thành layer/image | Cache tải gói **có thể làm image lớn** nếu để trong layer, trừ khi tách ra đúng cách |
| Tái sử dụng trong CI | Cần builder/cache nội bộ hoặc nhập cache ngoài | Cần lưu cache của package manager bằng cache mount hoặc cơ chế cache riêng |

**Câu nhớ nhanh:** *Build cache tiết kiệm một lần chạy lệnh; package-manager cache tiết kiệm việc tải/chuẩn bị gói khi lệnh ấy phải chạy.*

## 3. Cách BuildKit quyết định bước nào phải chạy lại

### 3.1. Cache key không chỉ là dòng lệnh

Một cách đơn giản hóa: cache key của tác vụ phụ thuộc vào **chỉ thị**, **tham số build**, **đầu vào được sử dụng**, **kết quả các bước phụ thuộc** và những cấu hình builder liên quan.

Với `COPY requirements.txt .`, nội dung và metadata thích hợp của file đầu vào ảnh hưởng khả năng reuse. Với `RUN pip install ...`, nếu kết quả lớp trước thay đổi thì builder có thể phải thực thi lại bước RUN.

Một điểm rất dễ nhầm: **BuildKit không kiểm tra tự động toàn bộ nội dung mới nhất trên Internet để xác định cache hit của một RUN**. Lệnh:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

có thể được cache nếu đầu vào build không thay đổi, dù package repository đã đăng gói mới. Vì vậy, build cache hit **không chứng minh** dependency đã cập nhật bản vá mới nhất.

### 3.2. Thay đổi Dockerfile tác động theo thứ tự phụ thuộc

So sánh hai cách viết Dockerfile Python.

**Cách chưa tối ưu:**

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN python -m pip install --no-cache-dir -r requirements.txt
CMD ["python", "app.py"]
~~~

Khi `app.py` thay đổi, bước `COPY . .` thay đổi; bước cài `pip` sau đó thường không thể dùng lại cache kết quả của lần trước.

**Cách tách dependency trước:**

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "app.py"]
~~~

Sửa `app.py` chỉ làm thay đầu vào của `COPY app.py .`; kết quả cài thư viện **có thể được reuse** nếu `requirements.txt`, image nền và các đầu vào khác không đổi.

### 3.3. Bảng tình huống cache hit/miss

| Thay đổi | Build cache của `RUN pip install` trong Dockerfile tối ưu | Package-manager cache có hữu ích không? |
|---|---|---|
| Build lại không thay gì | Thường **hit**, `pip` không chạy | Không được truy cập vì bước bị bỏ qua |
| Chỉ sửa `app.py` ở bước `COPY` sau cài thư viện | Thường **hit**, `pip` không chạy | Không cần |
| Sửa `requirements.txt` | Có thể **miss**, `pip` chạy lại | Có, nếu cache gói còn sẵn và hợp lệ |
| Đổi image nền hoặc kiến trúc build | Có thể mất cache các bước phụ thuộc | Có thể hữu ích, nhưng artifact phải phù hợp hệ điều hành/ABI/kiến trúc |
| Chạy `docker build --no-cache` | Buộc không dùng cache tác vụ Dockerfile cho bản build đó | **Có thể vẫn** dùng cache mount của pip nếu còn; tùy builder |
| Dùng `pip install --no-cache-dir` | Không tự tắt build cache của Docker | Vô hiệu hóa cache tải gói của pip trong lần chạy đó |
| Chạy `docker builder prune` | Có thể xóa dữ liệu build cache theo phạm vi lệnh | Cache mount do builder quản lý cũng có thể bị thu hồi |

Cần phân biệt một lần `RUN` **bị chạy lại** với lệnh `pip` **phải tải lại**. Đó là hai câu hỏi độc lập; tối ưu đúng là giảm cả hai nguồn chi phí ở những tình huống tương ứng.

## 4. Vì sao cache tải gói đôi khi không giúp ở những lần build kế tiếp?

Giả sử Dockerfile có:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install -r requirements.txt
~~~

`pip` thường lưu HTTP response, wheel hoặc gói trong một thư mục cache của user thực thi. Trong một bước `RUN` bình thường, thư mục ấy có thể trở thành **một phần của filesystem layer kết quả**, làm image lớn thêm. Điều này tạo hai vấn đề:

1. **Image final chứa dữ liệu tải về không cần cho runtime.** Các gói đã được cài rồi, nhiều file cache không cần thiết để chạy ứng dụng.
2. **Một lần rebuild mất cache của bước cũ không bảo đảm dùng được cache tải gói ở layer cũ.** Nếu builder phải chạy một nhánh mới từ trạng thái trước khi cài gói, thư mục cache do bước cài trước tạo ra không đương nhiên nằm trong filesystem đầu vào của bước đó.

Giải pháp phổ biến trước đây là dùng `pip install --no-cache-dir` để **không để cache pip vào layer**. Cách này có thể làm image gọn hơn, nhưng khi bước cài chạy lại sẽ **không có cache tải gói của pip** từ bước cài trước.

BuildKit giải quyết tốt hơn bằng **cache mount**: lưu cache của trình quản lý gói ở chỗ builder quản lý, **không nhúng nội dung cache đó vào filesystem layer của image**.

## 5. Cache mount của BuildKit: cầu nối giữa hai lớp cache

### 5.1. Cú pháp

BuildKit hỗ trợ gắn thư mục cache vào lệnh `RUN`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --disable-pip-version-check -r requirements.txt

COPY app.py .
CMD ["python", "-u", "app.py"]
~~~

Khi thực thi bước `RUN`, builder mount một thư mục cache tại `/root/.cache/pip`, nơi pip có thể đọc/ghi nội dung tải về. **Nội dung cache mount không được đưa vào layer kết quả của bước RUN**, dù các thư viện cài vào site-packages vẫn nằm trong kết quả image.

Cơ chế này có hai lợi ích riêng:

- Nếu **build cache hit**, bước `RUN` được bỏ qua hoàn toàn.
- Nếu **build cache miss**, `pip` chạy lại nhưng có thể tái sử dụng những gói đã tải nằm trong cache mount.

> Cache mount là công cụ **tăng tốc**, không phải đầu vào bền vững bắt buộc. Build phải hoạt động đúng khi cache mount rỗng, đã bị xóa hoặc không có bản ghi mong muốn.

### 5.2. Ba thứ cần phân biệt trong ví dụ pip

| Thứ | Nằm ở đâu sau một lần build? | Có cần trong image chạy ứng dụng? |
|---|---|---|
| Kết quả `RUN pip install ...` | Snapshot/layer kết quả có thể được BuildKit reuse | Có: các thư viện đã cài cho runtime |
| Cache tải gói pip | Cache mount ở `/root/.cache/pip` do builder quản lý | Không; image cần các thư viện đã cài, không cần cache wheel/HTTP |
| Tệp `requirements.txt` | Được `COPY` vào filesystem build/image | Có thể giữ để hỗ trợ kiểm toán, nhưng không bắt buộc cho chạy app trong mọi trường hợp |

Trong lab, `python:3.12-slim` cài đặt pip với user root trong lúc build và Python app chạy user phù hợp về sau; nếu đổi sang `USER 10001` **trước** lệnh cài, vị trí cache và quyền thư mục phải được điều chỉnh. Không áp dụng máy móc `/root/.cache/pip` cho mọi image.

### 5.3. Các tham số cache mount hay dùng

~~~dockerfile
RUN --mount=type=cache,id=pip-cache-lesson,target=/root/.cache/pip,sharing=shared \
    python -m pip install -r requirements.txt
~~~

| Tùy chọn | Vai trò |
|---|---|
| `type=cache` | Yêu cầu BuildKit cung cấp vùng cache gắn vào RUN |
| `target=...` | Đường dẫn cache xuất hiện **trong tiến trình build** |
| `id=...` | Định danh cache, giúp chủ động dùng chung hoặc cô lập giữa các bước/build trên cùng builder |
| `sharing=shared` | Các bước build có thể truy cập chung cache theo cơ chế đồng thời của builder |
| `sharing=locked` | Yêu cầu các bước khác chờ để truy cập độc quyền; phù hợp công cụ không an toàn khi ghi đồng thời |
| `sharing=private` | Dùng cache riêng khi có truy cập đồng thời, tùy cách builder cấp phát |
| `uid`, `gid`, `mode` | Thiết lập quyền khi thư mục cache được tạo mới, hữu ích với non-root build |

Khi cache mount không ghi `id`, builder có thể dùng `target` để định danh. Đặt `id` rõ ràng giúp tránh vô tình dùng chung cache giữa các dự án hoặc bộ dependency khác nhau; vẫn phải hiểu cache thuộc phạm vi **builder**, không phải một volume đặt tên của Docker Engine.

**Không dùng cache mount như cơ chế lưu dữ liệu quan trọng**: nó có thể bị garbage collection, prune hoặc thay thế bất kỳ lúc nào. Cũng không phụ thuộc vào trạng thái cache để quyết định nội dung build đúng/sai: kết quả phải xuất phát từ các đầu vào đã khai báo.

## 6. Lab xuyên suốt với pip: nhìn được hai lần tiết kiệm khác nhau

Bài lab dùng ba Dockerfile để quan sát:

1. Dockerfile đặt `COPY . .` quá sớm nên thay file ứng dụng dễ invalid cache của bước cài dependency.
2. Dockerfile tách `requirements.txt` trước nên thay mã ứng dụng không cần chạy lại pip.
3. Dockerfile có cache mount: khi pip buộc chạy lại, những artifact tải về đã có có thể được dùng lại.

**Điều kiện:** Docker Engine đang chạy Linux containers, BuildKit hoạt động và có kết nối tới Python package index khi cần tải lần đầu. Không dùng cache bí mật hoặc package private trong bài lab. Tạo thư mục `build-cache-lab` trên máy học viên; các file minh họa dưới đây là nội dung **tạo để thực hành**, không phải file của module đang được viết.

### 6.1. Tạo mã nguồn và dependency

`requirements.txt`:

~~~text
requests==2.32.3
~~~

`app.py`:

~~~python
import requests

print("demo=v1")
print(f"requests-version={requests.__version__}")
~~~

`.dockerignore`:

~~~text
.git
.venv
__pycache__/
*.pyc
.env
.env.*
logs/
dist/
build/
~~~

`.dockerignore` giảm tệp không cần thiết trong build context và tránh thay đổi ngẫu nhiên làm invalid cache. Việc ignore file bí mật không thay cho quy trình cấp secrets an toàn khi build.

### 6.2. Dockerfile.naive — cache bước dễ bị vô hiệu hóa

Tạo `Dockerfile.naive`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY . .
RUN python -m pip install --no-cache-dir -r requirements.txt

CMD ["python", "-u", "app.py"]
~~~

Build lần đầu và lần hai:

~~~bash
docker build --progress=plain -f Dockerfile.naive -t cache-lab:naive .
docker build --progress=plain -f Dockerfile.naive -t cache-lab:naive .
~~~

Quan sát lần thứ hai: bước `RUN pip install` thường hiện `CACHED`, nên không có lệnh pip chạy thực sự.

Sửa `app.py`: đổi `demo=v1` thành `demo=v2`, giữ nguyên `requirements.txt`. Build lại:

~~~bash
docker build --progress=plain -f Dockerfile.naive -t cache-lab:naive .
~~~

Vì `COPY . .` chứa cả `app.py`, đầu vào của `COPY` đã thay đổi. `RUN pip install` nằm sau nó có thể phải chạy lại dù danh sách gói không đổi. Dockerfile này làm mất cache bước cài dependency không cần thiết.

### 6.3. Dockerfile.layer — tối ưu thứ tự copy

Tạo `Dockerfile.layer`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app.py .
CMD ["python", "-u", "app.py"]
~~~

Chạy:

~~~bash
docker build --progress=plain -f Dockerfile.layer -t cache-lab:layer .
docker build --progress=plain -f Dockerfile.layer -t cache-lab:layer .
~~~

Bây giờ sửa chỉ dòng `demo=...` trong `app.py` thêm một lần nữa và build lại:

~~~bash
docker build --progress=plain -f Dockerfile.layer -t cache-lab:layer .
~~~

Kết quả mong đợi: `COPY requirements.txt` và bước `RUN pip install` có thể lấy từ **build cache**; chỉ `COPY app.py` và các bước phụ thuộc nó cần cập nhật.

**Giới hạn của cách này:** nếu `requirements.txt` thay đổi, bản thân bước cài dependency vẫn chạy lại. Vì dùng `--no-cache-dir`, pip không giữ cache tải gói trong kết quả image; các gói cần thiết có thể bị tải lại.

### 6.4. Dockerfile.mount — thêm cache tải gói bên ngoài layer

Tạo `Dockerfile.mount`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .

RUN --mount=type=cache,id=cache-lab-pip,target=/root/.cache/pip \
    python -m pip install --disable-pip-version-check -r requirements.txt

COPY app.py .
USER 10001:10001
CMD ["python", "-u", "app.py"]
~~~

Build:

~~~bash
docker build --progress=plain -f Dockerfile.mount -t cache-lab:mount .
docker run --rm cache-lab:mount
~~~

Output từ ứng dụng in giá trị `demo` hiện tại và phiên bản `requests` đã cài.

Để chứng minh khác biệt giữa các cache, có thể thực hiện liên tiếp **hai lần build ép chạy lại lệnh RUN** bằng `--no-cache`:

~~~bash
docker build --no-cache --progress=plain -f Dockerfile.mount -t cache-lab:mount .
docker build --no-cache --progress=plain -f Dockerfile.mount -t cache-lab:mount .
~~~

Trong hai lần này, **build cache của các bước Dockerfile không được sử dụng** theo tùy chọn `--no-cache`. Tuy nhiên, cache mount có `id=cache-lab-pip` vẫn có thể tồn tại trong cùng builder và được pip sử dụng. Vì thế, lần sau có thể thấy pip sử dụng gói/download cache đã có hoặc giảm lượng dữ liệu tải về.

Kết quả về thời gian **không bảo đảm** chênh lệch một mức cụ thể: còn phụ thuộc mạng, trạng thái pip cache, HTTP headers, wheel sẵn có, BuildKit garbage collection, builder đang chọn và tải hệ thống. Nếu builder vừa đổi hoặc cache đã bị prune thì cache mount có thể rỗng.

**Quan sát tối thiểu cần phân biệt:**

| Quan sát | Diễn giải chính xác |
|---|---|
| Log BuildKit ghi `CACHED` cho bước pip | **Build cache hit**, pip không chạy |
| BuildKit ghi bước `RUN ...` đang thực thi, pip báo dùng cache | **Build cache miss**, nhưng **package-manager cache hit** ở một số artifact |
| BuildKit phải chạy pip và pip tải qua mạng | Cả build cache lẫn package cache cho artifact tương ứng đều không được dùng |
| Image vẫn có thư viện `requests` sau build | Thư viện **đã được cài vào image**, không phải chỉ có trong cache mount |
| Đổi `app.py` không kích hoạt lại bước pip | Kết quả của **tối ưu thứ tự Dockerfile**, không tự chứng minh pip cache hiệu quả |

**Không kết luận cache mount đã hoạt động chỉ từ việc build lần hai nhanh**: lần đó có thể chỉ đơn giản là BuildKit bỏ qua toàn bộ bước cài dependency.

### 6.5. Dọn các image thực hành

Sau khi hoàn tất và chắc chắn chúng không được dự án khác sử dụng:

~~~bash
docker image rm cache-lab:naive cache-lab:layer cache-lab:mount
~~~

Lệnh trên chỉ gỡ các tên image lab tương ứng; build cache và cache mount **có thể vẫn được giữ** bởi builder để tăng tốc các lần build sau. Không chạy `docker builder prune` trên máy làm việc chung chỉ để thử nghiệm, vì nó có thể loại bỏ cache đang có ích cho dự án khác.

## 7. npm: phân biệt npm cache, node_modules và Docker layer

Với Node.js, ba thứ thường gây nhầm:

- **`node_modules`**: cây package đã cài để chương trình Node chạy hoặc để thực hiện build. Khi cài trong bước Dockerfile và không bị loại bỏ, nó là một phần kết quả layer/stage tương ứng.
- **Cache npm**, thường tại `/root/.npm` khi dùng root: lưu nội dung tải về của package manager để tăng tốc cài lại. Nó không phải bản sao có thể trực tiếp chạy thay `node_modules`.
- **BuildKit instruction cache**: nếu bước `RUN npm ci` được reuse, npm không chạy và không cần cache npm.

Một cấu trúc phù hợp:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=cache,id=npm-cache-lab,target=/root/.npm \
    npm ci --cache /root/.npm --no-audit --no-fund

COPY . .
CMD ["node", "server.js"]
~~~

Ví dụ giả định dự án đã có `package.json`, `package-lock.json` và `server.js` phù hợp; `npm ci` **yêu cầu lockfile hợp lệ, nhất quán với package.json**. Nếu project chỉ có `package.json`, trước hết tạo và commit lockfile bằng quy trình quản lý dependency của dự án.

Với Dockerfile trên:

1. Sửa riêng `server.js`: `COPY . .` phía sau thay đổi, nhưng `npm ci` có thể được lấy từ build cache.
2. Sửa `package-lock.json`: bước `npm ci` cần chạy lại để đồng bộ dependency, nhưng tarball tương ứng với những package không đổi có thể lấy từ cache `/root/.npm`.
3. Dùng `npm ci --offline` chỉ an toàn khi chắc chắn cache có **đầy đủ** các package được yêu cầu; nó không phải tùy chọn mặc định phù hợp cho build phải hoạt động với cache rỗng.

`npm ci` còn có hành vi tái tạo sạch `node_modules` theo lockfile; vì vậy **dùng một volume/cache mount ở toàn bộ `node_modules` không tương đương cache tải gói npm** và có thể gây khác biệt không mong muốn giữa các build, đặc biệt khi có native module hoặc đổi kiến trúc.

Một `.dockerignore` nên loại `node_modules` từ máy host để tránh ghi đè kết quả cài gói trong image bằng file host:

~~~text
node_modules
.npm
.git
.env
dist
coverage
~~~

Nếu dùng multi-stage build, chỉ đưa artifact cần chạy hoặc production dependencies sang stage cuối. Cache npm giúp tăng tốc build; multi-stage giúp **giảm nội dung runtime image**. Đây là hai mục tiêu khác nhau.

## 8. apt: cache của trình quản lý gói hệ điều hành

Với image Debian/Ubuntu, cần phân biệt ít nhất hai vùng:

- **`/var/lib/apt/lists`:** package index/metadata từ repository.
- **`/var/cache/apt/archives`:** các file `.deb` đã tải, nếu chính sách apt/image cho phép giữ.

Một Dockerfile cơ bản:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Ghép `apt-get update` và `apt-get install` trong **cùng RUN** tránh một số trường hợp reuse cache của bước update riêng khiến dữ liệu index lỗi thời so với bước cài. Xóa apt lists khỏi layer kết quả thường giúp giảm kích thước image.

Khi dùng BuildKit cache mount cho apt, có thể thiết lập:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

# Một số Docker image Debian có hook tự xóa gói .deb sau cài.
# Cấu hình cho phép giữ cache tải gói trong cache mount.
RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && printf '%s\n' \
       'Binary::apt::APT::Keep-Downloaded-Packages "true";' \
       > /etc/apt/apt.conf.d/keep-cache

RUN --mount=type=cache,id=apt-archives-bookworm,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=apt-lists-bookworm,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl
~~~

Ở đây:

- `apt-get update` vẫn chạy **mỗi khi bước RUN này thực sự được thực thi**; cache mount không cho phép bỏ qua kiểm tra index một cách vô điều kiện.
- `sharing=locked` hữu ích vì apt quản lý khóa/database và không nên để nhiều tiến trình cùng sửa cùng cache.
- Package `.deb` được giữ trong cache mount khi apt được cấu hình phù hợp; nó **không thuộc layer kết quả**.
- Các package đã cài, chẳng hạn binary `curl` và CA certificates, **nằm trong image runtime**, vì chúng là kết quả mong muốn của bước RUN.

**Cảnh báo:** nếu BuildKit reuse toàn bộ bước `RUN`, `apt-get update` **không chạy**, dù repository đã cập nhật. Cache mount **không** thay thế lịch tái build, cập nhật image nền và việc quản lý phiên bản/vá lỗi.

Việc đưa index vào cache mount có thể giúp giảm tải, nhưng cache index cũ/hỏng hoặc thay đổi repository cũng gây lỗi. Build phải hoạt động đúng khi cache mount rỗng; khi gặp lỗi metadata cần chẩn đoán index, keyring, nguồn repository, đồng hồ và kết nối mạng trước khi xóa bừa toàn bộ cache builder.

## 9. Build cache, cache mount và cache từ CI/registry: ba phạm vi

Trên máy cá nhân, cache BuildKit thường gắn với **builder đang dùng**. Trong CI/CD, mỗi job có thể chạy trên runner mới; nếu builder không được tái sử dụng hoặc không nhập dữ liệu cache, các bước build lại từ đầu.

Một số cấu hình Buildx có thể **export/import build cache** qua registry hoặc backend khác:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.org/team/app-buildcache:main \
  --cache-to type=registry,ref=registry.example.org/team/app-buildcache:main,mode=max \
  -t registry.example.org/team/app:1.0.0 \
  --push .
~~~

Đây là **mẫu cú pháp minh họa**, không phải lệnh chạy được nếu chưa có registry, thông tin đăng nhập và quyền ghi. Hỗ trợ loại exporter/cache và `mode=max` phụ thuộc builder/driver; kiểm tra môi trường CI của bạn trước khi áp dụng.

Cần hiểu phạm vi từng loại:

| Loại cache | Cách phổ biến để tái sử dụng qua môi trường | Giới hạn quan trọng |
|---|---|---|
| Build cache trong builder local | Giữ builder và cache store qua các lần build | Builder mới hoặc garbage collection có thể làm cache mất |
| Build cache xuất ra registry/CI backend | `--cache-to` và `--cache-from` khi driver hỗ trợ | Phụ thuộc quyền registry, độ tin cậy của nguồn cache và cấu hình exporter |
| Package-manager cache trong BuildKit cache mount | Dùng lại cùng builder/cache ID và đường dẫn | **Không mặc nhiên được xuất theo** cùng cơ chế export layer cache |
| Cache của CI bên ngoài Docker build | Lưu/khôi phục cache directory hoặc dùng builder bền vững theo hệ thống CI | Phải thiết kế đường dẫn, quyền, key theo nền tảng; tránh chia sẻ cache sai cách |
| Image layer trên registry | Pull image hoặc dùng image nền đúng digest | Tải image không tự tương đương cache thư mục pip/npm |

**Điểm hay bị nhầm:** export build cache bằng `--cache-to` có thể giúp runner mới **bỏ qua bước cài thư viện** nếu bước khớp cache key. Nhưng khi bước bị invalidated, **không được mặc định cache pip/npm trong `RUN --mount=type=cache` cũng được export theo**. Muốn duy trì package cache qua runner mới cần thiết kế cơ chế riêng được hệ thống builder/CI hỗ trợ.

### 9.1. Kích thước, thời gian và chi phí lưu cache

Cache cũng tiêu thụ tài nguyên:

- Cache nhiều giúp build nhanh nhưng chiếm dung lượng đĩa hoặc dung lượng registry.
- Cache export/import có thể tiêu thụ băng thông và thời gian truyền tải; với dự án nhỏ, lợi ích có thể không đáng chi phí.
- Cache quá rộng giữa nhiều dự án/kiến trúc có thể tăng nguy cơ nhầm artifact và phức tạp hóa việc dọn.
- Thao tác prune quá mạnh tiết kiệm đĩa tạm thời nhưng khiến nhiều lần build sau chậm và tải lại dữ liệu.

Theo dõi:

~~~bash
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` hiển thị dung lượng cache theo builder được chọn nếu phiên bản Buildx hỗ trợ; không nên coi nó bằng tổng dung lượng toàn bộ Docker Engine. Phạm vi cache và phép đo khác nhau theo driver/snapshotter.

## 10. Tối ưu cache không được làm sai tính tái lập hoặc bảo mật

### 10.1. Cache là tối ưu, không phải nguồn chân lý

Một bản dựng tốt phải hoạt động đúng khi **không có cache**. Nếu build chỉ thành công khi cache mount chứa một file được tạo trong lần chạy trước, bạn đã biến cache thành dependency ngầm và đánh mất khả năng tái lập.

Tránh các mẫu sau:

~~~dockerfile
# Không phù hợp: giả định cache luôn có gói được tạo sẵn
RUN --mount=type=cache,target=/cache \
    cp /cache/private-build-output /usr/local/bin/app
~~~

Nếu `/cache/private-build-output` không tồn tại trên builder mới, build thất bại. Artifact đầu vào cần đến từ source, package registry với phiên bản/hàm băm đã kiểm tra hoặc một stage build được khai báo rõ ràng.

Các quy tắc có ích:

1. **Pin phiên bản dependency và lưu lockfile** khi hệ sinh thái hỗ trợ; với Python có thể kết hợp constraints hoặc hash để kiểm soát nội dung.
2. **Pin image nền bằng digest** cho bản build cần kiểm soát chặt; có quy trình định kỳ cập nhật digest đã xác minh, tránh phụ thuộc tag có thể thay đổi.
3. **Thử build với cache rỗng** trong một môi trường kiểm soát để phát hiện dependency ngầm.
4. **Kiểm tra nguồn cache bên ngoài:** không import cache từ registry/runner không đáng tin vào pipeline phát hành nhạy cảm.
5. **Giữ cơ chế build secrets tách biệt** khỏi cache, log và image; dùng BuildKit secret mounts/SSH mounts phù hợp thay vì `ARG` hoặc `COPY` để đưa khóa vào image.

### 10.2. Vì sao cache có thể che bản vá bảo mật mới?

Giả sử Dockerfile có:

~~~dockerfile
FROM python:3.12-slim
RUN python -m pip install some-package
~~~

Nếu build cache hit, bước `pip install` không chạy lại, nên không tự tra index để tìm bản mới. Nếu ép chạy lại mà gói không pin, cùng một Dockerfile có thể lấy phiên bản khác vào ngày khác. Hai nguy cơ đi ngược nhau:

- **Cache giữ bản cũ có lỗ hổng** nếu quy trình không thay input hoặc không chủ động rebuild.
- **Không pin phiên bản làm bản build khó tái lập** ngay cả khi cache đã dọn.

Giải pháp không phải luôn dùng `--no-cache`, mà là **quản lý vòng đời dependency**: theo dõi bản vá, cập nhật lockfile/base digest có kiểm soát, chạy kiểm tra SBOM/vulnerability scanner và triển khai image mới khi đạt tiêu chí.

### 10.3. Không đưa secrets vào package cache

Một lệnh cài package từ registry private có thể cần token. Nếu token được nhúng trong URL, file cấu hình rồi copy vào image, hoặc được in trong log, nó có thể rò rỉ qua history, image layer hoặc cache.

Cần dùng cơ chế secret trong build để cấp thông tin xác thực **chỉ trong thời gian chạy tác vụ cần thiết**. Không cố biến cache mount thành nơi lưu token; cache có thể được tái sử dụng, chia sẻ hoặc thu hồi bởi builder. Khi phải tải gói private, hãy đánh giá cả khả năng cache chứa nội dung nhạy cảm và chính sách cô lập cache giữa nhóm dự án.

### 10.4. Tối ưu kích thước image khác tối ưu thời gian build

Một cache mount có thể **giảm thời gian tải dependency** nhưng không nhất thiết giảm kích thước thư viện được cài vào image. Ngược lại, một image cực nhỏ nhờ multi-stage build chưa chắc build nhanh nếu compiler phải chạy lại toàn bộ.

| Mục tiêu | Công cụ thích hợp |
|---|---|
| Không chạy lại bước cài dependency khi chỉ sửa source | Sắp xếp Dockerfile, `COPY` lockfile trước, build cache |
| Giảm tải mạng khi dependency thay đổi | BuildKit cache mount đúng đường dẫn package-manager cache |
| Giảm dung lượng runtime image | Multi-stage build, loại build tools/file thừa, `.dockerignore`, chọn image nền phù hợp |
| Giảm chi phí CI runner mới | Cache export/import hoặc builder bền vững, kiểm tra hiệu quả |
| Nhận bản vá mới mà vẫn tái lập được | Quản lý phiên bản, lockfile, digest, lịch rebuild và kiểm tra bảo mật |
| Giảm rủi ro đầy đĩa | Theo dõi build cache, image, volume và lập chính sách garbage collection |

## 11. Chẩn đoán những hiểu lầm thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
|---|---|---|
| Đổi `app.py` làm `pip install` chạy lại | `COPY . .` nằm trước `RUN pip` | Tách `COPY requirements.txt` và bước cài trước `COPY app.py` |
| BuildKit ghi `CACHED` nhưng không thấy pip dùng cache | Bước pip **đã bị bỏ qua** | Đây là cache tác vụ; không phải lần chạy pip với package cache |
| Chạy `--no-cache` mà pip vẫn báo dùng gói cache | `--no-cache` không nhất thiết xóa BuildKit cache mount | Kiểm tra `RUN --mount=type=cache`, builder và cache ID |
| `pip install --no-cache-dir` không làm Docker build chậm ở lần 2 | BuildKit vẫn có thể cache toàn bộ bước `RUN` | Phân biệt tùy chọn của pip với cache của Docker builder |
| Sửa requirements khiến pip tải lại toàn bộ | Thiếu cache mount hoặc cache đã bị GC/đổi builder | Dùng cache mount, kiểm tra path/ID và gói còn hợp lệ |
| Image lớn dù đã dùng cache mount | Artifact/thư viện cài vào image vẫn lớn hoặc file thừa ở layer khác | Dùng multi-stage, `.dockerignore`, xem image history |
| `npm ci` chạy nhưng thiếu lockfile | `npm ci` đòi lockfile đồng bộ | Tạo/commit lockfile trước khi build, không thay bằng cache |
| Mount `node_modules` không cho kết quả mong muốn | Đang cache thư mục đã cài thay vì cache tải gói | Mount `~/.npm` đúng user và dùng `npm ci` |
| Build apt dùng package list cũ | RUN đã hit build cache; repository bên ngoài đổi | Quản lý lịch rebuild/base image, bảo đảm `apt-get update` chạy khi cần |
| apt cache mount không giữ `.deb` | Image có hook xóa cache sau cài | Kiểm tra cấu hình apt và đường dẫn mount; không chỉnh bừa hệ thống |
| `docker buildx du` cho số liệu khác `docker system df` | Phạm vi builder/cache và các loại dữ liệu được đo khác nhau | Xác định builder đang chọn, loại storage/backend, volume và image |
| CI vẫn tải lại gói dù đã dùng `--cache-to` | Remote export của layer cache không mặc nhiên chứa nội dung cache mount | Thiết kế cache mount/persistence CI riêng hoặc bảo đảm build cache hit |
| Tắt cache mà build ra kết quả khác | Version chưa pin, dependency ngầm, registry thay đổi | Kiểm tra lockfile, base digest, nguồn gói và input của build |

### 11.1. Quy trình chẩn đoán theo thứ tự

Khi bản dựng đột ngột chậm, hãy hỏi:

1. **Bước nào đang chạy lại?** Dùng `docker build --progress=plain`, đọc dòng `CACHED` hoặc output của tác vụ.
2. **Đầu vào nào khiến bước mất cache?** Xem thứ tự `COPY`/`RUN`, lockfile, build args, base image và build context.
3. **Trình quản lý gói có chạy không?** Nếu `RUN` được cache, đừng mất thời gian xem cache của pip/npm.
4. **Khi công cụ chạy, cache nằm ở đâu?** So sánh user, `HOME`, đường dẫn cache, `RUN --mount=type=cache` và cache ID.
5. **Có đang dùng builder khác không?** Máy phát triển, Docker Desktop, CI runner và Buildx builder có thể có cache riêng.
6. **Có cần dữ liệu mới do vá lỗi không?** Kiểm tra phiên bản dependency, lockfile, digest image nền và quy trình refresh.
7. **Tốn thời gian hay tốn đĩa?** Đo cả thời gian build, tải mạng, image size và cache size để chọn tối ưu đúng mục tiêu.

Không dùng một thao tác như `docker system prune -a --volumes` để thử “sửa cache”. Lệnh dọn phạm vi rộng có thể xóa image và volume của dự án khác. Chỉ xóa cache có chọn lọc khi đã xác nhận quyền sở hữu và hậu quả.

## 12. Bài tập tổng hợp và tiêu chí hoàn thành

**Tình huống:** dự án có API Python và frontend Node.js. Pipeline Docker BuildKit hiện mất nhiều thời gian khi lập trình viên chỉ sửa logic ứng dụng; khi đổi một dependency nhỏ, cả pip và npm lại tải nhiều gói. Đội dự án dự tính thêm cache mount, xuất build cache ra registry và tự động xóa cache mỗi đêm. Hãy thiết kế quy trình tối ưu nhưng vẫn bảo đảm bản build có thể tái lập và kiểm soát được chuỗi cung ứng.

Thực hiện và ghi nhận các minh chứng sau:

| Bước | Việc cần làm | Điều cần giải thích |
|---|---|---|
| 1 | Vẽ pipeline từ `COPY requirements.txt` đến `RUN pip install` và `COPY app.py` | Đầu vào nào quyết định cache key của bước pip? |
| 2 | Build Dockerfile naive hai lần, rồi chỉ sửa `app.py` | Vì sao có lần `RUN pip` vẫn chạy dù requirements không đổi? |
| 3 | Build Dockerfile tối ưu, sửa `app.py`, đọc log `CACHED` | Lần này loại cache nào giúp tiết kiệm thời gian? |
| 4 | Thêm `RUN --mount=type=cache` cho pip, ép chạy lại bằng `--no-cache` | Vì sao pip vẫn có khả năng dùng gói đã tải? |
| 5 | Thiết kế Dockerfile Node dùng `COPY package-lock.json` và `npm ci` | Phân biệt `node_modules`, npm cache và build cache |
| 6 | Xem ví dụ apt có `sharing=locked` | Vì sao cache mount apt cần bảo vệ truy cập đồng thời và vẫn phải chạy update? |
| 7 | Đề xuất cache cho runner CI mới | Khi nào dùng remote build cache, khi nào phải lưu package-manager cache riêng? |
| 8 | Đo kết quả trước/sau bằng thời gian, log và dung lượng | Chứng minh lợi ích mà không chỉ dựa trên cảm giác build nhanh |
| 9 | Thử build sạch bằng môi trường được kiểm soát | Image có hoạt động khi package cache rỗng không? |
| 10 | Đánh giá chính sách bảo mật | Dependency đã pin chưa? Có lộ secret vào layer/cache/log không? |

**Câu hỏi tự đánh giá:**

- **BuildKit in `CACHED` cho `RUN npm ci` có nghĩa npm đang dùng cache npm không?** Không. Tác vụ Dockerfile đã được bỏ qua; npm không chạy.
- **Vì sao thay lockfile có thể cần chạy lại lệnh cài package nhưng không phải tải lại mọi gói?** Cache của package manager có thể giữ lại artifact hợp lệ, nếu được lưu đúng chỗ.
- **`pip install --no-cache-dir` và `docker build --no-cache` có giống nhau không?** Không. Một tùy chọn điều khiển cache của pip, tùy chọn kia điều khiển cache các bước Dockerfile.
- **`RUN --mount=type=cache` có làm thư mục cache xuất hiện trong image cuối không?** Không, nội dung mount không được commit vào layer kết quả; thư viện được cài đúng chỗ vẫn vào image.
- **Vì sao chỉ lưu `node_modules` giữa hai bản build chưa đủ?** Vì nó là cây dependency đã cài, có thể không phù hợp với lockfile, hệ điều hành/kiến trúc hoặc trạng thái cài mới. Cache tarball của npm và `npm ci` là cơ chế khác.
- **Remote build cache có mặc nhiên đem theo mọi nội dung pip cache mount không?** Không. Cần xác định hỗ trợ và thiết kế lưu package cache riêng khi cần.
- **Vì sao có thể cần rebuild dù Docker đã cache hoàn toàn?** Vì dependency hoặc image nền có bản vá; cache không tự phát hiện mọi thay đổi trên registry.
- **Build có cần thành công khi cache trống không?** Có. Cache là tối ưu hiệu năng, không phải đầu vào bắt buộc hoặc nơi lưu artifact nguồn chân lý.

Khi phân biệt được **“builder có chạy bước này không?”** với **“khi bước chạy, trình quản lý gói có cần tải lại artifact không?”**, bạn đã nắm hai lớp cache quan trọng nhất của tối ưu Dockerfile. Kết hợp sắp xếp bước build, BuildKit cache mounts, lockfile/digest, multi-stage image và chính sách cache của CI sẽ giúp bản dựng nhanh hơn mà vẫn kiểm soát dung lượng, tính tái lập và bảo mật khi triển khai ứng dụng bằng Docker Compose.
