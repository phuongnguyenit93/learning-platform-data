# Lợi ích về đóng gói, tái lập và chuyển giao ứng dụng

Khi triển khai một ứng dụng theo cách thủ công, nhóm phát triển thường phải bàn giao mã nguồn kèm danh sách những thứ cần cài: phiên bản runtime, thư viện, biến môi trường, công cụ hệ thống và lệnh khởi động. Chỉ cần máy của người nhận khác một phiên bản thư viện hoặc thiếu một thiết lập, ứng dụng có thể chạy trên máy lập trình viên nhưng lỗi ở môi trường kiểm thử hay production.

Docker giải quyết một phần lớn bài toán đó bằng cách đóng gói ứng dụng và các thành phần cần thiết để chạy vào **image**, sau đó tạo **container** từ image. Giá trị của cách làm này thể hiện rõ nhất ở ba việc: **đóng gói nhất quán**, **triển khai có thể lặp lại** và **bàn giao một hiện vật có thể kiểm chứng** giữa các máy hoặc các đội.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Docker image chứa những gì, container được tạo như thế nào và lợi ích so với cài đặt thủ công.
- Phân biệt **chạy lại từ cùng image** với **build lại ra cùng image**; biết vai trò của lockfile, base image, tag và digest.
- Dùng Dockerfile, BuildKit, registry và Docker Compose để mô tả một quy trình đóng gói, chuyển giao và chạy lại ứng dụng.
- Nhận diện phần nào Docker có thể mang theo, phần nào vẫn phụ thuộc hạ tầng và cách tránh những rủi ro phổ biến.

## 1. Đóng gói ứng dụng thành một đơn vị triển khai

Một **Docker image** là hiện vật dạng lớp (layers), thường chứa filesystem của ứng dụng, runtime, thư viện phụ thuộc và metadata như lệnh mặc định, thư mục làm việc, người dùng chạy tiến trình. Image được tạo qua quy trình `docker build` dựa trên chỉ dẫn trong `Dockerfile`.

Một **container** là phiên bản đang chạy hoặc đã dừng được tạo từ image đó. Các container có lớp ghi riêng, vòng đời riêng và được Docker Engine quản lý. Nhiều container có thể dùng chung một image nhưng nhận cấu hình khác nhau khi chạy.

Sự khác biệt cần nắm:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Mã nguồn | Định nghĩa hành vi ứng dụng | `server.js` |
| Dockerfile | Công thức tạo image | `FROM`, `COPY`, `RUN`, `CMD` |
| Image | Đơn vị đóng gói và phân phối | `portable-api:1.0.0` |
| Container | Một lần chạy của image với cấu hình cụ thể | Container `api-test` trên cổng 8080 |
| Registry | Kho lưu trữ và phân phối image | Registry nội bộ của doanh nghiệp |
| Compose | Khai báo cách chạy một hay nhiều service | `compose.yaml` |

Ví dụ: hai máy chủ cùng kéo một image API từ registry và chạy với các giá trị `APP_ENV` khác nhau. Ứng dụng và thư viện bên trong image là cùng một hiện vật; cấu hình môi trường được cung cấp tại thời điểm tạo container.

### Những lợi ích cụ thể

**Giảm phụ thuộc vào cấu hình cài đặt thủ công.** Máy nhận không cần tự cài từng thư viện của ứng dụng theo một tài liệu dài. Thay vào đó, máy cần Docker Engine tương thích, quyền truy cập image và cấu hình vận hành phù hợp.

**Thống nhất cách khởi động.** Lệnh mặc định, thư mục làm việc, cổng được mô tả và các phụ thuộc nằm trong image. Đội vận hành có thể dùng cùng một giao diện chạy container thay vì những script cài đặt khác nhau cho từng dự án.

**Cách ly phụ thuộc giữa ứng dụng.** Hai service có thể dùng phiên bản thư viện hoặc runtime khác nhau mà không cần cài chung các phiên bản đó vào hệ điều hành host. Container vẫn chia sẻ kernel host, vì vậy mức cách ly này không tương đương một máy ảo có kernel riêng.

**Đơn giản hóa kiểm thử và phục hồi.** Có thể tạo container mới từ image đã kiểm thử, thay vì sửa thủ công một máy chủ lâu năm. Khi cần quay về phiên bản trước, triển khai lại digest của image cũ cùng cấu hình tương thích.

## 2. Tái lập: cần phân biệt ba mức độ

Từ “tái lập” thường được dùng cho nhiều mục tiêu khác nhau. Docker hỗ trợ từng mục tiêu ở mức độ khác nhau:

| Mức độ | Điều được tái lập | Điều kiện quan trọng |
| --- | --- | --- |
| **Tái tạo container** | Tạo container khác từ chính image đã có | Dùng cùng image digest và cung cấp cấu hình/runtime tương ứng |
| **Tái tạo quy trình triển khai** | Khởi chạy service, cổng, mạng, volume theo cùng một khai báo | Quản lý `compose.yaml`, biến cấu hình, secret và phiên bản image |
| **Tái lập bản dựng** | Build lại từ đầu để có nội dung image giống trước | Khóa toàn bộ đầu vào, kiểm soát công cụ và bước build, loại bỏ nguồn không xác định |

Ba mức này **không tự động đồng nghĩa với nhau**.

- `portable-api:1.0.0` là một **tag** dễ đọc, nhưng tag trên registry có thể bị gắn lại cho image khác. Một lần `pull` sau đó có thể nhận nội dung mới.
- `portable-api@sha256:...` là tham chiếu theo **digest** của hiện vật. Dùng digest giúp xác định chính xác image được kéo về.
- Dù giữ nguyên Dockerfile, hai lần `docker build` vẫn có thể khác nhau nếu base image theo tag đã cập nhật, gói hệ điều hành hoặc thư viện phụ thuộc thay đổi, hay bước build lấy dữ liệu mới từ mạng.

Ví dụ `FROM node:22-alpine` chỉ khóa dòng phiên bản ở mức tương đối. Nếu cần truy vết chặt chẽ, hãy ghi nhận hoặc pin base image bằng digest thực tế đã được kiểm tra và cập nhật có chủ đích. Ứng dụng cũng cần khóa cây phụ thuộc bằng lockfile, chẳng hạn `package-lock.json` khi dùng npm.

> **Nguyên tắc thực hành:** Để triển khai lại chính xác bản đã kiểm thử, nên **build một lần, kiểm thử image đó, đẩy lên registry và triển khai cùng digest** qua các môi trường. Không build lại riêng cho từng môi trường rồi mặc định rằng kết quả giống hệt nhau.

Digest bảo đảm nhận diện nội dung image, nhưng **không** bảo đảm ứng dụng luôn có hành vi giống nhau. Database, mạng, cấu hình ngoài, secret, kiến trúc CPU, kernel và các dịch vụ phụ thuộc vẫn có thể khác nhau.

## 3. Ví dụ từ mã nguồn đến container

Giả sử nhóm đang bàn giao một API Node.js nhỏ. Thư mục dự án có cấu trúc:

```text
portable-api/
├── server.js
├── package.json
├── package-lock.json
├── Dockerfile
├── .dockerignore
└── compose.yaml
```

File `package.json` khai báo một phụ thuộc trực tiếp với phiên bản cố định:

```json
{
  "name": "portable-api",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "express": "5.1.0"
  }
}
```

Tạo `package-lock.json` bằng `npm install --package-lock-only` và đưa lockfile vào hệ thống quản lý mã nguồn. File này ghi lại phiên bản được giải quyết của cả các phụ thuộc gián tiếp; lệnh `npm ci` trong quá trình build sử dụng đúng thông tin lockfile và báo lỗi khi manifest không khớp lockfile.

File `server.js`:

```javascript
const express = require('express');
const app = express();

app.get('/health', (_req, res) => {
  res.json({
    status: 'ok',
    environment: process.env.APP_ENV || 'local'
  });
});

const port = Number(process.env.PORT || 3000);
app.listen(port, '0.0.0.0', () => {
  console.log('API listening on port ' + port);
});
```

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS dependencies
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

FROM node:22-alpine AS runtime
ENV NODE_ENV=production
WORKDIR /app

COPY --from=dependencies --chown=node:node /app/node_modules ./node_modules
COPY --chown=node:node package.json server.js ./

USER node
EXPOSE 3000
CMD ["node", "server.js"]
```

Đây là một bản dựng hai giai đoạn (multi-stage). Giai đoạn đầu cài dependencies; giai đoạn cuối chỉ lấy phần cần để chạy. Docker BuildKit sử dụng cache mount cho cache npm trong lúc build, giúp những lần build tiếp theo nhanh hơn mà không đưa cache npm vào image chạy. Việc sao chép manifest trước mã nguồn còn giúp tận dụng cache khi chỉ sửa `server.js`. `USER node` tránh chạy ứng dụng bằng tài khoản root trong container.

Thêm `.dockerignore` để loại những tệp không cần thiết hoặc nhạy cảm khỏi build context:

```dockerignore
node_modules
.git
.env
*.log
coverage
```

Chạy thử:

```bash
docker build -t portable-api:1.0.0 .
docker run --rm --name portable-api -p 127.0.0.1:8080:3000 \
  -e APP_ENV=dev portable-api:1.0.0
```

Trong một terminal khác:

```bash
curl http://127.0.0.1:8080/health
```

Kết quả dự kiến:

```json
{"status":"ok","environment":"dev"}
```

Dừng container bằng `Ctrl+C` tại terminal chạy `docker run` trước khi tiếp tục ví dụ Compose bên dưới. Tùy chọn `-p 127.0.0.1:8080:3000` chỉ mở cổng cho máy local; `EXPOSE 3000` trong Dockerfile chỉ mô tả cổng, không tự xuất bản cổng ra host.

**Điều đã được đóng gói:** ứng dụng, Node.js runtime và dependencies để chạy API. **Điều vẫn phải cung cấp khi chạy:** giá trị `APP_ENV`, cổng host, cấu hình mạng và những dịch vụ bên ngoài mà API cần đến.

## 4. Chuyển giao qua registry: cùng hiện vật, nhiều môi trường

Trong một quy trình phát hành, đội build tạo image và đưa lên registry. Đội kiểm thử và vận hành lấy cùng image đó để tạo container. Người nhận cần quyền truy cập registry và thông tin cấu hình cần thiết; họ không cần xây dựng lại toàn bộ dự án tại máy triển khai.

```mermaid
flowchart LR
    A["Mã nguồn + lockfile + Dockerfile"] --> B["CI: build và kiểm thử"]
    B --> C["Image trên registry"]
    C --> D["Staging: pull và run"]
    C --> E["Production: pull và run"]
    F["Cấu hình riêng từng môi trường"] --> D
    F --> E
```

Ví dụ các lệnh phát hành (thay `registry.example.com/learning` bằng registry và namespace thực tế):

```bash
docker tag portable-api:1.0.0 \
  registry.example.com/learning/portable-api:1.0.0

docker login registry.example.com
docker push registry.example.com/learning/portable-api:1.0.0
```

Trên máy đích:

```bash
docker pull registry.example.com/learning/portable-api:1.0.0
docker run -d --name portable-api --restart unless-stopped \
  -p 8080:3000 -e APP_ENV=production \
  registry.example.com/learning/portable-api:1.0.0
```

Để cố định phiên bản trong một đợt phát hành, cần lấy **digest thật từ registry** sau khi push, ghi nó vào manifest triển khai và dùng tham chiếu dạng:

```text
registry.example.com/learning/portable-api@sha256:<digest-thuc-te>
```

`<digest-thuc-te>` ở đây là chỗ điền giá trị thực, không phải lệnh có thể chạy nguyên văn. Tag phục vụ cách đặt tên dễ hiểu; digest phục vụ nhận diện hiện vật chính xác. Một quy trình CI/CD nên lưu mối liên hệ giữa commit, lần build, tag, digest, kết quả kiểm thử và thời điểm phát hành.

Nếu cần chạy trên cả máy `linux/amd64` và `linux/arm64`, phải bảo đảm image hỗ trợ đúng nền tảng. Có thể xây dựng và đẩy manifest đa kiến trúc bằng Docker Buildx với builder hỗ trợ:

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.com/learning/portable-api:1.0.0 \
  --push .
```

Không phải mọi ứng dụng hoặc thư viện native đều tự hoạt động trên mọi kiến trúc; cần kiểm thử riêng từng nền tảng được hỗ trợ.

## 5. Compose: tái lập cách vận hành cùng ứng dụng

Image giải quyết việc đóng gói một service; Compose giúp mô tả **cách các service được khởi chạy cùng nhau**: image hoặc build context, port, environment, network và volume. Với ví dụ API, file `compose.yaml` như sau:

```yaml
services:
  api:
    build:
      context: .
    image: portable-api:1.0.0
    ports:
      - "127.0.0.1:8080:3000"
    environment:
      APP_ENV: ${APP_ENV:-local}
    restart: unless-stopped
```

Các lệnh làm việc:

```bash
docker compose config
docker compose up --build -d
docker compose ps
docker compose logs api
docker compose down
```

`docker compose config` hiển thị cấu hình Compose sau khi xử lý biến; `up --build -d` build rồi chạy service ở chế độ nền; `down` dừng và xóa container/network do Compose quản lý. Dữ liệu đặt trong volume được quản lý riêng với lớp ghi container.

Khi chuyển giao cho staging hoặc production, nhóm thường dùng Compose đã được cấu hình để **tham chiếu image phát hành từ registry theo digest**, thay vì buộc máy đích build lại mã nguồn. Các giá trị môi trường cũng được cấp tại đích. Nếu ứng dụng sử dụng cơ sở dữ liệu, cần khai báo service, network và volume hoặc dịch vụ database được quản lý tương ứng; image của API **không** tự đóng gói trạng thái của database.

## 6. Giới hạn của tính di động

Docker làm cho nhiều phụ thuộc trở nên dễ kiểm soát, nhưng không biến ứng dụng thành một gói hoàn toàn độc lập với nơi chạy.

| Yếu tố | Docker hỗ trợ | Phần đội triển khai vẫn phải xử lý |
| --- | --- | --- |
| Runtime và thư viện ứng dụng | Đóng gói trong image | Theo dõi lỗi bảo mật và cập nhật phiên bản |
| Hệ điều hành | Đóng gói user space và thư viện cần thiết | Tương thích kernel và kiến trúc CPU; Docker Desktop trên Windows/macOS thường dùng môi trường Linux ảo hóa để chạy Linux container |
| Cấu hình | Truyền biến môi trường, file config, secret lúc chạy | Quản lý giá trị thực, phân quyền và vòng đời secret |
| Kết nối | Tạo network container và ánh xạ port | DNS, firewall, ingress, chứng chỉ TLS, các dịch vụ ngoài |
| Dữ liệu | Gắn volume hoặc bind mount | Sao lưu, di chuyển, khôi phục và nhất quán dữ liệu |
| Tài nguyên | Giới hạn CPU, bộ nhớ khi tạo container | Định cỡ, giám sát, năng lực host và xử lý quá tải |
| Bảo mật | Có thể chạy user ít quyền, giảm nội dung image | Vá lỗ hổng, quét image, phân quyền Docker/registry và quản lý chuỗi cung ứng |

Ví dụ: một API được chuyển từ laptop sang máy chủ khác sẽ mang theo phiên bản Node.js và các package đã đóng gói, nhưng nếu cấu hình kết nối database sai hoặc database chưa được cấp quyền, API vẫn lỗi. Tương tự, volume gắn với máy cũ không tự xuất hiện trên máy mới chỉ vì bạn đã `docker pull` lại image.

### Những lỗi thường gặp khi muốn “chạy ở đâu cũng được”

- Dùng tag biến động như `latest` rồi nghĩ rằng các lần triển khai luôn nhận cùng image.
- Chạy `npm install` không khóa phụ thuộc trong lúc build; gói mới có thể xuất hiện ở lần build sau.
- Ghi dữ liệu người dùng vào filesystem có thể mất theo container mà không dùng volume hoặc lưu trữ ngoài.
- Đưa secret vào `Dockerfile` bằng `ENV`, `ARG` hoặc sao chép `.env` vào image; secret có thể xuất hiện trong image và lịch sử build. Hãy truyền secret tại runtime hoặc dùng cơ chế secret mount của BuildKit khi bắt buộc cần secret lúc build.
- Giả định `amd64` và `arm64` tương đương, hoặc Linux container có thể chạy trực tiếp trên mọi host bất kể kernel.
- Dựa vào việc container “chạy được” để bỏ qua health check, log, quyền truy cập và giới hạn tài nguyên.

Những biện pháp nền tảng nên có trong đường phát hành là quét lỗ hổng image, kiểm tra dependency và nguồn base image, ghi nhận SBOM/provenance nếu công cụ hỗ trợ, bảo vệ quyền push lên registry và cập nhật base image có kiểm soát. Image digest giúp kiểm chứng nội dung đang triển khai; nó không chứng minh image đó an toàn.

## 7. Khi nào lợi ích thể hiện rõ nhất?

| Tình huống | Lợi ích thực tế |
| --- | --- |
| Lập trình viên mới tham gia dự án | Nhận mã nguồn, cấu hình cần thiết và chạy Compose thay vì tự dò cài từng dependency |
| Nhiều service dùng runtime khác nhau | Mỗi service mang bộ thư viện của riêng mình |
| CI cần môi trường kiểm thử nhất quán | Chạy kiểm thử trên image gần với hiện vật phát hành |
| Bàn giao từ Dev sang Ops | Trao image digest, manifest cấu hình và quy trình rollback rõ ràng |
| Triển khai ở nhiều máy/đám mây | Cùng image có thể chạy ở nơi có container runtime và nền tảng tương thích |

Chi phí cần tính đến là dung lượng image, thời gian build/pull, vận hành registry, vá lỗ hổng, quản lý volume/network và yêu cầu quan sát hệ thống. Docker hữu ích nhất khi các phần này được tự động hóa và quản lý cùng mã nguồn.

## 8. Tự kiểm tra bằng một quy trình nhỏ

Hãy thử với API ở mục 3:

1. Build image và xác nhận endpoint `/health` trả về `status=ok`.
2. Xóa container đang chạy rồi tạo container mới **từ cùng image** với `APP_ENV=staging`. Quan sát giá trị `environment` đổi trong khi mã nguồn bên trong image giữ nguyên.
3. Chạy `docker image inspect portable-api:1.0.0` để xem metadata và `docker image history portable-api:1.0.0` để xem các lớp build.
4. Đẩy image lên một registry thử nghiệm, pull về máy khác hoặc môi trường thử nghiệm rồi chạy lại. Ghi lại digest và cấu hình đã cấp.
5. Sửa `server.js`, build image mới với tag mới. So sánh hai image: việc đổi mã nguồn yêu cầu build một hiện vật mới, còn việc đổi `APP_ENV` khi chạy thì không.

Trả lời các câu hỏi:

- **Vì sao cùng Dockerfile chưa chắc cho cùng image?** Vì base image, dependency, nguồn tải ngoài và các bước build có thể thay đổi nếu không được khóa.
- **Vì sao cùng image chưa chắc tạo ra cùng kết quả ứng dụng?** Vì cấu hình runtime, dữ liệu, dịch vụ ngoài và hạ tầng có thể khác nhau.
- **Bàn giao tối thiểu cho đội vận hành gồm những gì?** Image digest có thể truy cập, yêu cầu nền tảng, khai báo chạy/Compose tương ứng, cấu hình và secret cần cấp, cách kiểm tra sức khỏe, lưu trữ dữ liệu và quy trình quay lui.

Điểm cần nắm vững là: **Docker image đóng gói phần mềm để phân phối; digest xác định đúng hiện vật; Compose và cấu hình vận hành giúp tạo lại cách chạy của ứng dụng.** Tính tái lập thực tế đến từ việc quản lý đồng thời mã nguồn, phụ thuộc, image và các thành phần bên ngoài container.
